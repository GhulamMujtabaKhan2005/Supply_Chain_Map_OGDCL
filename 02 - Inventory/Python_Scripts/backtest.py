"""Step 6: backtest of baseline vs improved (s,Q) policy with scenarios. Calibrate on FY25 (days 0-364), test on FY26 (days 365-729).
Same demand path and the same random lead-time draws for both policies (common random numbers). Seed 42."""
import os, math, json, numpy as np, pandas as pd
from scipy.stats import norm
BASE = os.path.dirname(os.path.abspath(__file__)); D = f"{BASE}/data/"; DOC = f"{BASE}/docs/"
fact = pd.read_csv(D + "fact_sku_location_day.csv", parse_dates=["date"]).sort_values(["sku_location_id", "date"])
pol = pd.read_csv(D + "costs_and_policy.csv").set_index("sku_location_id"); orders = pd.read_csv(D + "replenishment_orders.csv", parse_dates=["order_date"])
t0 = pd.Timestamp("2024-07-01"); TRAIN, N, WARM = 365, 730, 60
std = orders[(orders.po_type == "STANDARD") & orders.actual_lead_time_days.notna()].copy(); std["day"] = (std.order_date - t0).dt.days
SLC = {"High": 0.98, "Medium": 0.95, "Low": 0.90}; BO = {"High": 0.6, "Medium": 0.7, "Low": 0.3}
dates = pd.date_range(t0, periods=N)
SCEN = [("S0", "Base case", "As generated"), ("S1", "Lead time +30%", "All supplier lead times 30% longer"), ("S2", "Demand volatility +25%", "Daily deviations from the mean 25% larger"),
        ("S3", "Service target 90%", "Improved policy recalculated at 90% for every item"), ("S4", "Service target 95%", "Improved policy at 95%"), ("S5", "Service target 98%", "Improved policy at 98%"),
        ("S6", "Holding cost +20%", "Holding and storage rates 20% higher; improved order quantities re-optimised"), ("S7", "Supplier disruption", "Orders placed on days 500-560 (Nov to Dec 2025) arrive 15 days later")]
def params(sl, sl_override=None, hold_mult=1.0):
    p = pol.loc[sl]; g = fact[fact.sku_location_id == sl].gross_demand.values[:TRAIN]; o = std[(std.sku_location_id == sl) & (std.day < TRAIN)].actual_lead_time_days
    if len(o) < 3: o = std[std.sku_location_id == sl].actual_lead_time_days
    d, sd, Lb, sL = g.mean(), g.std(ddof=1), o.mean(), (o.std(ddof=1) if len(o) > 1 else 0.0)
    z = norm.ppf(sl_override or SLC[p.criticality]); ss = z * math.sqrt(Lb * sd**2 + d**2 * sL**2); rop = d * Lb + ss
    H = p.unit_value_PKR * (p.holding_cost_rate + p.storage_cost_rate) * hold_mult; eoq = math.sqrt(2 * d * 365 * p.order_cost_PKR / H)
    lot = p.lot_size; q = max(p.MOQ, math.ceil(eoq / lot - 1e-9) * lot); rop = max(lot, math.ceil(rop / lot - 1e-9) * lot)
    return rop, q, dict(d=d, sd=sd, L=Lb, sL=sL, z=z, ss=ss, eoq=eoq, n=len(o))
def simulate(sl, g, rop, q, lt_sample, u, lt_mult=1.0, disrupt=None, hold_mult=1.0):
    p = pol.loc[sl]; uv = p.unit_value_PKR; review = int(p.review_period_days); bof = BO[p.criticality]
    onhand = float(p.current_ROP + 0.5 * p.current_order_qty); backorder = 0.0; pipe = {}; k = 0
    clo, ful, unm, orders_t = [], [], [], []
    for i, t in enumerate(range(TRAIN, N)):
        onhand += pipe.pop(i, 0.0); cl = min(backorder, onhand); onhand -= cl; backorder -= cl
        gd = g[i]; f = min(gd, onhand); onhand -= f; un = gd - f; backorder += un * bof
        ip = onhand + sum(pipe.values()) - backorder
        rv = (i % review == 0) if review == 1 else (dates[t].dayofweek == 0)
        if rv and ip <= rop:
            lt = max(1, int(round(np.quantile(lt_sample, u[k % len(u)]) * lt_mult))) + (disrupt[1] if disrupt and disrupt[0] <= t <= disrupt[2] else 0); k += 1
            pipe[i + lt] = pipe.get(i + lt, 0.0) + q; orders_t.append(i)
        clo.append(onhand); ful.append(f); unm.append(un)
    clo, ful, unm, gg = map(np.array, (clo, ful, unm, g)); s = slice(WARM, None); days = len(clo[s])
    avg_inv = clo[s].mean() * uv; n_ord = sum(1 for x in orders_t if x >= WARM); rate = p.holding_cost_rate + p.storage_cost_rate
    short = unm[s].sum(); hold = avg_inv * rate * hold_mult * days / 365; oc = n_ord * p.order_cost_PKR; sc = short * p.shortage_cost_PKR_per_unit
    return dict(gross_units=gg[s].sum(), fulfilled_units=ful[s].sum(), gross_value=gg[s].sum() * uv, fulfilled_value=ful[s].sum() * uv, short_units=short, so_days=int((unm[s] > 1e-9).sum()), days=days,
                avg_inv_value=avg_inv, orders=n_ord, holding_cost=hold, ordering_cost=oc, shortage_cost=sc, total_cost=hold + oc + sc)
rows = []; skus = list(pol.index)
for j, sl in enumerate(skus):
    g0 = fact[fact.sku_location_id == sl].gross_demand.values[TRAIN:]; sample = std[std.sku_location_id == sl].actual_lead_time_days.values
    u = np.random.default_rng(42 + j).random(300); m = g0.mean()
    for sid, name, desc in SCEN:
        g = np.maximum(0, m + 1.25 * (g0 - m)) if sid == "S2" else g0
        lt_mult = 1.3 if sid == "S1" else 1.0; dis = (500, 15, 560) if sid == "S7" else None; hm = 1.2 if sid == "S6" else 1.0
        slo = {"S3": 0.90, "S4": 0.95, "S5": 0.98}.get(sid)
        rb, qb = float(pol.loc[sl, "current_ROP"]), float(pol.loc[sl, "current_order_qty"]); ri, qi, info = params(sl, slo, hm)
        for lab, (r_, q_) in (("Baseline", (rb, qb)), ("Improved", (ri, qi)), ("ROP only", (ri, qb))):
            res = simulate(sl, g, r_, q_, sample, u, lt_mult, dis, hm); res.update(sku=sl, scenario=sid, policy=lab, rop=r_, q=q_); rows.append(res)
bt = pd.DataFrame(rows); bt.to_csv(DOC + "backtest_results.csv", index=False)
def agg(df):
    a = df.groupby(["scenario", "policy"]).agg(gross_value=("gross_value", "sum"), fulfilled_value=("fulfilled_value", "sum"), short_units=("short_units", "sum"), avg_inv=("avg_inv_value", "sum"),
        orders=("orders", "sum"), holding=("holding_cost", "sum"), ordering=("ordering_cost", "sum"), shortage=("shortage_cost", "sum"), total=("total_cost", "sum")).reset_index()
    a["value_fill_rate"] = a.fulfilled_value / a.gross_value; return a
summ = agg(bt); summ.to_csv(DOC + "backtest_summary.csv", index=False)
pd.set_option("display.width", 250); print(summ[summ.scenario.isin(["S0","S1","S7"])].round(3).to_string(index=False))
b0, i0 = summ[(summ.scenario == "S0") & (summ.policy == "Baseline")].iloc[0], summ[(summ.scenario == "S0") & (summ.policy == "Improved")].iloc[0]
be = (i0.holding + i0.ordering - b0.holding - b0.ordering) / ((b0.shortage - i0.shortage) / 1.0) if b0.shortage > i0.shortage else float("nan")
print("shortage-cost multiple needed to break even (1.0 = assumed):", round(1 / be, 3) if be == be and be > 0 else be)

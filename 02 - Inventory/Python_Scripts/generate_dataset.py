"""
OGDCL crude oil: SYNTHETIC inventory and procurement dataset generator (MGT-353 Portfolio Milestone 2).
Label: "Illustrative model built from public information and synthetic data. Not company internal data."
Inputs : 00_BOM/*.csv (approved BOM v1.0), inputs/weekly_crude_volume_input.csv (Milestone 1 weekly crude volume)
Outputs: data/*.csv     Seed: 42     Run: python generate_dataset.py
Stops if a key BOM mapping is missing.
"""
import os, sys, math
import numpy as np, pandas as pd

SEED = 42
rng = np.random.default_rng(SEED)
BASE = os.path.dirname(os.path.abspath(__file__))
BOM, INP = os.path.join(BASE, "00_BOM"), os.path.join(BASE, "inputs")
OUT = os.environ.get("OUT_DIR", os.path.join(BASE, "data"))
os.makedirs(OUT, exist_ok=True)
LABEL = "Illustrative model built from public information and synthetic data. Not company internal data."
r3 = lambda x: round(float(x), 3)
D = lambda i: (pd.Timestamp("2024-07-01") + pd.Timedelta(days=int(i))).date()

# ------------------------------------------------------------------ load approved BOM v1.0
need = ["product_master", "bom_header", "bom_lines", "material_master", "routing_process",
        "equipment_master", "equipment_material_links", "supplier_category_map"]
for f in need:
    if not os.path.exists(f"{BOM}/{f}.csv"): sys.exit(f"STOP: missing BOM table {f}.csv")
pm, bh, bl, mm, rt, eq, el, sc = [pd.read_csv(f"{BOM}/{f}.csv") for f in need]
mm = mm.set_index("material_id")
STOCK = [m for m in mm.index if mm.loc[m, "stockable"] == "Y" and mm.loc[m, "alternate_of"] != mm.loc[m, "alternate_of"] or
         (mm.loc[m, "stockable"] == "Y" and (pd.isna(mm.loc[m, "alternate_of"]) or mm.loc[m, "alternate_of"] == ""))]
STOCK = [m for m in STOCK if m in set(bl.component_id)]
if set(STOCK) != set(bl.component_id) - {"M05"}: sys.exit("STOP: BOM component / stockable material mapping mismatch")
op = bl[bl.bom_id == "BOM-OP"].set_index("component_id").net_requirement      # stock UoM per 1,000 bbl net crude
wl = bl[bl.bom_id == "BOM-WELL"].set_index("component_id").net_requirement    # stock UoM per well
hdr = bh.set_index("bom_id")
GROSS_PER_NET = hdr.loc["BOM-OP", "gross_oil_per_basis_bbl"] / 1000
WATER_PER_NET = hdr.loc["BOM-OP", "produced_water_bbl"] / 1000
FLUID_PER_NET = hdr.loc["BOM-OP", "lifted_fluid_bbl"] / 1000
BOM_VER = "1.0"

# ------------------------------------------------------------------ calendar and product volume driver
dates = pd.date_range("2024-07-01", "2026-06-30", freq="D"); N = len(dates)      # 730 days, 24 months
wk = pd.read_csv(f"{INP}/weekly_crude_volume_input.csv", parse_dates=["Week_Start_Date"]).sort_values("Week_Start_Date")
cal = pd.DataFrame({"date": dates})
cal = pd.merge_asof(cal, wk.rename(columns={"Week_Start_Date": "date"}), on="date", direction="backward")
cal["weekly_crude_bbl"] = cal.Actual_Demand
cal["seasonality_index"] = (cal.weekly_crude_bbl / cal.weekly_crude_bbl.mean()).round(3)
cal["fy"] = np.where(cal.date.dt.month >= 7, "FY" + (cal.date.dt.year + 1).astype(str).str[-2:], "FY" + cal.date.dt.year.astype(str).str[-2:])
V = cal.weekly_crude_bbl.values / 7 * np.exp(rng.normal(-0.5 * 0.03**2, 0.03, N))    # total net saleable bbl per day
SPLIT = {"LOC-F1": 0.60, "LOC-F2": 0.40}                                               # ASSUMED field shares
vol_loc = {l: V * s * np.exp(rng.normal(-0.5 * 0.02**2, 0.02, N)) for l, s in SPLIT.items()}
campaign = cal.Promo_Flag.fillna(0).astype(int).values; event = cal.Event_Flag.fillna(0).astype(int).values
exc_text = cal.Exceptional_Event.fillna("").values

pv = []
for l, v in vol_loc.items():
    for i in range(N):
        pv.append((dates[i].date(), l, round(v[i], 1), round(v[i] * GROSS_PER_NET, 1), round(v[i] * FLUID_PER_NET, 1), round(v[i] * WATER_PER_NET, 1)))
product_volume = pd.DataFrame(pv, columns=["date", "location_id", "net_saleable_bbl", "gross_oil_bbl", "lifted_fluid_bbl", "produced_water_bbl"])
product_volume["bom_id"] = "BOM-OP"; product_volume["bom_version"] = BOM_VER; product_volume["parent_sku"] = "CRUDE-NET-1000"

# ------------------------------------------------------------------ locations and SKU-location list
F_MATS = ["M01", "M02", "M03", "M04", "M06", "M07", "M08", "M09", "M10"]
D_MATS = ["M04", "M10", "M11", "M12", "M13", "M14", "M15", "M16", "M17"]
PAIRS = [("LOC-F1", m) for m in F_MATS] + [("LOC-F2", m) for m in F_MATS] + [("LOC-DB", m) for m in D_MATS]
sites = pd.DataFrame([
 ("LOC-F1","Assumed producing field A","Field Store A","Sindh (assumed)","BIN-F1-CHEM","Chemical drum yard","drums, covered yard"),
 ("LOC-F1","Assumed producing field A","Field Store A","Sindh (assumed)","BIN-F1-FUEL","Diesel tank","litres, bunded tank"),
 ("LOC-F1","Assumed producing field A","Field Store A","Sindh (assumed)","BIN-F1-SPARE","Spares warehouse","units, racked"),
 ("LOC-F2","Assumed producing field B","Field Store B","Punjab (assumed)","BIN-F2-CHEM","Chemical drum yard","drums, covered yard"),
 ("LOC-F2","Assumed producing field B","Field Store B","Punjab (assumed)","BIN-F2-FUEL","Diesel tank","litres, bunded tank"),
 ("LOC-F2","Assumed producing field B","Field Store B","Punjab (assumed)","BIN-F2-SPARE","Spares warehouse","units, racked"),
 ("LOC-DB","Assumed drilling base","Drilling Base Store","Sindh (assumed)","BIN-DB-TUB","Tubular yard","tonnes, pipe racks"),
 ("LOC-DB","Assumed drilling base","Drilling Base Store","Sindh (assumed)","BIN-DB-BULK","Bulk and chemical store","tonnes, covered"),
 ("LOC-DB","Assumed drilling base","Drilling Base Store","Sindh (assumed)","BIN-DB-EQUIP","High-value equipment store","units, secure"),
 ("LOC-DB","Assumed drilling base","Drilling Base Store","Sindh (assumed)","BIN-DB-FUEL","Diesel tank","litres, bunded tank"),
], columns=["location_id","plant","warehouse","region","bin_id","storage_type","capacity_description"])
sites["provenance_tag"] = "ASSUMED"
def bin_of(l, m):
    t = mm.loc[m, "material_type"]; p = {"LOC-F1": "F1", "LOC-F2": "F2", "LOC-DB": "DB"}[l]
    if m == "M04": return f"BIN-{p}-FUEL"
    if l == "LOC-DB": return {"tubular": "BIN-DB-TUB", "equipment part": "BIN-DB-EQUIP", "drilling tool": "BIN-DB-EQUIP", "spare": "BIN-DB-EQUIP"}.get(t, "BIN-DB-BULK")
    return f"BIN-{p}-CHEM" if t == "process chemical" else f"BIN-{p}-SPARE"

# ------------------------------------------------------------------ drilling programme (BOM-WELL driver)
wells = []; wid = 1
for fy, n, start in [("FY25", 12, "2024-07-01"), ("FY26", 11, "2025-07-01")]:     # FY25 ASSUMED, FY26 REAL (report p.40: 11 development wells)
    s0 = (pd.Timestamp(start) - dates[0]).days
    for k in range(n):
        df_ = float(np.exp(rng.normal(-0.5 * 0.10**2, 0.10)))
        spud = s0 + int(round((k + 0.3) * 305 / n + rng.integers(-7, 8)))
        dur = int(np.clip(round(45 * df_), 35, 60))
        wells.append(dict(well_id=f"WELL-{wid:02d}", fiscal_year=fy, spud_day=spud, duration_days=dur, depth_factor=round(df_, 3),
                          esp_required=int(rng.random() < 0.5), bom_id="BOM-WELL", bom_version=BOM_VER, parent_sku="WELL-DEV-3200")); wid += 1
wells = pd.DataFrame(wells)
wells["spud_date"] = [dates[d].date() for d in wells.spud_day]; wells["release_date"] = [dates[d + t].date() for d, t in zip(wells.spud_day, wells.duration_days)]
assert wells.spud_day.min() >= 0 and (wells.spud_day + wells.duration_days).max() < N

db_gross = {m: np.zeros(N) for m in D_MATS}; db_ret = {m: np.zeros(N) for m in D_MATS}
for w in wells.itertuples():
    s, dur, df_ = w.spud_day, w.duration_days, w.depth_factor
    def put(m, off, q): 
        if s + off < N: db_gross[m][s + off] += q
    for frac, off in zip([0.20, 0.59, 0.21], [0, 10, 30]): put("M11", off, wl["M11"] * df_ * frac)
    for frac, off in zip([0.22, 0.55, 0.23], [3, 18, 35]): put("M13", off, wl["M13"] * df_ * frac)
    nb = max(4, int(round(6 * df_ * np.exp(rng.normal(0, 0.1)))))
    for off in np.linspace(1, dur - 5, nb).astype(int): put("M15", int(off), 1)
    for off in range(0, dur - 4): put("M14", off, wl["M14"] * df_ / (dur - 4) * float(np.exp(rng.normal(-0.5 * 0.2**2, 0.2))))
    for off in range(0, dur): put("M04", off, wl["M04"] * df_ / dur * float(np.exp(rng.normal(-0.5 * 0.15**2, 0.15))))
    put("M12", dur - 3, wl["M12"] * df_); put("M17", dur - 2, 1); put("M16", dur - 1, 1)
    if w.esp_required: put("M10", dur, 1)
    for m, fr in (("M13", 0.02), ("M14", 0.03), ("M11", 0.01)):
        if s + dur < N: db_ret[m][s + dur] += sum(db_gross[m][s:s + dur + 1]) * 0 + fr * wl[m] * df_
for m in D_MATS:
    db_gross[m] = np.round(db_gross[m], 3); db_ret[m] = np.round(db_ret[m], 3)

# ------------------------------------------------------------------ field demand (BOM-OP x daily volume)
CONT_SIGMA = {"M01": 0.12, "M02": 0.12, "M03": 0.15, "M04": 0.18, "M06": 0.25}
SLOW_P = {"M07": 0.5, "M08": 0.4, "M09": 0.3}
def field_demand(l, m):
    v = vol_loc[l]; mu = op[m] * v / 1000
    if m in CONT_SIGMA: g = mu * np.exp(rng.normal(-0.5 * CONT_SIGMA[m]**2, CONT_SIGMA[m], N))
    elif m in SLOW_P:
        p = SLOW_P[m]; size = np.maximum(1, np.round(mu / p * np.exp(rng.normal(-0.5 * 0.5**2, 0.5, N))))
        g = np.where(rng.random(N) < p, size, 0.0)
    else:   # M10 ESP: single-unit events
        g = (rng.random(N) < np.minimum(0.5, mu)).astype(float)
    return np.round(g, 3), mu

# ------------------------------------------------------------------ suppliers
cats = sc[sc.category_id.str.startswith("C")].set_index("category_id")
SIG = {"Domestic": 0.12, "Mixed": 0.18, "Imported": 0.25}; BIAS = {"Domestic": 1.05, "Mixed": 1.08, "Imported": 1.12}
EMERG_LT = {"Domestic": 3, "Mixed": 5, "Imported": 12}
sup_rows = []
for cid, c in cats.iterrows():
    if cid == "C08": continue
    for tag, lt_f, price_f, rel, p_part in (("A", 1.00, 1.00, 0.92, 0.10), ("B", 1.15, 0.97, 0.85, 0.18)):
        sup_rows.append(dict(supplier_id=f"SUP-{cid}-{tag}", supplier_name=f"{c.category_name} supplier {tag} (synthetic)", category_id=cid,
            sourcing_type=c.sourcing_type, lead_time_factor=lt_f, price_factor=price_f, assumed_reliability=rel, partial_delivery_prob=p_part))
suppliers = pd.DataFrame(sup_rows).set_index("supplier_id")
DISRUPT = [  # SYNTHETIC events, anchored to the Milestone 1 event calendar where relevant
 dict(disruption_id="DIS-1", description="Production chemical blender A outage (synthetic)", start="2024-11-01", end="2024-11-30", extra_days=20, supplier_id="SUP-C04-A", sourcing_type=""),
 dict(disruption_id="DIS-2", description="Monsoon flooding delays road deliveries (synthetic, matches Aug 2025 event in Milestone 1)", start="2025-08-05", end="2025-08-31", extra_days=7, supplier_id="", sourcing_type="Domestic"),
 dict(disruption_id="DIS-3", description="Maritime-chokepoint shipping delays on imports (synthetic, matches Apr 2026 event in Milestone 1)", start="2026-03-20", end="2026-05-15", extra_days=15, supplier_id="", sourcing_type="Imported"),
]
def disruption_for(sup_id, sourcing, order_day):
    d = dates[order_day]
    for x in DISRUPT:
        if pd.Timestamp(x["start"]) <= d <= pd.Timestamp(x["end"]) and (x["supplier_id"] == sup_id or (x["sourcing_type"] and x["sourcing_type"] == sourcing)):
            return x["disruption_id"], x["extra_days"]
    return "", 0
def lot_of(m): return {"M01": 1, "M02": 1, "M03": 1, "M04": 1000, "M06": 50, "M07": 10, "M08": 10, "M09": 5, "M10": 1, "M11": 5, "M12": 5,
                       "M13": 5, "M14": 5, "M15": 1, "M16": 1, "M17": 1}[m]
STORE_RATE = {"process chemical": 0.03, "fuel": 0.01, "tubular": 0.015, "cementing": 0.015, "drilling fluid": 0.015, "spare": 0.025,
              "consumable": 0.025, "equipment part": 0.02, "drilling tool": 0.02}
ORDER_COST = {"Domestic": 12000, "Mixed": 18000, "Imported": 30000}
BO_FRAC = {"High": 0.6, "Medium": 0.7, "Low": 0.3}; SHORT_MULT = {"High": 0.6, "Medium": 0.3, "Low": 0.15}

# ------------------------------------------------------------------ simulate every SKU-location
dem_rows, inv_rows, po_rows, rec_rows, exc_rows, pol_rows = [], [], [], [], [], []
po_counter = 0; exc_counter = 0; rec_counter = 0
Q_END = {d.date() for d in dates if d.is_quarter_end}
for (l, m) in PAIRS:
    mrow = mm.loc[m]; cls = mrow.material_class; crit = mrow.criticality; uv = float(mrow.unit_cost_PKR); uom = mrow.stock_uom
    sl_id = f"{l}|{m}"
    if l == "LOC-DB": g = db_gross[m].copy(); ret = db_ret[m].copy(); mu_plan = 12 * wl[m] / 365
    else: g, mu_t = field_demand(l, m); ret = np.zeros(N); mu_plan = op[m] * vol_loc[l][:56].mean() / 1000
    cat = mrow.supplier_category_id; sup_ids = [f"SUP-{cat}-A", f"SUP-{cat}-B"]
    sourcing = suppliers.loc[sup_ids[0], "sourcing_type"]
    prom = {s: int(round(mrow.lead_time_days * suppliers.loc[s, "lead_time_factor"])) for s in sup_ids}
    rop_raw = mu_plan * (prom[sup_ids[0]] + 10)
    q_days = 30 if cls == "Slow-moving spare" else 40
    lot = lot_of(m); moq = float(mrow.MOQ)
    ceil_lot = lambda x: max(lot, math.ceil(x / lot - 1e-9) * lot)
    ROP = ceil_lot(rop_raw); Q = max(ceil_lot(moq), ceil_lot(q_days * mu_plan)); cap = ceil_lot(2.5 * (ROP + Q))
    review_days = 7 if cls == "Slow-moving spare" else 1
    policy_txt = (f"(s,Q) {'weekly (Monday)' if review_days == 7 else 'daily'} review; s = plan daily use x (promised lead time + 10 d), no statistical safety stock; "
                  f"Q = {q_days} days of plan use, rounded to lot and MOQ")
    pol_rows.append(dict(sku_location_id=sl_id, material_id=m, location_id=l, bin_id=bin_of(l, m), bom_version=BOM_VER, stock_uom=uom, unit_value_PKR=uv,
        order_cost_PKR=ORDER_COST[sourcing], holding_cost_rate=0.18, storage_cost_rate=STORE_RATE[mrow.material_type], shortage_cost_PKR_per_unit=round(SHORT_MULT[crit] * uv, 2),
        MOQ=moq, lot_size=lot, plan_daily_use=round(mu_plan, 4), current_ROP=ROP, current_order_qty=Q, max_stock_capacity=cap, current_review_policy=policy_txt,
        review_period_days=review_days, primary_supplier_id=sup_ids[0], secondary_supplier_id=sup_ids[1], promised_lead_time_days=prom[sup_ids[0]],
        criticality=crit, material_class=cls, provenance_tag="ASSUMED / SYNTHETIC"))
    onhand = r3(ROP + 0.5 * Q); backorder = 0.0; pipeline = {}; on_order = 0.0; consec_bo = 0; last_emerg = -99; pos = {}
    obs_days = set(rng.choice(np.arange(60, N - 60), 2, replace=False)) if m in ("M07", "M08", "M09") else set()
    plan_day_mean = max(mu_plan, 1e-9)
    def place(t, qty, typ):
        global po_counter
        po_counter += 1; pid = f"PO-{po_counter:06d}"
        sid = sup_ids[0] if (typ == "EMERGENCY" or rng.random() < 0.8) else sup_ids[1]
        if typ == "EMERGENCY": sid = sup_ids[1]
        sup = suppliers.loc[sid]; src = sup.sourcing_type
        appr = int(rng.integers(0, 2)) if typ == "EMERGENCY" else int(rng.choice([1, 2, 3] if src == "Domestic" else [2, 3, 5]))
        release = t + appr; pl = prom[sid]
        did, extra = disruption_for(sid, src, t)
        if typ == "EMERGENCY": T = EMERG_LT[src] + int(rng.integers(0, 3)) + extra; pl_used = EMERG_LT[src]
        else: T = int(round(pl * float(np.exp(rng.normal(math.log(BIAS[src]) - 0.5 * SIG[src]**2, SIG[src]))))) + extra; pl_used = pl
        T = max(1, T)
        partial = typ != "EMERGENCY" and rng.random() < sup.partial_delivery_prob
        q1 = qty if not partial else max(lot, math.floor(qty * float(rng.uniform(0.5, 0.85)) / lot) * lot)
        if partial and q1 >= qty: partial = False
        a1 = release + T; a2 = a1 + (int(rng.integers(3, 11)) if src == "Domestic" else int(rng.integers(10, 26)))
        price = uv * sup.price_factor * (1 + 0.09 * t / 365) * float(np.exp(rng.normal(0, 0.02))) * (1.25 if typ == "EMERGENCY" else 1.0)
        parts = [(a1, q1, 1)] + ([(a2, r3(qty - q1), 2)] if partial else [])
        for (a, q, sq) in parts:
            if a < N: pipeline.setdefault(a, []).append((pid, q, sq))
        pos[pid] = dict(po_id=pid, pr_id=pid.replace("PO", "PR"), sku_location_id=sl_id, material_id=m, location_id=l, bom_version=BOM_VER, supplier_id=sid, po_type=typ,
            order_day=t, approval_day=release, ordered_qty=qty, stock_uom=uom, unit_price_PKR=round(price, 2), expected_day=release + pl_used,
            planned_parts=parts, disruption_id=did, partial=int(partial), received=0.0, first_day=None, final_day=None, n_receipts=0)
        return pid
    for t in range(N):
        opening = onhand; rec = 0.0
        for (pid, q, sq) in pipeline.pop(t, []):
            rec += q; on_order = r3(on_order - q); p = pos[pid]; p["received"] = r3(p["received"] + q); p["n_receipts"] += 1
            p["first_day"] = t if p["first_day"] is None else p["first_day"]; p["final_day"] = t
            rec_counter += 1; rec_rows.append(dict(receipt_id=f"RC-{rec_counter:07d}", po_id=pid, material_id=m, location_id=l, receipt_date=dates[t].date(), receipt_qty=q, receipt_seq=sq))
        rec = r3(rec); onhand = r3(onhand + rec)
        cleared = r3(min(backorder, onhand)); onhand = r3(onhand - cleared); backorder = r3(backorder - cleared)
        gd = float(g[t]); fulfilled = r3(min(gd, onhand)); onhand = r3(onhand - fulfilled)
        unmet = r3(gd - fulfilled); bo_new = r3(unmet * BO_FRAC[crit]); lost = r3(unmet - bo_new); backorder = r3(backorder + bo_new)
        issues = r3(cleared + fulfilled)
        r_ = float(ret[t]); onhand = r3(onhand + r_); adj = r_
        day = dates[t].date(); events = []
        if day in Q_END and onhand > 0: events.append(("cycle_count_variance", r3(onhand * float(rng.normal(0, 0.003)))))
        if onhand > 0 and rng.random() < 0.0015: events.append(("damage", -r3(onhand * float(rng.uniform(0.003, 0.015)))))
        if m in ("M01", "M02", "M03") and onhand / plan_day_mean > 120 and rng.random() < 0.03: events.append(("expiry_write_off", -r3(onhand * 0.03)))
        if t in obs_days and onhand > 0: events.append(("obsolescence_write_off", -r3(onhand * float(rng.uniform(0.04, 0.08)))))
        for typ_, q_ in events:
            q_ = max(q_, -onhand) if q_ < 0 else q_
            if q_ == 0: continue
            onhand = r3(onhand + q_); adj = r3(adj + q_); exc_counter += 1
            exc_rows.append(dict(exception_id=f"EX-{exc_counter:06d}", date=day, sku_location_id=sl_id, material_id=m, location_id=l, exception_type=typ_, quantity=r3(q_),
                stock_uom=uom, value_PKR=round(abs(q_) * uv, 0), related_po_id="", root_cause="synthetic random event" if typ_ != "expiry_write_off" else "excess stock beyond shelf cover"))
        closing = r3(onhand); adj = r3(adj)
        assert abs(closing - (opening + rec - issues + adj)) < 0.02, (sl_id, t, closing, opening, rec, issues, adj)
        consec_bo = consec_bo + 1 if backorder > 0 else 0
        ip = r3(closing + on_order - backorder)
        review = (t % review_days == 0) if review_days == 1 else (dates[t].dayofweek == 0)
        if review and ip <= ROP:
            q = max(Q, ceil_lot(moq)); place(t, q, "STANDARD"); on_order = r3(on_order + q); ip = r3(closing + on_order - backorder)
        need_emerg = (crit == "High" and consec_bo >= 3) or (crit == "Medium" and consec_bo >= 7)
        if need_emerg and t - last_emerg >= 14 and not any(d in pipeline for d in (t + 1, t + 2)):
            q = max(ceil_lot(moq), ceil_lot(backorder + 3 * plan_day_mean)); pid = place(t, q, "EMERGENCY"); on_order = r3(on_order + q); last_emerg = t
            exc_counter += 1; exc_rows.append(dict(exception_id=f"EX-{exc_counter:06d}", date=day, sku_location_id=sl_id, material_id=m, location_id=l, exception_type="emergency_purchase",
                quantity=q, stock_uom=uom, value_PKR=round(q * pos[pid]["unit_price_PKR"], 0), related_po_id=pid, root_cause="open backorder for critical item"))
            ip = r3(closing + on_order - backorder)
        alloc = r3(min(closing, g[t + 1:t + 8].sum())) if l == "LOC-DB" else 0.0
        dem_rows.append((day, m, l, sl_id, BOM_VER, gd, fulfilled, cleared, bo_new, lost, r3(r_), int(campaign[t]), int(event[t]), float(cal.seasonality_index[t]), int(unmet > 0), exc_text[t]))
        inv_rows.append((day, m, l, sl_id, BOM_VER, opening, rec, issues, adj, closing, on_order, backorder, ip, alloc))
    for p in pos.values():
        f, fi = p["first_day"], p["final_day"]; full = p["received"] >= p["ordered_qty"] - 1e-6
        po_rows.append(dict(po_id=p["po_id"], pr_id=p["pr_id"], sku_location_id=p["sku_location_id"], material_id=m, location_id=l, bom_version=BOM_VER, supplier_id=p["supplier_id"],
            po_type=p["po_type"], order_date=D(p["order_day"]), approval_date=D(p["approval_day"]), po_release_date=D(p["approval_day"]),
            ordered_qty=p["ordered_qty"], stock_uom=uom, unit_price_PKR=p["unit_price_PKR"], po_value_PKR=round(p["ordered_qty"] * p["unit_price_PKR"], 0),
            expected_date=D(p["expected_day"]),
            first_receipt_date=D(f) if f is not None else None, final_receipt_date=D(fi) if (fi is not None and full) else None,
            received_qty=p["received"], partial_delivery_flag=p["partial"], n_receipts=p["n_receipts"],
            promised_lead_time_days=p["expected_day"] - p["order_day"], actual_lead_time_days=(f - p["order_day"]) if f is not None else None,
            lead_time_to_full_days=(fi - p["order_day"]) if (fi is not None and full) else None,
            late_days_first_receipt=(f - p["expected_day"]) if f is not None else None, disruption_id=p["disruption_id"],
            status="RECEIVED" if full else ("PARTIAL_OPEN" if p["received"] > 0 else "OPEN")))

demand = pd.DataFrame(dem_rows, columns=["date","material_id","location_id","sku_location_id","bom_version","gross_demand","fulfilled_demand","backorder_cleared","backorder_created",
    "lost_sales","returns","volume_campaign_flag","event_flag","seasonality_index","stockout_flag","exceptional_event_text"])
inventory = pd.DataFrame(inv_rows, columns=["date","material_id","location_id","sku_location_id","bom_version","opening_stock","receipts","issues","adjustments","closing_stock","on_order","backorders","inventory_position","allocated_stock"])
orders = pd.DataFrame(po_rows); receipts = pd.DataFrame(rec_rows); exceptions = pd.DataFrame(exc_rows); policy = pd.DataFrame(pol_rows)

# stockout episodes -> exceptions with a rule-based root cause
so_rows = []
for sl, grp in demand.groupby("sku_location_id"):
    flag = grp.stockout_flag.values; d = grp.date.values; i = 0; po_sl = orders[orders.sku_location_id == sl]
    while i < len(flag):
        if flag[i]:
            j = i
            while j + 1 < len(flag) and flag[j + 1]: j += 1
            s, e = pd.Timestamp(d[i]).date(), pd.Timestamp(d[j]).date(); short = grp.gross_demand.values[i:j + 1].sum() - grp.fulfilled_demand.values[i:j + 1].sum()
            late = po_sl[(po_sl.expected_date <= s) & ((po_sl.first_receipt_date.isna()) | (po_sl.first_receipt_date > s)) & (po_sl.po_type == "STANDARD")]
            cause = ("supplier disruption" if (late.disruption_id != "").any() else "late delivery" if len(late) else
                     "partial delivery" if ((po_sl.partial_delivery_flag == 1) & (po_sl.first_receipt_date <= s) & (po_sl.final_receipt_date > s)).any() else
                     "demand spike (campaign or event week)" if grp.iloc[max(0, i - 7):i + 1][["volume_campaign_flag", "event_flag"]].values.max() else "reorder point too low")
            exc_counter += 1; mid, lid = sl.split("|")[1], sl.split("|")[0]
            so_rows.append(dict(exception_id=f"EX-{exc_counter:06d}", date=s, sku_location_id=sl, material_id=mid, location_id=lid, exception_type="stockout_episode",
                quantity=r3(short), stock_uom=mm.loc[mid, "stock_uom"], value_PKR=round(short * float(mm.loc[mid, "unit_cost_PKR"]), 0), related_po_id=f"end={e}; days={j - i + 1}", root_cause=cause))
            i = j + 1
        else: i += 1
exceptions = pd.concat([exceptions, pd.DataFrame(so_rows)], ignore_index=True).sort_values(["date", "exception_id"]).reset_index(drop=True)

# supplier performance (DERIVED from the synthetic POs)
perf = []
for (sid, m), g in orders[orders.po_type == "STANDARD"].groupby(["supplier_id", "material_id"]):
    r = g.dropna(subset=["actual_lead_time_days"])
    perf.append(dict(supplier_id=sid, material_id=m, promised_lead_time_days=round(g.promised_lead_time_days.mean(), 1), historical_lead_time_mean_days=round(r.actual_lead_time_days.mean(), 1),
        historical_lead_time_std_days=round(r.actual_lead_time_days.std(ddof=1), 1) if len(r) > 1 else None, lead_time_cv=round(r.actual_lead_time_days.std(ddof=1) / r.actual_lead_time_days.mean(), 3) if len(r) > 1 else None,
        on_time_rate=round((r.late_days_first_receipt <= 0).mean(), 3), partial_delivery_rate=round(g.partial_delivery_flag.mean(), 3), n_orders=len(g), provenance_tag="DERIVED from SYNTHETIC orders"))
sup_lt = pd.DataFrame(perf)
suppliers_out = suppliers.reset_index(); suppliers_out["provenance_tag"] = "ASSUMED / SYNTHETIC"

# fact table (grain: date x material x location; one row each, no one-to-many joins)
fact = demand.merge(inventory.drop(columns=["material_id", "location_id", "bom_version"]), on=["date", "sku_location_id"], validate="1:1")
pol = policy.set_index("sku_location_id")
fact["unit_value_PKR"] = fact.sku_location_id.map(pol.unit_value_PKR); fact["material_class"] = fact.sku_location_id.map(pol.material_class)
fact["criticality"] = fact.sku_location_id.map(pol.criticality); fact["current_ROP"] = fact.sku_location_id.map(pol.current_ROP)
fact["closing_value_PKR"] = (fact.closing_stock * fact.unit_value_PKR).round(0); fact["issue_value_PKR"] = (fact.issues * fact.unit_value_PKR).round(0)
fact["below_rop_flag"] = (fact.inventory_position <= fact.current_ROP).astype(int)
fact["fy"] = fact.date.map(lambda d: f"FY{(d.year + 1) % 100:02d}" if d.month >= 7 else f"FY{d.year % 100:02d}")
dim_cal = pd.DataFrame({"date": dates.date, "year": dates.year, "month": dates.month, "fiscal_year": cal.fy, "iso_week": dates.isocalendar().week.values,
                        "weekly_crude_bbl": cal.weekly_crude_bbl, "volume_seasonality_index": cal.seasonality_index})
prod_bom = bl.merge(mm[["material_class", "material_type"]], left_on="component_id", right_index=True)[["bom_id", "version", "parent_sku", "component_id", "component_name", "material_type", "material_class",
    "stock_uom", "net_requirement", "parent_output_uom", "conversion_factor", "scrap_yield_percent", "criticality"]].rename(
    columns={"net_requirement": "usage_rate_per_parent_in_stock_uom", "version": "bom_version"})
prod_bom["product_family"] = np.where(prod_bom.bom_id == "BOM-OP", "Crude oil production inputs (operating, per 1,000 bbl)", "Well construction inputs (capex, per well)")
prod_bom["pack_conversion"] = prod_bom.component_id.map(mm.pack_note)

files = {"product_and_bom": prod_bom, "sites_and_locations": sites, "demand_daily": demand, "inventory_daily": inventory, "replenishment_orders": orders, "receipts_log": receipts,
         "costs_and_policy": policy, "suppliers_and_lead_times": sup_lt, "suppliers": suppliers_out, "supplier_disruption_events": pd.DataFrame(DISRUPT), "exceptions": exceptions,
         "product_volume_daily": product_volume, "drilling_programme": wells, "fact_sku_location_day": fact, "dim_calendar": dim_cal}
for k, v in files.items(): v.to_csv(f"{OUT}/{k}.csv", index=False, encoding="utf-8-sig")
print({k: len(v) for k, v in files.items()})

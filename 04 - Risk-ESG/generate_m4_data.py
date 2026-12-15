"""
OGDCL crude oil: SYNTHETIC procurement / source-to-pay dataset (MGT-353 Portfolio Milestone 4). Seed 42.
Label: "Illustrative model built from public information and synthetic data. Not company internal data."
Uses approved BOM v1.0 (00_BOM) and Milestone 2 consumption (inputs/). Output: data/*.csv. Exactly 10,000 PO lines.
"""
import os, math, numpy as np, pandas as pd
SEED = 42; rng = np.random.default_rng(SEED)
BASE = os.path.dirname(os.path.abspath(__file__)); IN = f"{BASE}/inputs/"; BOMD = f"{BASE}/00_BOM/"; OUT = os.environ.get("OUT_DIR", f"{BASE}/data/"); os.makedirs(OUT, exist_ok=True)
T0, T1 = pd.Timestamp("2024-07-01"), pd.Timestamp("2026-06-30"); BOM_VER = "1.0"; N_LINES = 10000
D = lambda ts: pd.Timestamp(ts).date()
# ---------------------------------------------------------------- approved BOM and Milestone 2 inputs (stop if a mapping is missing)
mm = pd.read_csv(BOMD + "material_master.csv").set_index("material_id"); bl = pd.read_csv(BOMD + "bom_lines.csv"); eq = pd.read_csv(BOMD + "equipment_master.csv"); el = pd.read_csv(BOMD + "equipment_material_links.csv"); scm = pd.read_csv(BOMD + "supplier_category_map.csv")
dem = pd.read_csv(IN + "m2_demand_daily.csv", parse_dates=["date"]); pol = pd.read_csv(IN + "m2_costs_and_policy.csv"); wells = pd.read_csv(IN + "m2_drilling_programme.csv"); dis = pd.read_csv(IN + "m2_supplier_disruption_events.csv")
assert {"M01", "M04", "M10", "M11"} <= set(mm.index) and set(bl.component_id) - {"M05"} == set(dem.material_id), "STOP: BOM component mapping missing"
LOT = pol.groupby("material_id").lot_size.first().to_dict(); MOQ = pol.groupby("material_id").MOQ.first().to_dict(); UV = {m: float(mm.loc[m, "unit_cost_PKR"]) for m in mm.index}
MATS = sorted(set(dem.material_id)); LOCS = ["LOC-F1", "LOC-F2", "LOC-DB"]
# ---------------------------------------------------------------- FX path (annual averages anchored to the report: FY25 279.70, FY26 280.77) and price indices
months = pd.period_range("2024-07", "2026-06", freq="M"); fx_raw = np.concatenate([np.linspace(278.6, 280.8, 12), np.linspace(279.9, 281.7, 12)]) + rng.normal(0, 0.25, 24)
fx_raw[:12] += 279.70 - fx_raw[:12].mean(); fx_raw[12:] += 280.77 - fx_raw[12:].mean(); FX = dict(zip([str(m) for m in months], np.round(fx_raw, 2)))
fx_at = lambda d: FX[str(pd.Timestamp(d).to_period("M"))] if T0 <= pd.Timestamp(d) <= T1 + pd.Timedelta(days=60) and str(pd.Timestamp(d).to_period("M")) in FX else (FX["2026-06"] if pd.Timestamp(d) > T1 else FX["2024-07"])
INFL_PKR, INFL_USD = 0.09, 0.03                                 # ASSUMED annual price drift for PKR-priced and USD-priced items
def idx(d, r): return (1 + r) ** ((pd.Timestamp(d) - pd.Timestamp("2025-07-01")).days / 365)
# ---------------------------------------------------------------- master tables
units = [("HQ-PROC", "Head office procurement", "department", "Islamabad (assumed)", "", "CC-100", 0, "Head of Supply Chain"), ("LOC-F1", "Field Store A", "site", "Sindh (assumed)", "", "CC-210", 0, "Field manager A"), ("LOC-F2", "Field Store B", "site", "Punjab (assumed)", "", "CC-220", 0, "Field manager B"), ("LOC-DB", "Drilling Base Store", "site", "Sindh (assumed)", "", "CC-230", 0, "Drilling manager"),
         ("DEP-PRD", "Production", "department", "", "LOC-F1", "CC-310", 2400, "Production manager"), ("DEP-DRL", "Drilling and workover", "department", "", "LOC-DB", "CC-320", 9000, "Drilling manager"), ("DEP-MNT", "Maintenance", "department", "", "LOC-F1", "CC-330", 3200, "Maintenance manager"),
         ("DEP-HSE", "HSE and quality", "department", "", "HQ-PROC", "CC-340", 150, "HSE manager"), ("DEP-FIN", "Finance", "department", "", "HQ-PROC", "CC-350", 0, "Finance manager"), ("DEP-STR", "Stores", "department", "", "LOC-F1", "CC-360", 0, "Stores manager")]
cs = pd.DataFrame(units, columns=["unit_id", "unit_name", "unit_type", "region", "parent_unit", "cost_centre", "annual_budget_PKR_m", "head_role"]); cs["provenance_tag"] = "ASSUMED"
APPROVAL = [("Department head", 0, 5_000_000), ("Procurement manager", 5_000_000, 25_000_000), ("Finance manager", 25_000_000, 100_000_000), ("Director", 100_000_000, 1e12)]   # PKR authority bands (ASSUMED)
bom_flat = bl[["bom_id", "version", "parent_sku", "component_id", "component_name", "quantity_per_parent", "parent_output_uom", "component_uom", "conversion_factor", "scrap_yield_percent", "net_requirement", "stock_uom", "criticality", "sourcing_type"]].rename(columns={"version": "bom_version"})
SERV = [("SV01", "Drilling contractor services (rig day rate)", "S01", "rig-day", 1_200_000), ("SV02", "Cementing and wireline services", "S02", "job", 2_500_000), ("SV03", "Produced water disposal", "S03", "job", 3_000_000), ("SV04", "Seismic and survey services", "S05", "job", 22_000_000), ("SV05", "Equipment repair and overhaul services", "S06", "job", 6_500_000)]
mats = []
for m in mm.index:
    mats.append(dict(item_id=m, item_type="material", item_name=mm.loc[m, "material_name"], category_id=mm.loc[m, "supplier_category_id"], uom=mm.loc[m, "stock_uom"], standard_price_FY26_PKR=UV[m], criticality=mm.loc[m, "criticality"], sourcing_type=mm.loc[m, "sourcing_type"], lead_time_days=int(mm.loc[m, "lead_time_days"]), moq=MOQ.get(m, mm.loc[m, "MOQ"]), lot_size=LOT.get(m, 1),
                     in_bom_v1=int(m in set(bl.component_id)), linked_equipment=";".join(el[el.material_id == m].equipment_id.unique()), provenance_tag="ASSUMED (BOM v1.0)"))
for r in eq.itertuples(): mats.append(dict(item_id=r.equipment_id, item_type="machine", item_name=r.equipment_name, category_id="", uom="unit", standard_price_FY26_PKR=None, criticality=r.criticality, sourcing_type="", lead_time_days=None, moq=None, lot_size=None, in_bom_v1=0, linked_equipment=r.equipment_id, provenance_tag="ASSUMED (BOM v1.0 equipment master)"))
for s in SERV: mats.append(dict(item_id=s[0], item_type="service", item_name=s[1], category_id=s[2], uom=s[3], standard_price_FY26_PKR=s[4], criticality="Medium", sourcing_type="Service", lead_time_days=30, moq=1, lot_size=1, in_bom_v1=0, linked_equipment="", provenance_tag="ASSUMED (service category in BOM supplier map; S06 added)"))
materials_machines = pd.DataFrame(mats)
# suppliers (generic, synthetic)
catmap = scm.set_index("category_id"); CATS = list(catmap.index) + ["S06"]
nsup = {"C01": 4, "C02": 3, "C03": 3, "C04": 4, "C05": 3, "C06": 3, "C07": 3, "C09": 5, "S01": 3, "S02": 3, "S03": 2, "S05": 2, "S06": 3}
ORIG = {"Imported": ["China", "UAE", "USA", "Germany"], "Domestic": ["Pakistan"], "Mixed": ["Pakistan", "China", "UAE"], "Service": ["Pakistan"]}
sup_rows = []
for c, n in nsup.items():
    src = catmap.loc[c, "sourcing_type"] if c in catmap.index else "Service"; cname = catmap.loc[c, "category_name"] if c in catmap.index else "Equipment repair and overhaul services (SERVICE)"
    for k in range(n):
        sid = f"SUP-{c}-{'ABCDE'[k]}"; imp = (src == "Imported") or (src == "Mixed" and k % 2 == 1)
        sup_rows.append(dict(supplier_id=sid, supplier_name=f"{cname.split(' (')[0]} supplier {'ABCDE'[k]} (synthetic)", category_id=c, origin="Import" if imp else "Local", country=(str(rng.choice(ORIG["Imported"])) if imp else "Pakistan"), currency="USD" if imp else "PKR",
                             default_payment_terms=("LC_SIGHT" if imp and k % 3 == 0 else "NET60" if imp else str(rng.choice(["NET30", "NET45", "NET60"], p=[0.45, 0.35, 0.2]))), lead_time_factor=round(1 + 0.12 * k + float(rng.normal(0, 0.03)), 3), price_factor=round(1 + [0, 0.025, -0.02, 0.05, -0.01][k] + float(rng.normal(0, 0.01)), 3),
                             base_defect_rate=round(float(rng.uniform(0.004, 0.02) * (1.0 + 0.4 * k)), 4), base_ontime_rate=round(float(np.clip(0.93 - 0.04 * k + rng.normal(0, 0.02), 0.6, 0.98)), 3), lt_sigma=round(0.30 if imp else 0.15, 2) + round(0.03 * k, 2), risk_rating=str(rng.choice(["Low", "Medium", "High"], p=[0.45, 0.4, 0.15])), sole_source_capable=int(k == 0 and c in ("C05", "C06")), provenance_tag="SYNTHETIC / ASSUMED"))
supplier_master = pd.DataFrame(sup_rows); SUPD = supplier_master.set_index("supplier_id"); BYCAT = {c: list(supplier_master[supplier_master.category_id == c].supplier_id) for c in CATS}
# ---------------------------------------------------------------- contracts (framework price agreements, USD-indexed for importers)
con_rows = []; cid = 0
MAT_CAT = {m: mm.loc[m, "supplier_category_id"] for m in MATS}; SERV_CAT = {s[0]: s[2] for s in SERV}
for m in MATS:
    if m in ("M10", "M16", "M17"): continue                                   # sole-source or event-driven: no framework contract
    for fy, (s, e) in (("FY25", ("2024-07-01", "2025-06-30")), ("FY26", ("2025-08-15" if m in ("M02", "M09", "M11") else "2025-07-01", "2026-06-30"))):
        for rank, sid in enumerate(BYCAT[MAT_CAT[m]][:2]):
            cid += 1; sp = SUPD.loc[sid]; std_fy = UV[m] / (1.09 if fy == "FY25" else 1.0); neg = float(rng.uniform(0.03, 0.08))
            price_pkr = std_fy * sp.price_factor * (1 - neg) * (1 if rank == 0 else 1.01)
            con_rows.append(dict(contract_id=f"CTR-{cid:04d}", supplier_id=sid, material_id=m, fiscal_year=fy, start_date=D(s), end_date=D(e), currency=sp.currency, agreed_unit_price_PKR_equiv=round(price_pkr, 2), agreed_unit_price_contract_ccy=round(price_pkr / (280 if sp.currency == "USD" else 1), 4), price_basis=("USD fixed, PKR at payment-date FX" if sp.currency == "USD" else "PKR fixed for the contract year"),
                                 negotiated_discount_vs_standard_pct=round(neg * 100, 2), volume_discount_threshold_qty=float(max(LOT.get(m, 1) * 10, MOQ.get(m, 1) * 5)), volume_discount_pct=round(float(rng.choice([2.0, 3.0, 4.0])), 1), min_annual_qty=None, payment_terms=sp.default_payment_terms, incoterm=("CFR Karachi" if sp.origin == "Import" else "DAP site"), contract_lead_time_days=int(round(mm.loc[m, "lead_time_days"] * sp.lead_time_factor * 0.9)), status="expired" if pd.Timestamp(e) < T1 else "active", provenance_tag="SYNTHETIC / ASSUMED"))
contracts = pd.DataFrame(con_rows)
# SV03 contracts (produced water disposal call-offs)
for fy, (s, e) in (("FY25", ("2024-07-01", "2025-06-30")), ("FY26", ("2025-07-01", "2026-06-30"))):
    cid += 1; sp = SUPD.loc["SUP-S03-A"]; con_rows.append(dict(contract_id=f"CTR-{cid:04d}", supplier_id="SUP-S03-A", material_id="SV03", fiscal_year=fy, start_date=D(s), end_date=D(e), currency="PKR", agreed_unit_price_PKR_equiv=round(3_000_000 / (1.09 if fy == "FY25" else 1) * 0.94, 2), agreed_unit_price_contract_ccy=round(3_000_000 / (1.09 if fy == "FY25" else 1) * 0.94, 2),
        price_basis="PKR fixed for the contract year", negotiated_discount_vs_standard_pct=6.0, volume_discount_threshold_qty=6.0, volume_discount_pct=3.0, min_annual_qty=None, payment_terms="NET45", incoterm="service", contract_lead_time_days=10, status="expired" if fy == "FY25" else "active", provenance_tag="SYNTHETIC / ASSUMED"))
contracts = pd.DataFrame(con_rows)
# ---------------------------------------------------------------- need events (requirements) from BOM consumption (Milestone 2) and the drilling programme
dem["month"] = dem.date.dt.to_period("M"); ev = []
def add_ev(item, site, date, qty, kind, eqp="", well=""): ev.append(dict(item_id=item, site=site, required_by=pd.Timestamp(date), qty=float(qty), kind=kind, equipment_id=eqp, well_id=well))
lotr = lambda q, lot: max(lot, math.ceil(q / lot - 1e-9) * lot)
lotn = lambda q, lot: max(lot, round(q / lot) * lot)
def alloc_lots(total, n, lot, alpha=3.0):
    units = max(int(round(total / lot)), n); w = rng.dirichlet(np.full(n, alpha)) * units; base = np.maximum(1, np.floor(w)).astype(int); diff = units - int(base.sum()); order = np.argsort(-(w - np.floor(w))); i = 0
    while diff != 0 and i < 100000:
        j = order[i % n]
        if diff > 0: base[j] += 1; diff -= 1
        elif base[j] > 1: base[j] -= 1; diff += 1
        i += 1
    return base * lot
EQL = {m: list(el[el.material_id == m].equipment_id.unique()) for m in MATS}
def eq_for(m, site):
    c = EQL.get(m, []); return str(rng.choice(c)) if c else ""
dbd = dem[(dem.material_id == "M04") & (dem.location_id == "LOC-DB") & (dem.gross_demand > 0)]; n_db = len(dbd)
for r in dbd.itertuples(): add_ev("M04", "LOC-DB", r.date, lotn(r.gross_demand, LOT["M04"]), "daily_rig_delivery", "E01")
TARGET = {"M01": 420, "M02": 700, "M03": 200, "M06": 850, "M07": 1500, "M08": 1400, "M09": 1750, "M04": 2000 - n_db}
for m, T in TARGET.items():
    sub = dem[(dem.material_id == m) & dem.location_id.isin(["LOC-F1", "LOC-F2"])]; cm = sub.groupby(["location_id", "month"]).gross_demand.sum(); cm = cm[cm > 0]
    raw = cm / cm.sum() * T; n = np.floor(raw).astype(int).clip(lower=1); rem = T - int(n.sum())
    order = (raw - np.floor(raw)).sort_values(ascending=False).index; k = 0
    while rem != 0:
        key = order[k % len(order)]; step = 1 if rem > 0 else -1
        if n[key] + step >= 1: n[key] += step; rem -= step
        k += 1
    for (loc, mo), cnt in n.items():
        g = sub[(sub.location_id == loc) & (sub.month == mo)]; w = g.gross_demand.values + 1e-9; days = rng.choice(g.date.values, size=int(cnt), p=w / w.sum()); days = np.sort(days)
        q = alloc_lots(cm[(loc, mo)], int(cnt), LOT[m]); 
        for d_, q_ in zip(days, q): add_ev(m, loc, d_, q_, "call_off", eq_for(m, loc))
for m in ("M10", "M11", "M12", "M13", "M15", "M16", "M17"):
    for r in dem[(dem.material_id == m) & (dem.gross_demand > 0)].itertuples(): add_ev(m, r.location_id, r.date, lotn(r.gross_demand, LOT[m]), "event", eq_for(m, r.location_id))
mud = dem[(dem.material_id == "M14") & (dem.gross_demand > 0)].sort_values("date"); chunks = np.array_split(np.arange(len(mud)), 184)
for ch in chunks:
    g = mud.iloc[ch]; add_ev("M14", "LOC-DB", g.date.iloc[0] - pd.Timedelta(days=3), lotn(g.gross_demand.sum(), LOT["M14"]), "mud_batch", "E01")
wells["spud_date"] = pd.to_datetime(wells.spud_date); W = [(w.well_id, w.spud_date, int(w.duration_days)) for w in wells.itertuples()]
for wid, sp, du in W:
    for off in (0, 15, 30): add_ev("SV01", "LOC-DB", sp + pd.Timedelta(days=off), 15, "service", "E01", wid)
    for off in (3, 18, 35, du - 2): add_ev("SV02", "LOC-DB", sp + pd.Timedelta(days=off), 1, "service", "E01", wid)
for mo in months:
    for loc in ("LOC-F1", "LOC-F2"):
        for dd in (5, 15, 25): add_ev("SV03", loc, mo.start_time + pd.Timedelta(days=dd), 1, "service", "E05")
    add_ev("SV04", "LOC-F1", mo.start_time + pd.Timedelta(days=10), 1, "service", "")
n_serv_fixed = sum(1 for e in ev if e["item_id"].startswith("SV")); R = N_LINES - len(ev)
assert R > 0, f"too many events: {len(ev)}"
EQW = eq.set_index("equipment_id").criticality.map({"High": 3, "Medium": 2, "Low": 1}); eqs = list(EQW.index); eqp_ = (EQW / EQW.sum()).values; SITE_OF_EQ = {e: ("LOC-DB" if e == "E01" else "LOC-F1" if i % 2 == 0 else "LOC-F2") for i, e in enumerate(eqs)}
for i in range(R):
    e_ = str(rng.choice(eqs, p=eqp_)); d_ = T0 + pd.Timedelta(days=int(rng.integers(20, 730))); add_ev("SV05", SITE_OF_EQ[e_], d_, 1, "service", e_)
events = pd.DataFrame(ev).sort_values(["required_by", "item_id"]).reset_index(drop=True); events = events[events.required_by <= T1].reset_index(drop=True)
assert len(events) <= N_LINES; 
while len(events) < N_LINES:                                       # top up (events dropped for falling after the horizon) with repair jobs
    e_ = str(rng.choice(eqs, p=eqp_)); d_ = T0 + pd.Timedelta(days=int(rng.integers(20, 725))); events.loc[len(events)] = dict(item_id="SV05", site=SITE_OF_EQ[e_], required_by=d_, qty=1.0, kind="service", equipment_id=e_, well_id="")
events = events.sort_values(["required_by", "item_id"]).reset_index(drop=True); assert len(events) == N_LINES
med = events[events.item_id.isin(MATS)].groupby("item_id").qty.median()
for i_, r_ in contracts.iterrows():                                  # volume-discount threshold = about 90% of the typical call-off quantity, so roughly half of call-offs qualify
    if r_.material_id in med.index: contracts.at[i_, "volume_discount_threshold_qty"] = float(max(LOT.get(r_.material_id, 1), math.ceil(0.9 * med[r_.material_id] / LOT.get(r_.material_id, 1)) * LOT.get(r_.material_id, 1)))
# ---------------------------------------------------------------- pricing helpers
STD_FY = lambda item, d: (UV[item] if item in UV else next(s[4] for s in SERV if s[0] == item)) / (1.09 if pd.Timestamp(d) < pd.Timestamp("2025-07-01") else 1.0)
def item_cat(item): return MAT_CAT[item] if item in MAT_CAT else SERV_CAT[item]
def mkt_pkr(item, sid, d):
    base = UV[item] if item in UV else next(s[4] for s in SERV if s[0] == item); s = SUPD.loc[sid]; dy = (pd.Timestamp(d) - pd.Timestamp("2025-07-01")).days / 365.25
    pkr = base * ((1 + INFL_USD) ** dy) * (fx_at(d) / 280.0) if s.currency == "USD" else base * ((1 + INFL_PKR) ** dy)
    return pkr * s.price_factor
def lead_days(item, sid, contract=False):
    base = int(mm.loc[item, "lead_time_days"]) if item in mm.index else 30
    return max(2, int(round(base * SUPD.loc[sid, "lead_time_factor"] * (0.9 if contract else 1.0))))
def active_contracts(item, d):
    c = contracts[(contracts.material_id == item) & (pd.to_datetime(contracts.start_date) <= d) & (pd.to_datetime(contracts.end_date) >= d)]; return c
def band(v): return 0 if v < 5e6 else 1 if v < 25e6 else 2 if v < 100e6 else 3
PRD = {0: (1, 3), 1: (2, 5), 2: (3, 8), 3: (5, 12)}; CYC = {"quotation": (6, 12), "limited_tender": (15, 30), "open_tender": (35, 70), "emergency": (1, 3)}
# ---------------------------------------------------------------- sourcing: method, RFQ events, bids, awards, then per-line suppliers, prices and dates
DEPT = lambda item, kind: "DEP-DRL" if (item in ("M11", "M12", "M13", "M14", "M15", "M16", "M17", "SV01", "SV02") or kind == "daily_rig_delivery") else ("DEP-MNT" if item in ("M07", "M08", "M09", "M10", "SV05") else "DEP-PRD")
L = []
for i, e in events.iterrows():
    item, req, qty = e.item_id, e.required_by, e.qty; std = STD_FY(item, req); est = qty * std * 1.03; crit = mm.loc[item, "criticality"] if item in mm.index else "Medium"; ac = active_contracts(item, req)
    prio = "Critical" if (crit == "High" and e.kind != "call_off") else ("Urgent" if rng.random() < 0.12 else "Normal")
    if item == "M10": method = "SINGLE_SOURCE" if rng.random() < 0.6 else "RFQ"
    elif item in ("M16", "M17") or (item.startswith("SV") and item != "SV03"): method = "RFQ"
    elif len(ac) > 0: method = "CONTRACT_CALLOFF" if rng.random() < (0.88 if e.kind == "call_off" else 0.75) else ("EMERGENCY" if rng.random() < 0.25 else "RFQ")
    else: method = "EMERGENCY" if rng.random() < 0.12 else "RFQ"
    L.append(dict(i=i, item=item, site=e.site, req=req, qty=qty, kind=e.kind, eqp=e.equipment_id, well=e.well_id, std=std, est=est, prio=prio, method=method, contract_active=int(len(ac) > 0), dept=DEPT(item, e.kind), cat=item_cat(item)))
LD = pd.DataFrame(L)
# RFQ groups: package = item x month (materials) or item x quarter (services)
LD["period"] = np.where(LD.item.str.startswith("SV"), LD.req.dt.to_period("Q").astype(str), LD.req.dt.to_period("M").astype(str)); rf = LD[LD.method == "RFQ"]
rfq_rows, bid_rows, eval_rows, award_rows = [], [], [], []; GRP = {}; rid = bid = ev_ = aw = 0
for (item, per), g in rf.groupby(["item", "period"]):
    rid += 1; tot = g.est.sum(); rtype = "quotation" if tot < 2e6 else ("limited_tender" if tot < 20e6 else "open_tender"); cyc = int(rng.integers(CYC[rtype][0], CYC[rtype][1] + 1)); L0 = int(mm.loc[item, "lead_time_days"]) if item in mm.index else 30
    award_date = g.req.min() - pd.Timedelta(days=L0 + 5 + int(rng.integers(0, 4))); rfq_date = award_date - pd.Timedelta(days=cyc); close = rfq_date + pd.Timedelta(days=max(3, int(cyc * 0.6)))
    cats = BYCAT[item_cat(item)]; inv_n = min(len(cats), int(rng.integers(3, 6)) if rtype != "quotation" else min(3, len(cats))); invited = list(rng.choice(cats, size=inv_n, replace=False)); bids = []
    ref = STD_FY(item, award_date) * 1.03
    for sid in invited:
        s = SUPD.loc[sid]; resp = rng.random() > 0.08; price_pkr = mkt_pkr(item, sid, award_date) * float(rng.uniform(0.96, 1.06)); comp = bool(resp and rng.random() > 0.06)
        bid += 1; bids.append(dict(bid_id=f"BID-{bid:05d}", rfq_id=f"RFQ-{rid:04d}", supplier_id=sid, bid_date=D(rfq_date + pd.Timedelta(days=int(rng.integers(1, max(2, int(cyc * 0.6)))))), currency=s.currency, quoted_unit_price_PKR_equiv=round(price_pkr, 2), quoted_unit_price_ccy=round(price_pkr / (fx_at(award_date) if s.currency == "USD" else 1), 4),
                                   quoted_lead_time_days=lead_days(item, sid) if item in mm.index else 30, payment_terms_offered=s.default_payment_terms, validity_days=int(rng.choice([30, 60, 90])), responsive=int(resp), technically_compliant=int(comp), tech=float(rng.uniform(62, 96))))
    ok = [b for b in bids if b["responsive"] and b["technically_compliant"]]
    if not ok: ok = [bids[0]]; bids[0]["responsive"] = bids[0]["technically_compliant"] = 1
    pmin = min(b["quoted_unit_price_PKR_equiv"] for b in ok)
    for b in bids:
        ev_ += 1; cs_ = 100 * pmin / b["quoted_unit_price_PKR_equiv"] if b in ok else 0; ts = b["tech"] if b in ok else 0; tot_s = 0.3 * ts + 0.7 * cs_; b["total"] = tot_s
    best = max(ok, key=lambda b: b["total"]); rank = {b["bid_id"]: r_ + 1 for r_, b in enumerate(sorted(bids, key=lambda b: -b["total"]))}
    for b in bids:
        eval_rows.append(dict(eval_id=f"EVL-{len(eval_rows)+1:05d}", rfq_id=b["rfq_id"], bid_id=b["bid_id"], supplier_id=b["supplier_id"], technical_score=round(b["tech"] if b in ok else 0, 1), commercial_score=round(100 * pmin / b["quoted_unit_price_PKR_equiv"] if b in ok else 0, 1), technical_weight=0.3, commercial_weight=0.7, total_score=round(b["total"], 1), rank=rank[b["bid_id"]],
                              evaluation_result=("awarded" if b is best else ("disqualified" if b not in ok else "not awarded")), evaluator_role="Procurement manager" if rtype != "open_tender" else "Tender committee", evaluation_date=D(award_date - pd.Timedelta(days=1)), lowest_price_flag=int(b["quoted_unit_price_PKR_equiv"] == pmin), comment=("non-responsive" if not b["responsive"] else "technically non-compliant" if not b["technically_compliant"] else "")))
    aw += 1; awid = f"AWD-{aw:05d}"; award_rows.append(dict(award_id=awid, rfq_id=f"RFQ-{rid:04d}", item_id=item, supplier_id=best["supplier_id"], award_date=D(award_date), currency=best["currency"], awarded_unit_price_ccy=best["quoted_unit_price_ccy"], awarded_unit_price_PKR_equiv=best["quoted_unit_price_PKR_equiv"], reference_price_PKR=round(ref, 2),
                                                          saving_vs_reference_pct=round((ref - best["quoted_unit_price_PKR_equiv"]) / ref * 100, 2), award_basis=("QCBS 30/70" if rtype != "quotation" else "lowest compliant quote"), awarded_qty=float(g.qty.sum()), contract_id=""))
    rfq_rows.append(dict(rfq_id=f"RFQ-{rid:04d}", rfq_type=rtype, item_id=item, category_id=item_cat(item), package_period=per, rfq_date=D(rfq_date), closing_date=D(close), award_date=D(award_date), invited_suppliers=inv_n, bids_received=int(sum(b["responsive"] for b in bids)), estimated_value_PKR=round(tot), reference_price_PKR=round(ref, 2), evaluation_method="QCBS 30 technical / 70 commercial", linked_pr_lines=len(g), awarded_supplier_id=best["supplier_id"], status="awarded", bom_version=BOM_VER))
    for b in bids: bid_rows.append({k: v for k, v in b.items() if k not in ("total", "tech")})
    GRP[(item, per)] = dict(rfq_id=f"RFQ-{rid:04d}", award_id=awid, supplier=best["supplier_id"], price_ccy=best["quoted_unit_price_ccy"], price_pkr=best["quoted_unit_price_PKR_equiv"], award_date=award_date, rfq_date=rfq_date, cycle=cyc, type=rtype)
rfq_events = pd.DataFrame(rfq_rows); supplier_bids = pd.DataFrame(bid_rows); bid_evaluations = pd.DataFrame(eval_rows)
# per-line supplier, price and date chain
DISR = [(pd.Timestamp(r.start), pd.Timestamp(r.end), r.extra_days, r.supplier_id if isinstance(r.supplier_id, str) else "", r.sourcing_type if isinstance(r.sourcing_type, str) else "") for r in dis.itertuples()]
def disruption(sid, d):
    for a, b, x, s_, st_ in DISR:
        if a <= d <= b and ((s_ and s_ == sid) or (st_ == "Domestic" and SUPD.loc[sid, "origin"] == "Local") or (st_ == "Imported" and SUPD.loc[sid, "origin"] == "Import")): return x
    return 0
rows = []
for r in LD.itertuples():
    item = r.item; m = r.method; req = r.req; contract_id = ""; rfq_id = ""; award_id = ""; cyc = 0
    if m == "CONTRACT_CALLOFF":
        ac = active_contracts(item, req); w = np.array([0.8 if k == 0 else 0.2 for k in range(len(ac))]); ci = ac.iloc[int(rng.choice(len(ac), p=w / w.sum()))]; sid = ci.supplier_id; contract_id = ci.contract_id; s = SUPD.loc[sid]
        ccy = ci.currency; price_ccy = ci.agreed_unit_price_contract_ccy; price_pkr_base = ci.agreed_unit_price_PKR_equiv
    elif m == "SINGLE_SOURCE":
        sid = BYCAT[r.cat][0]; s = SUPD.loc[sid]; ccy = s.currency; price_pkr_base = mkt_pkr(item, sid, req) * 1.04; price_ccy = None
    elif m == "EMERGENCY":
        c_ = BYCAT[r.cat]; sid = str(rng.choice(c_)); s = SUPD.loc[sid]; ccy = s.currency; price_pkr_base = mkt_pkr(item, sid, req) * float(rng.uniform(1.15, 1.30)); price_ccy = None; cyc = int(rng.integers(1, 4))
    else:
        grp = GRP[(item, r.period)]; sid = grp["supplier"]; s = SUPD.loc[sid]; ccy = s.currency; price_pkr_base = grp["price_pkr"]; price_ccy = grp["price_ccy"]; rfq_id = grp["rfq_id"]; award_id = grp["award_id"]; cyc = grp["cycle"]
    L_p = lead_days(item, sid, m == "CONTRACT_CALLOFF"); bnd = band(r.est); d_pr = int(rng.integers(PRD[bnd][0], PRD[bnd][1] + 1)) if m != "EMERGENCY" else int(rng.integers(1, 3))
    planned = req - pd.Timedelta(days=L_p + int(rng.integers(0, 7)))
    if m == "RFQ": pr_date = GRP[(item, r.period)]["rfq_date"] - pd.Timedelta(days=d_pr + int(rng.integers(1, 5))); ready = pd.Timestamp(GRP[(item, r.period)]["award_date"]) ; pr_app = pr_date + pd.Timedelta(days=d_pr)
    else: pr_date = planned - pd.Timedelta(days=6 + d_pr + cyc + int(rng.integers(0, 4))); pr_app = pr_date + pd.Timedelta(days=d_pr); ready = pr_app + pd.Timedelta(days=cyc)
    po_issue = max(planned, ready + pd.Timedelta(days=6 + int(rng.integers(0, 3)))); po_issue = min(max(po_issue, T0 + pd.Timedelta(days=int(rng.integers(0, 4)))), T1)
    promised = po_issue + pd.Timedelta(days=L_p); fx_po = fx_at(po_issue)
    if price_ccy is None: price_ccy = price_pkr_base / (fx_at(req) if ccy == "USD" else 1)           # direct buys priced in the supplier currency
    pkr = price_ccy * (fx_po if ccy == "USD" else 1) if (m in ("CONTRACT_CALLOFF", "RFQ") or ccy == "USD") else price_pkr_base
    ref = STD_FY(item, po_issue) * 1.03; dp = ci.volume_discount_pct if m == "CONTRACT_CALLOFF" and r.qty >= ci.volume_discount_threshold_qty else 0.0
    tax = 0.18 if not item.startswith("SV") else 0.16
    rows.append(dict(i=r.i, item_id=item, item_type="material" if item in mm.index else "service", ship_to_site=r.site, equipment_id=r.eqp, well_id=r.well, qty=r.qty, required_by=req, std_price=round(r.std, 2), reference_price=round(ref, 2), priority=r.prio, method=m, contract_id=contract_id, contract_active=r.contract_active, rfq_id=rfq_id, award_id=award_id, supplier_id=sid, currency=ccy,
                     unit_price_ccy=round(float(price_ccy), 4), fx_po=fx_po, unit_price_PKR=round(float(pkr), 2), agreed_disc_pct=float(dp), lead=L_p, d_pr=d_pr, band=bnd, pr_date=pr_date, pr_approved=pr_app, po_issue=po_issue, promised=promised, dept=r.dept, cat=r.cat, tax=tax, est_value=r.est, kind=r.kind, disruption_extra=disruption(sid, po_issue)))
LN = pd.DataFrame(rows).sort_values(["po_issue", "i"]).reset_index(drop=True); LN["po_line_id"] = [f"POL-{k+1:06d}" for k in range(len(LN))]
LN["line_value_PKR"] = (LN.qty * LN.unit_price_PKR).round(2)
print("lines", len(LN), LN.method.value_counts().to_dict(), "suppliers used", LN.supplier_id.nunique(), "RFQ events", len(rfq_events), "bids", len(supplier_bids), "awards", len(award_rows))
print("spend PKR bn", round(LN.line_value_PKR.sum() / 1e9, 2), "PO issue range", LN.po_issue.min().date(), LN.po_issue.max().date(), "PR min", LN.pr_date.min().date())
# ---------------------------------------------------------------- PR headers, lines, approvals
CC = cs.set_index("unit_id").cost_centre.to_dict(); NAMES_USERS = [f"USR-{k:03d}" for k in range(1, 41)]
LN["pr_key"] = LN.ship_to_site + "|" + LN.dept + "|" + LN.pr_date.dt.strftime("%Y-%m-%d") + "|" + LN.band.astype(str) + "|" + LN.d_pr.astype(str)
keys = sorted(LN.pr_key.unique(), key=lambda k: (k.split("|")[2], k)); PRID = {k: f"PR-{n+1:05d}" for n, k in enumerate(keys)}; LN["pr_id"] = LN.pr_key.map(PRID)
LN["pr_line_id"] = [f"PRL-{k+1:06d}" for k in range(len(LN))]
pr_h = []
for k, g in LN.groupby("pr_id"):
    f0 = g.iloc[0]; prio = "Critical" if (g.priority == "Critical").any() else ("Urgent" if (g.priority == "Urgent").any() else "Normal")
    pr_h.append(dict(pr_id=k, pr_date=D(f0.pr_date), site_id=f0.ship_to_site, department_id=f0.dept, requester_id=str(rng.choice(NAMES_USERS)), cost_centre=CC[f0.dept], priority=prio, total_est_value_PKR=round(float(g.est_value.sum())), approval_band=int(f0.band), approval_levels=int(f0.band) + 1, approval_days=int(f0.d_pr), approved_date=D(f0.pr_approved),
                     purpose=("Replenishment call-off against BOM consumption" if (g.kind == "call_off").all() else "Well programme requirement" if (g.well_id != "").any() else "Maintenance or service requirement"), line_count=len(g), status="approved", bom_version=BOM_VER))
pr_headers = pd.DataFrame(pr_h)
cancel_reasons = ["Requirement changed after planning review", "Budget not released", "Duplicate of an earlier requisition", "Stock available at another store", "Specification under revision"]
extra = LN.sample(450, random_state=SEED).copy(); extra["line_status"] = np.where(rng.random(450) < 0.65, "cancelled", "rejected"); extra["pr_line_id"] = [f"PRL-{len(LN)+k+1:06d}" for k in range(450)]; extra["qty"] = (extra.qty * rng.uniform(0.4, 1.0, 450)).round(2)
pr_l = []
for r in LN.itertuples(): pr_l.append(dict(pr_line_id=r.pr_line_id, pr_id=r.pr_id, item_id=r.item_id, item_type=r.item_type, quantity=r.qty, uom=(mm.loc[r.item_id, "stock_uom"] if r.item_id in mm.index else next(s[3] for s in SERV if s[0] == r.item_id)), est_unit_price_PKR=round(r.std_price * 1.03, 2), est_value_PKR=round(r.est_value), required_by_date=D(r.required_by), equipment_id=r.equipment_id, well_id=r.well_id, bom_id=("BOM-WELL" if r.item_id in ("M11", "M12", "M13", "M14", "M15", "M16", "M17") or r.ship_to_site == "LOC-DB" and r.item_id == "M04" else "BOM-OP" if r.item_id in mm.index else ""), line_status="converted to PO", po_line_id=r.po_line_id, sourcing_route=r.method, line_reason=""))
for r in extra.itertuples(): pr_l.append(dict(pr_line_id=r.pr_line_id, pr_id=r.pr_id, item_id=r.item_id, item_type=r.item_type, quantity=r.qty, uom=(mm.loc[r.item_id, "stock_uom"] if r.item_id in mm.index else next(s[3] for s in SERV if s[0] == r.item_id)), est_unit_price_PKR=round(r.std_price * 1.03, 2), est_value_PKR=round(r.qty * r.std_price * 1.03), required_by_date=D(r.required_by), equipment_id=r.equipment_id, well_id=r.well_id, bom_id="", line_status=r.line_status, po_line_id="", sourcing_route="", line_reason=str(rng.choice(cancel_reasons))))
pr_lines = pd.DataFrame(pr_l); pr_lines["line_no"] = pr_lines.groupby("pr_id").cumcount() + 1; pr_lines["bom_version"] = BOM_VER
pr_a = []; ai = 0
for h in pr_headers.itertuples():
    lv = h.approval_levels; days = np.array([1] * lv) if h.approval_days <= lv else np.array([1] * lv) + np.bincount(rng.integers(0, lv, h.approval_days - lv), minlength=lv); cum = 0
    for k in range(lv):
        cum += int(days[k]); ai += 1; pr_a.append(dict(approval_id=f"PRA-{ai:06d}", pr_id=h.pr_id, pr_line_id="", approval_level=k + 1, approver_role=APPROVAL[k][0], approver_id=str(rng.choice(NAMES_USERS)), submitted_date=h.pr_date, action_date=D(pd.Timestamp(h.pr_date) + pd.Timedelta(days=cum)), decision="approved", comment=""))
for r in extra[extra.line_status == "rejected"].itertuples():
    ai += 1; pr_a.append(dict(approval_id=f"PRA-{ai:06d}", pr_id=r.pr_id, pr_line_id=r.pr_line_id, approval_level=1, approver_role=APPROVAL[0][0], approver_id=str(rng.choice(NAMES_USERS)), submitted_date=D(r.pr_date), action_date=D(r.pr_date + pd.Timedelta(days=int(rng.integers(1, 4)))), decision="rejected", comment=str(rng.choice(cancel_reasons))))
pr_approvals = pd.DataFrame(pr_a)
# ---------------------------------------------------------------- PO headers, lines, approval history
LN["pay_terms"] = [(contracts.set_index("contract_id").loc[c, "payment_terms"] if c else SUPD.loc[s, "default_payment_terms"]) for c, s in zip(LN.contract_id, LN.supplier_id)]
LN["incoterm"] = ["CFR Karachi" if SUPD.loc[s, "origin"] == "Import" and not i.startswith("SV") else ("DAP site" if not i.startswith("SV") else "service") for s, i in zip(LN.supplier_id, LN.item_id)]
LN["po_key"] = LN.supplier_id + "|" + LN.ship_to_site + "|" + LN.po_issue.dt.strftime("%Y-%m-%d"); pkeys = sorted(LN.po_key.unique(), key=lambda k: (k.split("|")[2], k)); POID = {k: f"PO-{n+1:05d}" for n, k in enumerate(pkeys)}; LN["po_id"] = LN.po_key.map(POID)
BUYERS = [f"BUY-{k:02d}" for k in range(1, 13)]; po_h = []; po_a = []; hi = 0
for k, g in LN.groupby("po_id"):
    f0 = g.iloc[0]; tot = float(g.line_value_PKR.sum()); lv = 1 + sum(tot >= a[1] for a in APPROVAL[:-1]); dpo = int(min(6, lv + rng.integers(0, 2))); issue = f0.po_issue
    retro = rng.random() < 0.02; skip = (not retro) and rng.random() < 0.015 and lv >= 2; shown = lv - 1 if skip else lv
    final = issue + pd.Timedelta(days=int(rng.integers(1, 6))) if retro else issue - pd.Timedelta(days=int(rng.integers(0, 2)))
    po_h.append(dict(po_id=k, supplier_id=f0.supplier_id, ship_to_site=f0.ship_to_site, buyer_id=str(rng.choice(BUYERS)), po_issue_date=D(issue), approval_complete_date=D(final), currency=f0.currency, fx_rate_at_po=f0.fx_po, payment_terms=f0.pay_terms, incoterm=f0.incoterm,
                     total_value_ccy=round(float((g.qty * g.unit_price_ccy).sum()), 2), total_value_PKR=round(tot, 2), tax_amount_PKR=round(float((g.line_value_PKR * g.tax).sum()), 2), po_type=("emergency" if (g.method == "EMERGENCY").any() else "service" if g.item_type.eq("service").all() else "call-off" if (g.method == "CONTRACT_CALLOFF").all() else "standard"),
                     approval_levels_required=lv, approval_levels_recorded=shown, within_authority_flag=int(not skip), approved_before_issue_flag=int(not retro), line_count=len(g), bom_version=BOM_VER))
    cum = (final - pd.Timedelta(days=dpo)) if not retro else (issue - pd.Timedelta(days=dpo))
    for j in range(shown):
        cum = cum + pd.Timedelta(days=max(0, int(dpo // max(1, shown)))); a_d = final if (j == shown - 1) else min(cum, final); hi += 1
        po_a.append(dict(history_id=f"POA-{hi:06d}", po_id=k, approval_level=j + 1, approver_role=APPROVAL[j][0], approver_id=str(rng.choice(NAMES_USERS)), authority_limit_PKR=(None if APPROVAL[j][2] > 1e11 else APPROVAL[j][2]), action_date=D(a_d), decision="approved", note=("approved after issue (retroactive)" if retro and j == shown - 1 else "required level skipped" if skip and j == shown - 1 else "")))
po_headers = pd.DataFrame(po_h); po_approval_history = pd.DataFrame(po_a)
print("PR headers", len(pr_headers), "PR lines", len(pr_lines), "PR approvals", len(pr_approvals), "PO headers", len(po_headers), "PO approvals", len(po_approval_history), "retroactive", int((po_headers.approved_before_issue_flag == 0).sum()), "outside authority", int((po_headers.within_authority_flag == 0).sum()))
# ---------------------------------------------------------------- awards for direct buys, then deliveries (ASN, GRN), inspections and NCRs
for r in LN[LN.method.isin(["SINGLE_SOURCE", "EMERGENCY"])].itertuples():
    aw += 1; award_rows.append(dict(award_id=f"AWD-{aw:05d}", rfq_id="", item_id=r.item_id, supplier_id=r.supplier_id, award_date=D(r.pr_approved), currency=r.currency, awarded_unit_price_ccy=r.unit_price_ccy, awarded_unit_price_PKR_equiv=r.unit_price_PKR, reference_price_PKR=r.reference_price, saving_vs_reference_pct=round((r.reference_price - r.unit_price_PKR) / r.reference_price * 100, 2),
                                    award_basis=("single source negotiation" if r.method == "SINGLE_SOURCE" else "emergency purchase"), awarded_qty=r.qty, contract_id=""))
sourcing_awards = pd.DataFrame(award_rows)
LN["award_id"] = np.where(LN.award_id == "", "", LN.award_id)
dmap = {}
for r in sourcing_awards[sourcing_awards.rfq_id == ""].itertuples(): pass
INSPECT = {m: (1.0 if m in ("M01", "M02", "M03", "M04", "M06", "M10", "M11", "M12", "M13", "M14", "M15", "M16", "M17") else 0.3) for m in MATS}
BASEFACTOR = {"M10": 1.6, "M15": 1.3, "M11": 1.2, "M12": 1.2, "M04": 1.0, "M09": 1.1}
NARR = {"M01": ["Viscosity outside specification in {n} drums", "Active content below minimum in batch {b}"], "M02": ["Active content below minimum in batch {b}", "Drums received with damaged seals ({n} drums)"], "M03": ["Scale-inhibition test below specification in batch {b}", "Drums leaking on receipt ({n} drums)"], "M04": ["Water content above limit in tanker sample", "Density out of range in tanker {b}"],
        "M06": ["Wrong viscosity grade delivered ({n} drums)", "Contaminated drums found ({n} drums)"], "M07": ["Micron rating does not match the specification ({n} elements)", "Damaged filter media ({n} elements)"], "M08": ["Wrong elastomer grade in {n} kits", "Dimensional deviation on {n} kits"], "M09": ["Pressure test failure on {n} valves", "Wrong trim material on {n} valves"],
        "M10": ["Motor insulation resistance below limit on {n} unit(s)", "Shaft runout above tolerance on {n} unit(s)"], "M11": ["Wall thickness below tolerance on {n} joints", "Thread damage on {n} joints", "Missing mill certificates for heat {b}"], "M12": ["Thread damage on {n} joints", "Drift test failure on {n} joints"],
        "M13": ["Moisture-affected bags ({n} bags)", "Thickening time out of specification in batch {b}"], "M14": ["Barite density below specification in lot {b}", "Bentonite yield low in lot {b}"], "M15": ["Cutter damage found on receipt ({n} bit(s))", "Wrong IADC code on {n} bit(s)"], "M16": ["Pressure rating certificate missing for the wellhead set", "Seal surface damage found on receipt"], "M17": ["Packer element damaged on {n} set(s)", "Nipple profile out of tolerance"]}
RESP = ["Supplier confirms the defect and will replace the affected quantity", "Supplier disputes the finding and requests a joint retest", "Supplier accepts the finding and offers a credit note", "Supplier attributes the defect to transport damage and will review packaging", "Supplier root cause: batch not released by their QA; shipped in error", "Supplier proposes use-as-is with a price concession"]
CORR = ["Batch quarantined and incoming test frequency doubled for the next 5 deliveries", "Supplier to add pre-shipment inspection and send test certificates", "Packaging and handling procedure revised by supplier", "Supplier QA audit scheduled within 60 days", "Corrective action closed after two clean consecutive deliveries"]
DISP = ["credit note", "return and replace", "use as is with concession", "rework by supplier"]; DISPP = [0.45, 0.30, 0.12, 0.13]
asn_r, grn_h_r, grn_l_r, qi_r, ncr_r = [], [], [], [], []; gid = {}; gi = ai_ = qi = nc = 0; line_state = {}
for r in LN.itertuples():
    s = SUPD.loc[r.supplier_id]; sig = float(s.lt_sigma) if r.item_type == "material" else 0.12; cfac = 0.90 + 0.8 * max(0.0, 0.93 - float(s.base_ontime_rate))
    slip = float(rng.lognormal(math.log(cfac) - 0.5 * sig**2, sig)); days = max(1, int(round(r.lead * slip))) + int(r.disruption_extra); first = r.po_issue + pd.Timedelta(days=days)
    lot = LOT.get(r.item_id, 1); parts = [(first, r.qty)]
    if r.qty >= 2 * lot and rng.random() < 0.26 and r.item_type == "material":
        f1 = float(rng.uniform(0.5, 0.8)); q1 = max(lot, round(r.qty * f1 / lot) * lot); q1 = min(q1, r.qty - lot) if r.qty > lot else r.qty; gap = int(rng.integers(3, 26) if s.origin == "Local" else rng.integers(10, 41)); parts = [(first, q1), (first + pd.Timedelta(days=gap), r.qty - q1)]
        if rng.random() < 0.15 and parts[1][1] >= 2 * lot: q2 = max(lot, round(parts[1][1] * 0.5 / lot) * lot); parts = [parts[0], (parts[1][0], parts[1][1] - q2), (parts[1][0] + pd.Timedelta(days=int(rng.integers(3, 20))), q2)]
    line_state[r.po_line_id] = dict(parts=parts, first=first, days=days)
    for seq, (d_, q_) in enumerate(parts, 1):
        if d_ > T1: continue
        key = (r.po_id, d_.strftime("%Y-%m-%d"))
        if key not in gid: gi += 1; gid[key] = f"GRN-{gi:06d}"; grn_h_r.append(dict(grn_id=gid[key], po_id=r.po_id, supplier_id=r.supplier_id, site_id=r.ship_to_site, grn_date=D(d_), posting_date=D(d_ + pd.Timedelta(days=int(rng.integers(0, 2)))), delivery_note_no=f"DN-{int(rng.integers(100000, 999999))}", received_by=str(rng.choice(NAMES_USERS)), status="posted", receipt_type=("service entry" if r.item_type == "service" else "goods receipt")))
        gl = f"GRL-{len(grn_l_r)+1:06d}"; ins = r.item_type == "material" and rng.random() < INSPECT[r.item_id]
        ship_days = 0 if r.item_type == "service" else (int(rng.integers(6, 36)) if s.origin == "Import" else int(rng.integers(1, 5)))
        ai_ += 1; asn_r.append(dict(asn_id=f"ASN-{ai_:06d}", po_id=r.po_id, po_line_id=r.po_line_id, supplier_id=r.supplier_id, ship_date=D(d_ - pd.Timedelta(days=ship_days)), eta_date=D(d_ + pd.Timedelta(days=int(rng.integers(-1, 2)))), shipped_qty=q_, mode=("service" if r.item_type == "service" else ("sea" if s.origin == "Import" and ship_days > 20 else "air" if s.origin == "Import" else "road")), carrier=("service crew" if r.item_type == "service" else f"Carrier {int(rng.integers(1, 9))} (synthetic)"), tracking_ref=f"TRK-{int(rng.integers(10**7, 10**8))}", incoterm=r.incoterm, delay_flag=int(d_ > r.promised), status="delivered"))
        acc, rej, pend = q_, 0.0, 0.0; insp_date = d_ + pd.Timedelta(days=int(rng.integers(0, 3))); res = "not inspected"; dr = 0.0; dc = ""
        if ins:
            if insp_date > T1: pend, acc, res = q_, 0.0, "pending"
            else:
                p_ev = min(0.4, 0.03 + 6 * float(s.base_defect_rate) * BASEFACTOR.get(r.item_id, 1.0))
                dr = float(rng.uniform(0.03, 0.40)) if rng.random() < p_ev else 0.0; rej = round(q_ * dr, 3) if LOT.get(r.item_id, 1) < 5 and r.item_id not in ("M10", "M15", "M16", "M17") else float(round(q_ * dr)); rej = min(rej, q_)
                if r.item_id in ("M10", "M16", "M17", "M15") and rej < 1: rej = 0.0
                dr = rej / q_ if q_ else 0.0; acc = q_ - rej; res = "fail" if dr >= 0.10 else ("conditional" if dr >= 0.02 else "pass")
        qlot = INSPECT[r.item_id] if r.item_type == "material" else 0
        grn_l_r.append(dict(grn_line_id=gl, grn_id=gid[key], po_line_id=r.po_line_id, receipt_seq=seq, received_qty=q_, accepted_qty=acc, rejected_qty=rej, pending_qty=pend, uom=(mm.loc[r.item_id, "stock_uom"] if r.item_id in mm.index else next(s_[3] for s_ in SERV if s_[0] == r.item_id)), storage_location=f"{r.ship_to_site}-BIN", batch_no=f"B{int(rng.integers(10000, 99999))}", inspection_required=int(ins), grn_date=D(d_),
                            days_late_vs_promised=int((d_ - r.promised).days), days_late_vs_required=int((d_ - r.required_by).days), partial_receipt_flag=int(len(parts) > 1)))
        if ins and insp_date <= T1:
            qi += 1; qi_r.append(dict(inspection_id=f"QI-{qi:06d}", grn_line_id=gl, inspector_id=str(rng.choice(NAMES_USERS)), inspection_date=D(insp_date), sample_size=int(max(1, min(q_, 8 if q_ < 100 else 20))), defects_found=int(round(dr * max(1, min(q_, 8 if q_ < 100 else 20)))), defect_rate=round(dr, 4), result=res, accepted_qty=acc, rejected_qty=rej, pending_qty=0.0,
                                      defect_category=("" if res == "pass" else "dimensional/specification" if r.item_id in ("M07", "M08", "M09", "M11", "M12", "M15") else "documentation" if r.item_id in ("M16", "M17") else "composition/contamination")))
            if res == "fail" or (res == "conditional" and rng.random() < 0.55):
                nc += 1; n_ = max(1, int(round(rej))); b_ = f"B{int(rng.integers(10000, 99999))}"; narr = str(rng.choice(NARR.get(r.item_id, ["Quality deviation found on receipt"]))).format(n=n_, b=b_); ncr_d = insp_date; inf = ncr_d + pd.Timedelta(days=int(rng.integers(0, 4))); ack = inf + pd.Timedelta(days=int(rng.integers(0, 5))); resp = ack + pd.Timedelta(days=int(rng.integers(1, 16))); res_d = resp + pd.Timedelta(days=int(rng.integers(3, 31)))
                disp = str(rng.choice(DISP, p=DISPP)); ncr_r.append(dict(ncr_id=f"NCR-{nc:05d}", inspection_id=f"QI-{qi:06d}", grn_line_id=gl, po_line_id=r.po_line_id, supplier_id=r.supplier_id, item_id=r.item_id, ncr_date=D(ncr_d), defect_category=qi_r[-1]["defect_category"], defect_narrative=narr, severity=("critical" if dr >= 0.25 or r.item_id in ("M10", "M16") else "major" if dr >= 0.10 else "minor"), rejected_qty=rej,
                                                          rejected_value_PKR=round(rej * r.unit_price_PKR, 2), supplier_informed_date=D(inf), supplier_ack_date=(D(ack) if ack <= T1 else None), supplier_response_date=(D(resp) if resp <= T1 else None), response_narrative=(str(rng.choice(RESP)) if resp <= T1 else ""), corrective_action=(str(rng.choice(CORR)) if resp <= T1 else ""), disposition=disp, resolution_date=(D(res_d) if res_d <= T1 else None),
                                                          days_to_resolve=(int((res_d - ncr_d).days) if res_d <= T1 else None), status=("closed" if res_d <= T1 else "open")))
shipments_asn = pd.DataFrame(asn_r); grn_headers = pd.DataFrame(grn_h_r); grn_lines = pd.DataFrame(grn_l_r); quality_inspections = pd.DataFrame(qi_r); ncr_cases = pd.DataFrame(ncr_r)
print("ASN", len(shipments_asn), "GRN headers", len(grn_headers), "GRN lines", len(grn_lines), "inspections", len(quality_inspections), "NCR", len(ncr_cases), "lines with no receipt yet", int(LN.po_line_id.nunique() - grn_lines.po_line_id.nunique()))
print("avg delay vs promised (days)", round(grn_lines[grn_lines.receipt_seq == 1].days_late_vs_promised.mean(), 2), "on-time share", round((grn_lines[grn_lines.receipt_seq == 1].days_late_vs_promised <= 0).mean(), 3))
# ---------------------------------------------------------------- invoices, three-way match, credit/debit notes
LNI = LN.set_index("po_line_id"); GL = grn_lines.merge(grn_headers[["grn_id", "po_id", "grn_date"]].rename(columns={"grn_date": "grn_hdr_date"}), on="grn_id"); ASNL = shipments_asn.groupby("po_line_id").ship_date.min()
NCR_BY_GL = ncr_cases.set_index("grn_line_id")
inv_h, inv_l, exc_r, note_r, dup_r = [], [], [], [], []; ii = il = ex = cn = 0; inv_by_grn = {}
def tm(term): return {"NET30": 30, "NET45": 45, "NET60": 60, "LC_SIGHT": 0}[term]
for g_id, g in GL.groupby("grn_id"):
    f0 = LNI.loc[g.po_line_id.iloc[0]]; sid = f0.supplier_id; s = SUPD.loc[sid]; grn_d = pd.Timestamp(g.grn_date.iloc[0]); terms = f0.pay_terms
    if terms == "LC_SIGHT": ship_d = pd.Timestamp(min(ASNL[p] for p in g.po_line_id)); inv_d = ship_d + pd.Timedelta(days=int(rng.integers(0, 4))); due = ship_d + pd.Timedelta(days=7)
    else: inv_d = grn_d + pd.Timedelta(days=int(rng.integers(1, 21))); due = inv_d + pd.Timedelta(days=tm(terms))
    if inv_d > T1 + pd.Timedelta(days=20): continue
    rec_d = inv_d + pd.Timedelta(days=int(rng.integers(0, 4))); ii += 1; iid = f"INV-{ii:06d}"; fx_i = fx_at(inv_d); imp = s.currency == "USD"; inv_no = f"{sid[-3:]}-{int(rng.integers(100000, 999999))}"
    gross_t = disc_t = tax_t = 0.0; lines_here = []
    for l in g.itertuples():
        p = LNI.loc[l.po_line_id]; billed = l.received_qty; u = rng.random()
        if u < 0.02: billed = round(l.received_qty * float(rng.uniform(1.01, 1.10)), 3)
        elif u < 0.03: billed = round(l.received_qty * float(rng.uniform(0.90, 0.99)), 3)
        up = p.unit_price_ccy * (float(rng.uniform(1.01, 1.06)) if rng.random() < 0.025 else 1.0); gross = billed * up
        exp_pct = p.agreed_disc_pct if (p.agreed_disc_pct > 0) else 0.0; k = rng.random(); app_pct = exp_pct if k < 0.82 else (0.0 if k < 0.92 else exp_pct * 0.5)
        exp_d = billed * p.unit_price_ccy * exp_pct / 100; app_d = gross * app_pct / 100; tax = (gross - app_d) * (0.0 if imp else p.tax); il += 1
        lines_here.append(dict(invoice_line_id=f"INL-{il:06d}", invoice_id=iid, po_line_id=l.po_line_id, grn_line_id=l.grn_line_id, billed_qty=billed, po_unit_price_ccy=round(p.unit_price_ccy, 4), invoice_unit_price_ccy=round(up, 4), gross_amount_ccy=round(gross, 2), agreed_discount_pct=exp_pct, applied_discount_pct=round(app_pct, 3), expected_discount_ccy=round(exp_d, 2), applied_discount_ccy=round(app_d, 2),
                               discount_leakage_ccy=round(exp_d - app_d, 2), tax_rate=(0.0 if imp else p.tax), tax_amount_ccy=round(tax, 2), net_amount_ccy=round(gross - app_d + tax, 2), accepted_qty_at_match=l.accepted_qty if l.pending_qty == 0 else l.received_qty, po_price_PKR=p.unit_price_PKR))
        gross_t += gross; disc_t += app_d; tax_t += tax
    net = gross_t - disc_t + tax_t; cust = (0.05 * (gross_t - disc_t) * fx_i) + (0.18 * 1.05 * (gross_t - disc_t) * fx_i) if imp else 0.0
    inv_h.append(dict(invoice_id=iid, supplier_invoice_no=inv_no, supplier_id=sid, po_id=g.po_id.iloc[0], grn_id=g_id, invoice_date=D(inv_d), received_date=D(rec_d), due_date=D(due), payment_terms=terms, currency=s.currency, fx_rate_at_invoice=fx_i, gross_amount_ccy=round(gross_t, 2), discount_amount_ccy=round(disc_t, 2), tax_amount_ccy=round(tax_t, 2), net_payable_ccy=round(net, 2), net_payable_PKR=round(net * (fx_i if imp else 1), 2),
                      customs_duty_and_import_tax_PKR=round(cust, 2), line_count=len(lines_here), status="open", duplicate_flag=0))
    inv_l.extend(lines_here)
    if rng.random() < 0.006: dup_r.append(dict(iid=iid, inv_no=inv_no, sid=sid, po=g.po_id.iloc[0], grn=g_id, d=inv_d + pd.Timedelta(days=int(rng.integers(3, 15))), n=len(lines_here)))
invoice_headers = pd.DataFrame(inv_h); invoice_lines = pd.DataFrame(inv_l)
for d_ in dup_r:                                                    # duplicate invoices: caught at entry, excluded from spend
    h0 = invoice_headers[invoice_headers.invoice_id == d_["iid"]].iloc[0].to_dict(); ii += 1; h0.update(invoice_id=f"INV-{ii:06d}", invoice_date=D(d_["d"]), received_date=D(d_["d"]), status="duplicate - rejected", duplicate_flag=1); invoice_headers.loc[len(invoice_headers)] = h0
    ex += 1; exc_r.append(dict(exception_id=f"TWM-{ex:06d}", invoice_id=h0["invoice_id"], invoice_line_id="", po_line_id="", grn_line_id="", exception_type="DUPLICATE_INVOICE", expected_value_PKR=0.0, billed_value_PKR=h0["net_payable_PKR"], variance_PKR=h0["net_payable_PKR"], detected_date=D(d_["d"] + pd.Timedelta(days=1)), owner_role="Accounts payable", resolution="duplicate rejected, no payment", resolution_date=D(d_["d"] + pd.Timedelta(days=2)), status="closed", credit_note_id=""))
# match each valid invoice line to PO price, accepted quantity and agreed discount
IH = invoice_headers.set_index("invoice_id"); inv_credit = {}; note_for = {}
def new_note(kind, inv, sid, reason, ref, amt_ccy, d_, ccy, fx):
    global cn; cn += 1; nid = f"{'CN' if kind == 'credit' else 'DN'}-{cn:05d}"; note_r.append(dict(note_id=nid, note_type=kind, invoice_id=inv, supplier_id=sid, reason_code=reason, reference_id=ref, amount_ccy=round(amt_ccy, 2), currency=ccy, fx_rate=fx, amount_PKR=round(amt_ccy * (fx if ccy == "USD" else 1), 2), note_date=D(d_), status="issued")); return nid
for l in invoice_lines.itertuples():
    h = IH.loc[l.invoice_id]; imp = h.currency == "USD"; fx = h.fx_rate_at_invoice; rd_ = pd.Timestamp(h.received_date); sid = h.supplier_id; found = []
    over = l.billed_qty - l.accepted_qty_at_match
    if over > max(0.01 * l.accepted_qty_at_match, 1e-9): found.append(("QTY_MISMATCH", over * l.po_unit_price_ccy))
    if l.invoice_unit_price_ccy > l.po_unit_price_ccy * 1.01: found.append(("PRICE_MISMATCH", (l.invoice_unit_price_ccy - l.po_unit_price_ccy) * l.billed_qty))
    if l.expected_discount_ccy - l.applied_discount_ccy > 0.005 * max(1.0, l.expected_discount_ccy): found.append(("DISCOUNT_MISSING", l.expected_discount_ccy - l.applied_discount_ccy))
    for typ, amt in found:
        ex += 1; det = rd_ + pd.Timedelta(days=int(rng.integers(1, 8))); amt_pkr = amt * (fx if imp else 1); u = rng.random(); res_d = det + pd.Timedelta(days=int(rng.integers(5, 41))); nid = ""
        if typ == "QTY_MISMATCH" and l.grn_line_id in NCR_BY_GL.index: ncr = NCR_BY_GL.loc[l.grn_line_id]; res = f"credit via NCR {ncr.name if False else ''}"
        room = h.net_payable_ccy * 0.999 - sum(a_ for _, a_ in inv_credit.get(l.invoice_id, []))
        if u < 0.70 and res_d <= T1 and room > 0: amt_c = min(amt, room); nid = new_note("credit", l.invoice_id, sid, typ, "", amt_c, res_d, h.currency, fx); inv_credit.setdefault(l.invoice_id, []).append((res_d, amt_c)); status, res, rdt = "closed", "credit note issued", D(res_d)
        elif u < 0.80 and res_d <= T1: status, res, rdt = "closed", "corrected invoice or short payment", D(res_d)
        elif u < 0.84: status, res, rdt = "closed", "accepted within tolerance", D(det + pd.Timedelta(days=3))
        else: status, res, rdt = "open", "under review with supplier", None
        exc_r.append(dict(exception_id=f"TWM-{ex:06d}", invoice_id=l.invoice_id, invoice_line_id=l.invoice_line_id, po_line_id=l.po_line_id, grn_line_id=l.grn_line_id, exception_type=typ, expected_value_PKR=round((l.accepted_qty_at_match * l.po_unit_price_ccy if typ == "QTY_MISMATCH" else l.po_unit_price_ccy * l.billed_qty if typ == "PRICE_MISMATCH" else l.expected_discount_ccy) * (fx if imp else 1), 2), billed_value_PKR=round(((l.billed_qty * l.po_unit_price_ccy if typ == "QTY_MISMATCH" else l.invoice_unit_price_ccy * l.billed_qty if typ == "PRICE_MISMATCH" else l.applied_discount_ccy)) * (fx if imp else 1), 2), variance_PKR=round(amt_pkr, 2),
                          detected_date=D(det), owner_role="Accounts payable", resolution=res, resolution_date=rdt, status=status, credit_note_id=nid))
credited_gl = {r_["grn_line_id"] for r_ in exc_r if r_["exception_type"] == "QTY_MISMATCH" and r_["credit_note_id"]}
for n_ in ncr_cases.itertuples():                                  # credits from NCR dispositions (return and replace, credit note and concessions); rework has none
    if n_.disposition in ("credit note", "return and replace", "use as is with concession") and n_.resolution_date is not None and pd.Timestamp(n_.resolution_date) <= T1:
        inv = invoice_lines[invoice_lines.grn_line_id == n_.grn_line_id]
        if len(inv) == 0: continue
        l = inv.iloc[0]; h = IH.loc[l.invoice_id]; fx = h.fx_rate_at_invoice; amt = (n_.rejected_qty if n_.disposition != "use as is with concession" else l.billed_qty * 0.10) * l.po_unit_price_ccy
        room = h.net_payable_ccy * 0.999 - sum(a_ for _, a_ in inv_credit.get(l.invoice_id, [])); amt = min(amt, room)
        if amt <= 0 or n_.grn_line_id in credited_gl: continue
        nid = new_note("credit", l.invoice_id, n_.supplier_id, "NCR_" + n_.disposition.upper().replace(" ", "_"), n_.ncr_id, amt, pd.Timestamp(n_.resolution_date), h.currency, fx); inv_credit.setdefault(l.invoice_id, []).append((pd.Timestamp(n_.resolution_date), amt))
for h in invoice_headers[invoice_headers.status == "open"].itertuples():            # debit notes: buyer-issued for returned goods or price corrections
    if rng.random() < 0.004:
        d_ = pd.Timestamp(h.received_date) + pd.Timedelta(days=int(rng.integers(5, 30)))
        if d_ <= T1: new_note("debit", h.invoice_id, h.supplier_id, "PRICE_CORRECTION", "", h.net_payable_ccy * float(rng.uniform(0.01, 0.04)), d_, h.currency, h.fx_rate_at_invoice)
three_way_match_exceptions = pd.DataFrame(exc_r); credit_debit_notes = pd.DataFrame(note_r)
print("invoices", len(invoice_headers), "inv lines", len(invoice_lines), "exceptions", len(three_way_match_exceptions), three_way_match_exceptions.exception_type.value_counts().to_dict(), "notes", len(credit_debit_notes))
# ---------------------------------------------------------------- payments (partial, late, held for disputes) and allocations
CR = credit_debit_notes[credit_debit_notes.note_type == "credit"].copy(); CR["note_date"] = pd.to_datetime(CR.note_date); DBN = credit_debit_notes[credit_debit_notes.note_type == "debit"].copy(); DBN["note_date"] = pd.to_datetime(DBN.note_date)
crd = {k: list(zip(g.note_date, g.amount_ccy)) for k, g in CR.groupby("invoice_id")}; dbd_ = {k: list(zip(g.note_date, g.amount_ccy)) for k, g in DBN.groupby("invoice_id")}
openx = three_way_match_exceptions[(three_way_match_exceptions.status == "open") & (three_way_match_exceptions.invoice_id != "") & (three_way_match_exceptions.exception_type != "DUPLICATE_INVOICE")].groupby("invoice_id").variance_PKR.sum().to_dict()
def next_run(d):
    for k in range(0, 40):
        c = d + pd.Timedelta(days=k)
        if c.day in (5, 15, 25): return c
    return d
pay_plan = []; inv_stat = {}
for h in invoice_headers[invoice_headers.status == "open"].itertuples():
    lc = h.payment_terms == "LC_SIGHT"; u = rng.random(); delay = int(rng.integers(0, 4)) if lc else (int(rng.integers(0, 6)) if u < 0.70 else int(rng.integers(6, 26)) if u < 0.92 else int(rng.integers(26, 71)))
    sched = pd.Timestamp(h.due_date) + pd.Timedelta(days=delay); pdate = sched if lc else next_run(sched); fx = h.fx_rate_at_invoice
    cred = sum(a for d_, a in crd.get(h.invoice_id, []) if d_ <= pdate); deb = sum(a for d_, a in dbd_.get(h.invoice_id, []) if d_ <= pdate); disp = openx.get(h.invoice_id, 0.0) / (fx if h.currency == "USD" else 1.0)
    due_now = max(0.0, h.net_payable_ccy - cred + deb - disp); inv_stat[h.invoice_id] = dict(disputed=disp, credits=sum(a for _, a in crd.get(h.invoice_id, [])), debits=sum(a for _, a in dbd_.get(h.invoice_id, [])))
    if due_now <= 0.01: continue
    split = [1.0] if not (due_now * (fx if h.currency == "USD" else 1) > 1e6 and rng.random() < 0.18) else [0.6, 0.4]
    for k, fr in enumerate(split, 1):
        d_ = pdate if k == 1 else next_run(pdate + pd.Timedelta(days=int(rng.integers(10, 36)))) if not lc else pdate + pd.Timedelta(days=int(rng.integers(10, 36)))
        if d_ <= T1: pay_plan.append(dict(invoice_id=h.invoice_id, supplier_id=h.supplier_id, currency=h.currency, pay_date=d_, amount=round(due_now * fr, 2), inst=k, n_inst=len(split), lc=lc, fx_inv=fx))
PP = pd.DataFrame(pay_plan); pay_h, alloc = [], []; pidm = {}
for (sid, ccy, d_, lc), g in PP.groupby(["supplier_id", "currency", "pay_date", "lc"]):
    pidm[(sid, ccy, d_, lc)] = f"PAY-{len(pidm)+1:06d}"
for (sid, ccy, d_, lc), g in PP.groupby(["supplier_id", "currency", "pay_date", "lc"]):
    pid_ = pidm[(sid, ccy, d_, lc)]; fx = fx_at(d_); tot = float(g.amount.sum()); pkr = tot * (fx if ccy == "USD" else 1)
    pay_h.append(dict(payment_id=pid_, supplier_id=sid, payment_date=D(d_), payment_method=("letter of credit" if lc else "bank transfer"), currency=ccy, amount_ccy=round(tot, 2), fx_rate_at_payment=fx, amount_PKR=round(pkr, 2), bank_charges_PKR=round(pkr * 0.006 if lc else 750.0, 2), invoices_paid=len(g), status="released", bank_account_ref=f"BNK-{int(rng.integers(1000, 9999))}"))
    for r in g.itertuples():
        alloc.append(dict(allocation_id=f"ALC-{len(alloc)+1:06d}", payment_id=pid_, invoice_id=r.invoice_id, allocated_amount_ccy=r.amount, allocated_amount_PKR=round(r.amount * (fx if ccy == "USD" else 1), 2), invoice_fx_rate=r.fx_inv, fx_variance_PKR=round(r.amount * ((fx - r.fx_inv) if ccy == "USD" else 0.0), 2), installment_no=r.inst, installments_planned=r.n_inst, allocation_type=("full" if r.n_inst == 1 else "partial")))
payment_headers = pd.DataFrame(pay_h); payment_allocations = pd.DataFrame(alloc)
paid_ccy = payment_allocations.groupby("invoice_id").allocated_amount_ccy.sum() if len(payment_allocations) else pd.Series(dtype=float)
for i_, h in IH.iterrows():
    if h.status != "open": continue
    st_ = inv_stat.get(i_, dict(disputed=0, credits=0, debits=0)); paid = float(paid_ccy.get(i_, 0.0)); outst = max(0.0, h.net_payable_ccy - st_["credits"] + st_["debits"] - paid)
    inv_stat[i_].update(paid=paid, outstanding=outst)
def inv_status(r):
    if r.status != "open": return r.status
    s_ = inv_stat[r.invoice_id]; out = s_["outstanding"]; due = pd.Timestamp(r.due_date)
    if out <= 0.01 * max(1.0, r.net_payable_ccy): return "paid"
    if s_["disputed"] > 0.01 * max(1.0, r.net_payable_ccy): return "disputed - part paid" if s_["paid"] > 0 else "disputed"
    return ("overdue" if due < T1 else "not yet due") if s_["paid"] <= 0 else ("part paid - overdue" if due < T1 else "part paid")
invoice_headers["status"] = invoice_headers.apply(inv_status, axis=1)
print("payments", len(payment_headers), "allocations", len(payment_allocations), invoice_headers.status.value_counts().to_dict())
# ---------------------------------------------------------------- supplier communications
comm = []; ci_ = 0
def addc(sid, rtype, rid, d, chan, direction, subj, summ, resp=None):
    global ci_; ci_ += 1; comm.append(dict(comm_id=f"COM-{ci_:06d}", supplier_id=sid, related_type=rtype, related_id=rid, comm_date=D(d), channel=chan, direction=direction, subject=subj, summary=summ, responded_date=(D(resp) if resp is not None else None), response_days=(int((resp - d).days) if resp is not None else None)))
for n_ in ncr_cases.itertuples():
    d0 = pd.Timestamp(n_.supplier_informed_date); resp = pd.Timestamp(n_.supplier_response_date) if n_.supplier_response_date else None
    addc(n_.supplier_id, "NCR", n_.ncr_id, d0, "email", "outbound", f"Non-conformance {n_.ncr_id}", n_.defect_narrative, resp)
    if resp is not None: addc(n_.supplier_id, "NCR", n_.ncr_id, resp, "email", "inbound", f"Re: Non-conformance {n_.ncr_id}", n_.response_narrative)
    if n_.resolution_date: addc(n_.supplier_id, "NCR", n_.ncr_id, pd.Timestamp(n_.resolution_date), "email", "outbound", f"Closure of {n_.ncr_id}", f"Resolution: {n_.disposition}. {n_.corrective_action}")
late = grn_lines[(grn_lines.receipt_seq == 1) & (grn_lines.days_late_vs_required >= 5)]
for r in late.itertuples():
    p = LNI.loc[r.po_line_id]
    for k in range(int(rng.integers(1, 3))): addc(p.supplier_id, "PO_LINE", r.po_line_id, p.required_by + pd.Timedelta(days=int(rng.integers(0, max(1, min(r.days_late_vs_required, 30))))), str(rng.choice(["email", "phone"])), "outbound", f"Delivery chaser for {r.po_line_id}", f"PO line is {r.days_late_vs_required} days beyond the required date; supplier asked to confirm a revised delivery date.")
for r in three_way_match_exceptions[three_way_match_exceptions.exception_type.isin(["PRICE_MISMATCH", "QTY_MISMATCH", "DISCOUNT_MISSING"])].itertuples():
    ih = IH.loc[r.invoice_id]; d0 = pd.Timestamp(r.detected_date); rs = pd.Timestamp(r.resolution_date) if r.resolution_date else None
    addc(ih.supplier_id, "INVOICE", r.invoice_id, d0, "email", "outbound", f"Invoice query {r.exception_type}", f"Variance of PKR {r.variance_PKR:,.0f} on {r.invoice_id} ({r.exception_type.replace('_', ' ').lower()}); supplier asked for correction or credit note.", rs)
for r in rfq_events.itertuples(): 
    if rng.random() < 0.8: addc(r.awarded_supplier_id, "RFQ", r.rfq_id, pd.Timestamp(r.award_date), "portal", "outbound", f"Award notification {r.rfq_id}", "Award notified; purchase orders to follow against the awarded rate.")
supplier_communications = pd.DataFrame(comm)
print("communications", len(supplier_communications))
# ---------------------------------------------------------------- PO lines table and the PO-line fact (children aggregated first, so spend is never duplicated)
po_lines = pd.DataFrame(dict(po_line_id=LN.po_line_id, po_id=LN.po_id, pr_line_id=LN.pr_line_id, line_no=LN.groupby("po_id").cumcount() + 1, item_id=LN.item_id, item_type=LN.item_type, description=[(mm.loc[i, "material_name"] if i in mm.index else next(s[1] for s in SERV if s[0] == i)) for i in LN.item_id], ordered_qty=LN.qty,
    uom=[(mm.loc[i, "stock_uom"] if i in mm.index else next(s[3] for s in SERV if s[0] == i)) for i in LN.item_id], unit_price_ccy=LN.unit_price_ccy, currency=LN.currency, fx_rate_po=LN.fx_po, unit_price_PKR=LN.unit_price_PKR, line_value_PKR=LN.line_value_PKR, tax_rate=LN.tax, tax_amount_PKR=(LN.line_value_PKR * LN.tax).round(2),
    agreed_qty_discount_pct=LN.agreed_disc_pct, contract_id=LN.contract_id, sourcing_method=LN.method, rfq_id=LN.rfq_id, award_id=LN.award_id, required_by_date=LN.required_by.dt.date, promised_date=LN.promised.dt.date, promised_lead_time_days=LN.lead, incoterm=LN.incoterm, ship_to_site=LN.ship_to_site, equipment_id=LN.equipment_id, well_id=LN.well_id,
    standard_price_PKR=LN.std_price, reference_price_PKR=LN.reference_price, priority=LN.priority, criticality=[(mm.loc[i, "criticality"] if i in mm.index else "Medium") for i in LN.item_id], bom_id=[("BOM-WELL" if (i in ("M11", "M12", "M13", "M14", "M15", "M16", "M17") or (s == "LOC-DB" and i == "M04")) else "BOM-OP" if i in mm.index else "") for i, s in zip(LN.item_id, LN.ship_to_site)], bom_version=BOM_VER))
G = grn_lines.groupby("po_line_id").agg(received=("received_qty", "sum"), accepted=("accepted_qty", "sum"), rejected=("rejected_qty", "sum"), pending=("pending_qty", "sum"), n_grn=("grn_line_id", "count"), first_grn=("grn_date", "min"), last_grn=("grn_date", "max"))
IV = invoice_lines.merge(invoice_headers[["invoice_id", "fx_rate_at_invoice", "currency", "status", "due_date", "invoice_date", "net_payable_ccy", "net_payable_PKR"]], on="invoice_id"); IV = IV[IV.status != "duplicate - rejected"].copy(); IV["fx"] = np.where(IV.currency == "USD", IV.fx_rate_at_invoice, 1.0)
IV["gross_PKR"] = IV.gross_amount_ccy * IV.fx; IV["disc_PKR"] = IV.applied_discount_ccy * IV.fx; IV["exp_disc_PKR"] = IV.expected_discount_ccy * IV.fx; IV["leak_PKR"] = IV.discount_leakage_ccy * IV.fx; IV["net_PKR"] = IV.net_amount_ccy * IV.fx; IV["over_PKR"] = ((IV.invoice_unit_price_ccy - IV.po_unit_price_ccy) * IV.billed_qty * IV.fx).clip(lower=0)
IV["share"] = IV.net_amount_ccy / IV.net_payable_ccy
st_df = pd.DataFrame(inv_stat).T; st_df.index.name = "invoice_id"; IV = IV.merge(st_df[["paid", "outstanding", "credits", "debits", "disputed"]], left_on="invoice_id", right_index=True, how="left")
paid_pkr = payment_allocations.groupby("invoice_id").allocated_amount_PKR.sum() if len(payment_allocations) else pd.Series(dtype=float); fxv = payment_allocations.groupby("invoice_id").fx_variance_PKR.sum() if len(payment_allocations) else pd.Series(dtype=float); last_pay = payment_allocations.merge(payment_headers[["payment_id", "payment_date"]], on="payment_id").groupby("invoice_id").payment_date.max()
IV["paid_PKR"] = IV.share * IV.invoice_id.map(paid_pkr).fillna(0.0); IV["fxv_PKR"] = IV.share * IV.invoice_id.map(fxv).fillna(0.0); IV["outst_PKR"] = IV.share * IV.outstanding.fillna(0.0) * IV.fx; IV["overdue_PKR"] = np.where(pd.to_datetime(IV.due_date) < T1, IV.outst_PKR, 0.0); IV["disp_PKR"] = IV.share * IV.disputed.fillna(0.0) * IV.fx
IVg = IV.groupby("po_line_id").agg(n_invoices=("invoice_id", "nunique"), billed_qty=("billed_qty", "sum"), invoiced_gross_PKR=("gross_PKR", "sum"), discount_applied_PKR=("disc_PKR", "sum"), discount_expected_PKR=("exp_disc_PKR", "sum"), discount_leakage_PKR=("leak_PKR", "sum"), price_overbilling_PKR=("over_PKR", "sum"), invoiced_payable_PKR=("net_PKR", "sum"), paid_PKR=("paid_PKR", "sum"), fx_variance_PKR=("fxv_PKR", "sum"), outstanding_PKR=("outst_PKR", "sum"), overdue_PKR=("overdue_PKR", "sum"), disputed_PKR=("disp_PKR", "sum"), first_invoice=("invoice_date", "min"), last_invoice=("invoice_date", "max"), max_due=("due_date", "max"))
line_of_note = {}
for r in three_way_match_exceptions[three_way_match_exceptions.credit_note_id != ""].itertuples(): line_of_note[r.credit_note_id] = r.po_line_id
for r in ncr_cases.itertuples(): pass
nrc = ncr_cases.set_index("ncr_id").po_line_id.to_dict(); cn_df = credit_debit_notes.copy(); cn_df["po_line_id"] = [line_of_note.get(n, nrc.get(ref, "")) for n, ref in zip(cn_df.note_id, cn_df.reference_id)]
cr_line = cn_df[(cn_df.note_type == "credit") & (cn_df.po_line_id != "")].groupby("po_line_id").amount_PKR.sum(); db_line = cn_df[(cn_df.note_type == "debit")].copy()
inv_lines_by = invoice_lines.groupby("invoice_id").po_line_id.apply(list).to_dict(); dbl = {}
for r in db_line.itertuples():
    ls = inv_lines_by.get(r.invoice_id, [])
    for p_ in ls: dbl[p_] = dbl.get(p_, 0.0) + r.amount_PKR / len(ls)
cr_unmapped = cn_df[(cn_df.note_type == "credit") & (cn_df.po_line_id == "")]
crl = cr_line.to_dict()
for r in cr_unmapped.itertuples():
    ls = inv_lines_by.get(r.invoice_id, [])
    for p_ in ls: crl[p_] = crl.get(p_, 0.0) + r.amount_PKR / len(ls)
nexc = three_way_match_exceptions[three_way_match_exceptions.po_line_id != ""].groupby("po_line_id").size(); nncr = ncr_cases.groupby("po_line_id").size()
CTRP = contracts.set_index("contract_id"); pr_d = pr_headers.set_index("pr_id"); rfq_d = rfq_events.set_index("rfq_id"); po_d = po_headers.set_index("po_id")
F = po_lines.merge(LN[["po_line_id", "pr_id", "pr_date", "pr_approved", "po_issue", "promised", "required_by", "method", "contract_active", "supplier_id", "cat", "d_pr", "kind"]], on="po_line_id").merge(G, left_on="po_line_id", right_index=True, how="left").merge(IVg, left_on="po_line_id", right_index=True, how="left")
for c in ("received", "accepted", "rejected", "pending", "n_grn", "n_invoices", "billed_qty", "invoiced_gross_PKR", "discount_applied_PKR", "discount_expected_PKR", "discount_leakage_PKR", "price_overbilling_PKR", "invoiced_payable_PKR", "paid_PKR", "fx_variance_PKR", "outstanding_PKR", "overdue_PKR", "disputed_PKR"): F[c] = F[c].fillna(0.0)
F["credits_PKR"] = F.po_line_id.map(crl).fillna(0.0); F["debits_PKR"] = F.po_line_id.map(dbl).fillna(0.0); F["exception_count"] = F.po_line_id.map(nexc).fillna(0).astype(int); F["ncr_count"] = F.po_line_id.map(nncr).fillna(0).astype(int)
F["rfq_date"] = [(rfq_d.loc[r, "rfq_date"] if r else None) for r in F.rfq_id]; F["award_date"] = [(pd.Timestamp(sourcing_awards.set_index("award_id").loc[a, "award_date"]).date() if a else None) for a in F.award_id]; F["po_approved_date"] = F.po_id.map(po_d.approval_complete_date)
F["off_contract_flag"] = ((F.contract_active == 1) & (F.method != "CONTRACT_CALLOFF") & (F.method != "SINGLE_SOURCE")).astype(int)
def ctr_price(r):
    if r.off_contract_flag != 1: return np.nan
    c = active_contracts(r.item_id, pd.Timestamp(r.po_issue)); return float(c.agreed_unit_price_PKR_equiv.min()) if len(c) else np.nan
F["contract_price_PKR"] = F.apply(ctr_price, axis=1); F["off_contract_premium_PKR"] = ((F.unit_price_PKR - F.contract_price_PKR) * F.ordered_qty).clip(lower=0).fillna(0.0)
F["committed_PKR"] = F.line_value_PKR; F["ppv_PKR"] = ((F.unit_price_PKR - F.standard_price_PKR) * F.ordered_qty).round(2); F["negotiated_saving_PKR"] = ((F.reference_price_PKR - F.unit_price_PKR) * F.ordered_qty).round(2)
F["leakage_PKR"] = F.discount_leakage_PKR + F.price_overbilling_PKR + F.off_contract_premium_PKR; F["realised_saving_PKR"] = F.negotiated_saving_PKR - F.leakage_PKR
F["first_grn"] = pd.to_datetime(F.first_grn); F["last_grn"] = pd.to_datetime(F.last_grn)
F["actual_lead_time_days"] = (F.first_grn - pd.to_datetime(F.po_issue)).dt.days; F["lead_time_variance_days"] = F.actual_lead_time_days - F.promised_lead_time_days
F["on_time_flag"] = np.where(F.first_grn.notna(), (F.first_grn <= pd.to_datetime(F.promised)).astype(int), np.nan); F["in_full_flag"] = np.where(F.first_grn.notna(), (F.received >= F.ordered_qty - 1e-6).astype(int), np.nan)
F["otif_flag"] = np.where(F.first_grn.notna(), (F.on_time_flag * F.in_full_flag), np.nan); F["days_late_vs_required"] = (F.first_grn - pd.to_datetime(F.required_by)).dt.days
F["pr_approval_days"] = F.d_pr; F["pr_to_po_days"] = (pd.to_datetime(F.po_issue) - pd.to_datetime(F.pr_date)).dt.days; F["rfq_cycle_days"] = [((pd.Timestamp(a) - pd.Timestamp(r)).days if a is not None and r is not None else np.nan) for a, r in zip(F.award_date, F.rfq_date)]
F["grn_to_invoice_days"] = (pd.to_datetime(F.first_invoice) - F.first_grn).dt.days; F["last_payment_date"] = F.po_line_id.map(IV.merge(last_pay.rename("lp"), left_on="invoice_id", right_index=True).groupby("po_line_id").lp.max())
F["invoice_to_payment_days"] = (pd.to_datetime(F.last_payment_date) - pd.to_datetime(F.first_invoice)).dt.days
F["open_qty"] = (F.ordered_qty - F.received).clip(lower=0).round(3); F["retroactive_po_flag"] = F.po_id.map(1 - po_d.approved_before_issue_flag); F["outside_authority_flag"] = F.po_id.map(1 - po_d.within_authority_flag)
F["net_invoiced_PKR"] = F.invoiced_payable_PKR - F.credits_PKR + F.debits_PKR
F["invoiced_exTax_PKR"] = F.invoiced_gross_PKR - F.discount_applied_PKR; F["net_invoiced_exTax_PKR"] = F.invoiced_exTax_PKR - F.credits_PKR + F.debits_PKR; F["paid_exTax_PKR"] = np.where(F.invoiced_payable_PKR > 0, F.paid_PKR * F.invoiced_exTax_PKR / F.invoiced_payable_PKR.replace(0, np.nan), 0.0)
F["status"] = np.where(F.n_grn == 0, "open - not received", np.where((F.open_qty > 1e-6) & (F.last_grn <= T1), "partially received", np.where(F.outstanding_PKR > 1.0, "received - payable open", "closed")))
fact_cols = ["po_line_id", "po_id", "pr_line_id", "pr_id", "rfq_id", "award_id", "contract_id", "supplier_id", "item_id", "item_type", "cat", "ship_to_site", "equipment_id", "well_id", "sourcing_method", "priority", "criticality", "currency", "bom_id", "bom_version", "pr_date", "pr_approved", "rfq_date", "award_date", "po_issue", "po_approved_date", "promised_date", "required_by_date", "first_grn", "last_grn", "first_invoice", "last_invoice", "last_payment_date", "max_due",
             "pr_approval_days", "pr_to_po_days", "rfq_cycle_days", "promised_lead_time_days", "actual_lead_time_days", "lead_time_variance_days", "grn_to_invoice_days", "invoice_to_payment_days", "ordered_qty", "received", "accepted", "rejected", "pending", "open_qty", "billed_qty", "n_grn", "n_invoices", "unit_price_PKR", "standard_price_PKR", "reference_price_PKR", "committed_PKR", "tax_amount_PKR", "invoiced_gross_PKR", "discount_expected_PKR", "discount_applied_PKR", "discount_leakage_PKR", "price_overbilling_PKR", "off_contract_premium_PKR", "off_contract_flag", "leakage_PKR",
             "ppv_PKR", "negotiated_saving_PKR", "realised_saving_PKR", "credits_PKR", "debits_PKR", "invoiced_exTax_PKR", "net_invoiced_exTax_PKR", "invoiced_payable_PKR", "net_invoiced_PKR", "paid_exTax_PKR", "paid_PKR", "outstanding_PKR", "overdue_PKR", "disputed_PKR", "fx_variance_PKR", "on_time_flag", "in_full_flag", "otif_flag", "days_late_vs_required", "ncr_count", "exception_count", "retroactive_po_flag", "outside_authority_flag", "status"]
p2p_po_line_fact = F[fact_cols].rename(columns={"cat": "category_id", "received": "received_qty", "accepted": "accepted_qty", "rejected": "rejected_qty", "pending": "pending_qty", "po_issue": "po_issue_date", "pr_approved": "pr_approved_date", "first_grn": "first_grn_date", "last_grn": "last_grn_date", "first_invoice": "first_invoice_date", "last_invoice": "last_invoice_date", "max_due": "last_due_date", "n_grn": "grn_count", "n_invoices": "invoice_count"})
for c in ("pr_date", "pr_approved_date", "po_issue_date", "first_grn_date", "last_grn_date"): p2p_po_line_fact[c] = pd.to_datetime(p2p_po_line_fact[c]).dt.date
# ---------------------------------------------------------------- export
fxdf = pd.DataFrame({"month": list(FX.keys()), "usd_pkr": list(FX.values()), "provenance_tag": "SYNTHETIC (annual averages anchored to the report: FY25 279.70, FY26 280.77)"})
consts = pd.Series(dict(tax_local=0.18, tax_service=0.16, customs_duty=0.05, import_sales_tax=0.18, reference_markup=0.03, infl_pkr=INFL_PKR, infl_usd=INFL_USD, horizon_end="2026-06-30")); consts.to_csv(OUT + "model_constants.csv", header=["value"], index_label="constant")
po_approval_history_out = po_approval_history
TABLES = {"company_sites_departments": cs, "product_bom": bom_flat, "materials_machines": materials_machines, "supplier_master": supplier_master.drop(columns=[]), "contracts_price_agreements": contracts, "pr_headers": pr_headers, "pr_lines": pr_lines, "pr_approvals": pr_approvals, "rfq_events": rfq_events, "supplier_bids": supplier_bids, "bid_evaluations": bid_evaluations, "sourcing_awards": sourcing_awards,
          "po_headers": po_headers, "po_lines": po_lines, "po_approval_history": po_approval_history, "shipments_asn": shipments_asn, "grn_headers": grn_headers, "grn_lines": grn_lines, "quality_inspections": quality_inspections, "ncr_cases": ncr_cases, "supplier_communications": supplier_communications, "invoice_headers": invoice_headers, "invoice_lines": invoice_lines.drop(columns=["accepted_qty_at_match", "po_price_PKR"]),
          "three_way_match_exceptions": three_way_match_exceptions, "credit_debit_notes": credit_debit_notes, "payment_headers": payment_headers, "payment_allocations": payment_allocations, "p2p_po_line_fact": p2p_po_line_fact, "fx_rates_monthly": fxdf}
for k, v in TABLES.items(): v.to_csv(OUT + k + ".csv", index=False, encoding="utf-8-sig")
nfields = sum(len(v.columns) for k, v in TABLES.items() if k != "fx_rates_monthly")
print({k: len(v) for k, v in TABLES.items()}); print("total fields", nfields, "| PO lines", len(po_lines))
print("committed PKR bn", round(p2p_po_line_fact.committed_PKR.sum() / 1e9, 2), "net invoiced", round(p2p_po_line_fact.net_invoiced_PKR.sum() / 1e9, 2), "paid", round(p2p_po_line_fact.paid_PKR.sum() / 1e9, 2), "outstanding", round(p2p_po_line_fact.outstanding_PKR.sum() / 1e9, 2), "overdue", round(p2p_po_line_fact.overdue_PKR.sum() / 1e9, 3))
print("negotiated saving PKR m", round(p2p_po_line_fact.negotiated_saving_PKR.sum() / 1e6, 1), "leakage", round(p2p_po_line_fact.leakage_PKR.sum() / 1e6, 1), "PPV", round(p2p_po_line_fact.ppv_PKR.sum() / 1e6, 1), "OTIF", round(p2p_po_line_fact.otif_flag.mean(), 3), "status", p2p_po_line_fact.status.value_counts().to_dict())

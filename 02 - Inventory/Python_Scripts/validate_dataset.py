"""Validation of the OGDCL synthetic inventory dataset. Run after generate_dataset.py. Writes docs/validation_report.csv and docs/data_profile.csv."""
import os, hashlib, subprocess, sys, tempfile, shutil
import numpy as np, pandas as pd
BASE = os.path.dirname(os.path.abspath(__file__)); D = f"{BASE}/data/"; B = f"{BASE}/00_BOM/"; DOC = f"{BASE}/docs/"
os.makedirs(DOC, exist_ok=True)
rd = lambda n, **k: pd.read_csv(D + n + ".csv", **k)
dem, inv, po, rcp, pol, exc = rd("demand_daily"), rd("inventory_daily"), rd("replenishment_orders"), rd("receipts_log"), rd("costs_and_policy"), rd("exceptions")
sites, sup, suplt, fact, pv, wells = rd("sites_and_locations"), rd("suppliers"), rd("suppliers_and_lead_times"), rd("fact_sku_location_day"), rd("product_volume_daily"), rd("drilling_programme")
pb = rd("product_and_bom"); cal = rd("dim_calendar")
mm = pd.read_csv(B + "material_master.csv").set_index("material_id"); bl = pd.read_csv(B + "bom_lines.csv"); bh = pd.read_csv(B + "bom_header.csv")
wk = pd.read_csv(f"{BASE}/inputs/weekly_crude_volume_input.csv", parse_dates=["Week_Start_Date"])
res = []
def chk(name, ok, detail=""): res.append(dict(check=name, result="PASS" if bool(ok) else "FAIL", detail=str(detail)))
key = ["date", "sku_location_id"]
for t in (dem, inv, fact): t["date"] = pd.to_datetime(t["date"])
# 1 size and grain
chk("demand_daily has at least 15,000 rows", len(dem) >= 15000, f"{len(dem):,} rows")
chk("24 months of consecutive daily dates", dem.date.nunique() == 730 and dem.date.min() == pd.Timestamp("2024-07-01") and dem.date.max() == pd.Timestamp("2026-06-30"), f"{dem.date.min().date()} to {dem.date.max().date()}")
chk("Unique grain: date x sku_location (demand, inventory, fact)", not dem.duplicated(key).any() and not inv.duplicated(key).any() and not fact.duplicated(key).any(), "27 SKU-locations x 730 days")
chk("Same 27 SKU-locations in demand, inventory, policy", set(dem.sku_location_id) == set(inv.sku_location_id) == set(pol.sku_location_id) and len(pol) == 27, "")
# 2 foreign keys and BOM link
chk("material_id exists in approved BOM material master", set(dem.material_id) <= set(mm.index) and set(po.material_id) <= set(mm.index), "")
chk("Only stockable materials; no electricity (M05) or alternates in transactions", not ({"M05", "M02A", "M11A"} & set(dem.material_id)), "")
chk("Every BOM component except M05 has stock records", set(bl.component_id) - {"M05"} == set(dem.material_id), f"{dem.material_id.nunique()} materials")
chk("BOM version in all transaction tables equals approved version 1.0", all((t.bom_version.astype(str) == "1.0").all() for t in (dem, inv, po, pol, fact)), "")
chk("location_id exists in sites_and_locations", set(dem.location_id) <= set(sites.location_id), "")
chk("supplier_id in orders exists in suppliers", set(po.supplier_id) <= set(sup.supplier_id), "")
chk("receipts_log.po_id exists in replenishment_orders", set(rcp.po_id) <= set(po.po_id), "")
chk("emergency exceptions point to real POs", set(exc[exc.exception_type == "emergency_purchase"].related_po_id) <= set(po.po_id), "")
chk("Component usage in product_and_bom equals BOM lines", len(pb) == len(bl) and np.allclose(np.sort(pb.usage_rate_per_parent_in_stock_uom), np.sort(bl.net_requirement)), "19 lines")
# 3 dates
for c in ("order_date", "approval_date", "po_release_date", "expected_date", "first_receipt_date", "final_receipt_date"): po[c] = pd.to_datetime(po[c])
chk("Order <= approval <= release <= first receipt <= final receipt", ((po.order_date <= po.approval_date) & (po.approval_date <= po.po_release_date) & (po.po_release_date <= po.first_receipt_date.fillna(pd.Timestamp("2100-01-01")))).all() and (po.first_receipt_date.fillna(pd.Timestamp("1900-01-01")) <= po.final_receipt_date.fillna(pd.Timestamp("2100-01-01"))).all(), "")
chk("Expected date after PO release", (po.expected_date >= po.po_release_date).all(), "")
chk("All logged receipts fall inside the horizon", pd.to_datetime(rcp.receipt_date).between("2024-07-01", "2026-06-30").all(), "")
# 4 quantities and costs
nn = ["gross_demand", "fulfilled_demand", "backorder_cleared", "backorder_created", "lost_sales", "returns"]
chk("No negative demand quantities", (dem[nn] >= 0).all().all(), "")
chk("No negative stock, on-order, backorders or receipts", (inv[["opening_stock", "receipts", "issues", "closing_stock", "on_order", "backorders", "allocated_stock"]] >= -1e-9).all().all(), "")
chk("Order quantities and prices positive; MOQ respected", (po.ordered_qty > 0).all() and (po.unit_price_PKR > 0).all() and (po.ordered_qty >= po.material_id.map(mm.MOQ) - 1e-9).all(), "")
chk("Order quantities are multiples of the lot size", all(abs(q / l - round(q / l)) < 1e-6 for q, l in zip(po.ordered_qty, po.sku_location_id.map(pol.set_index("sku_location_id").lot_size))), "")
chk("PO price within 90% to 160% of master unit cost (drift and emergency premium)", ((po.unit_price_PKR / po.material_id.map(mm.unit_cost_PKR)).between(0.9, 1.6)).all(), "")
chk("Policy unit value equals material master", np.allclose(pol.unit_value_PKR, pol.material_id.map(mm.unit_cost_PKR)), "")
chk("Units in policy match BOM stock UoM", (pol.stock_uom == pol.material_id.map(mm.stock_uom)).all(), "")
# 5 stock flow
chk("Stock flow: closing = opening + receipts - issues + adjustments", np.allclose(inv.closing_stock, inv.opening_stock + inv.receipts - inv.issues + inv.adjustments, atol=0.02), "all 19,710 rows")
inv = inv.sort_values(["sku_location_id", "date"]); prev = inv.groupby("sku_location_id").closing_stock.shift(1)
chk("Opening stock equals previous day's closing", np.allclose(inv.opening_stock[prev.notna()], prev[prev.notna()], atol=0.02), "")
chk("Inventory position = closing + on order - backorders", np.allclose(inv.inventory_position, inv.closing_stock + inv.on_order - inv.backorders, atol=0.02), "")
m = dem.merge(inv[key + ["issues", "backorders"]], on=key)
chk("Gross demand = fulfilled + unmet (backorder created + lost)", np.allclose(m.gross_demand, m.fulfilled_demand + m.backorder_created + m.lost_sales, atol=0.02), "")
chk("Issues = fulfilled demand + backorders cleared", np.allclose(m.issues, m.fulfilled_demand + m.backorder_cleared, atol=0.02), "")
m = m.sort_values(["sku_location_id", "date"]); pb_ = m.groupby("sku_location_id").backorders.shift(1).fillna(0)
chk("Backorder roll-forward: today = yesterday + created - cleared", np.allclose(m.backorders, pb_ + m.backorder_created - m.backorder_cleared, atol=0.02), "")
chk("Stockout flag equals unmet demand > 0", ((m.gross_demand - m.fulfilled_demand > 1e-9).astype(int) == m.stockout_flag).all(), "")
# 6 reconciliations
r1 = inv.groupby("sku_location_id").receipts.sum(); r2 = rcp.assign(k=rcp.location_id + "|" + rcp.material_id).groupby("k").receipt_qty.sum().reindex(r1.index).fillna(0)
chk("Inventory receipts equal receipts_log by SKU-location", np.allclose(r1, r2, atol=0.05), f"total {r1.sum():,.0f}")
pr = rcp.groupby("po_id").receipt_qty.sum().reindex(po.po_id).fillna(0).values
chk("PO received_qty equals receipts_log by PO", np.allclose(po.received_qty, pr, atol=0.01), "")
opn = po.assign(open_q=po.ordered_qty - po.received_qty).groupby("sku_location_id").open_q.sum()
last = inv[inv.date == inv.date.max()].set_index("sku_location_id").on_order.reindex(opn.index)
chk("Final on-order equals unreceived quantity on open POs", np.allclose(last, opn, atol=0.05), f"{(po.status != 'RECEIVED').sum()} open or partial POs preserved")
sg = exc[exc.exception_type.isin(["cycle_count_variance", "damage", "expiry_write_off", "obsolescence_write_off"])].groupby("sku_location_id").quantity.sum()
adj = inv.groupby("sku_location_id").adjustments.sum(); ret = dem.groupby("sku_location_id").returns.sum()
chk("Adjustments = returns + signed exceptions (damage, expiry, obsolescence, cycle count)", np.allclose(adj, ret.add(sg, fill_value=0).reindex(adj.index), atol=0.05), "")
ep = exc[exc.exception_type == "stockout_episode"]; days = ep.related_po_id.str.extract(r"days=(\d+)")[0].astype(int).sum()
chk("Stockout episodes cover every stockout day exactly once", days == dem.stockout_flag.sum(), f"{len(ep)} episodes, {int(days)} days")
# BOM consumption reconciliation
pv["date"] = pd.to_datetime(pv["date"]); vol = pv.groupby("location_id").net_saleable_bbl.sum(); op = bl[bl.bom_id == "BOM-OP"].set_index("component_id").net_requirement
wl = bl[bl.bom_id == "BOM-WELL"].set_index("component_id").net_requirement; g = dem.groupby(["location_id", "material_id"]).gross_demand.sum()
bad = []
for (l, mt), q in g.items():
    if l == "LOC-DB": continue
    exp_ = op[mt] * vol[l] / 1000; tol = 0.20 if mt == "M10" else 0.10 if mm.loc[mt, "material_class"] == "Slow-moving spare" else 0.03
    if abs(q / exp_ - 1) > tol: bad.append((l, mt, round(q / exp_, 3)))
chk("Field consumption reconciles to BOM-OP x net crude volume (3% continuous, 10% lumpy spares, 20% ESP)", not bad, bad or "all 18 field SKU-locations within tolerance")
w = wells; df_ = w.depth_factor; exp_db = {"M11": (wl["M11"] * df_).sum(), "M12": (wl["M12"] * df_).sum(), "M13": (wl["M13"] * df_).sum(), "M14": (wl["M14"] * df_).sum(), "M04": (wl["M04"] * df_).sum(),
          "M16": len(w), "M17": len(w), "M10": w.esp_required.sum(), "M15": (6 * df_).sum()}
bad = [(mt, round(g[("LOC-DB", mt)] / e, 3)) for mt, e in exp_db.items() if abs(g[("LOC-DB", mt)] / e - 1) > (0.15 if mt in ("M15", "M14") else 0.03 if mt == "M04" else 1e-4)]
chk("Well materials reconcile to BOM-WELL x drilling programme (23 wells)", not bad, bad or "casing, tubing, cement, wellhead, completion, ESP exact; mud, diesel, bits within tolerance")
chk("Drilling programme: 12 wells FY25 (ASSUMED) and 11 wells FY26 (REAL, report p.40)", (w.fiscal_year == "FY25").sum() == 12 and (w.fiscal_year == "FY26").sum() == 11, "")
hdr = bh.set_index("bom_id").loc["BOM-OP"]
chk("Yield reconciliation: gross oil, fluid and water per net bbl match BOM header", np.allclose(pv.gross_oil_bbl / pv.net_saleable_bbl, hdr.gross_oil_per_basis_bbl / 1000, atol=2e-3) and np.allclose(pv.produced_water_bbl / pv.net_saleable_bbl, hdr.produced_water_bbl / 1000, atol=2e-3), f"gross oil {hdr.gross_oil_per_basis_bbl} bbl per 1,000 net")
wk2 = wk[(wk.Week_Start_Date >= "2024-07-01")]; wsum = wk2.Actual_Demand.sum() + wk2.Actual_Demand.iloc[-1] * 2 / 7
chk("Daily crude volume reconciles to the Milestone 1 weekly series (within 1%)", abs(vol.sum() / wsum - 1) < 0.01, f"{vol.sum():,.0f} vs {wsum:,.0f} bbl")
# 7 missingness, double counting, capacity
keys = ["date", "material_id", "location_id", "sku_location_id", "gross_demand", "fulfilled_demand", "closing_stock", "po_id"]
chk("No nulls in key fields", dem[keys[:6]].notna().all().all() and inv.closing_stock.notna().all() and po.po_id.notna().all(), "")
chk("Nulls only where POs are open or partial (receipt dates)", po[po.status == "RECEIVED"][["first_receipt_date", "final_receipt_date", "actual_lead_time_days"]].notna().all().all(), "preserved deliberately")
chk("fact table is 1:1 with demand and inventory (no join duplication)", len(fact) == len(dem) == len(inv), f"{len(fact):,}")
chk("fact totals equal base-table totals", np.isclose(fact.gross_demand.sum(), dem.gross_demand.sum()) and np.isclose(fact.receipts.sum(), inv.receipts.sum()) and np.isclose(fact.issues.sum(), inv.issues.sum()), "")
cap = pol.set_index("sku_location_id").max_stock_capacity; br = (inv.closing_stock > inv.sku_location_id.map(cap)).sum()
chk("Storage capacity respected (breaches would be logged as open cases)", br == 0, f"{br} breaches")
# 8 dictionary coverage
dd = pd.read_csv(f"{DOC}data_dictionary.csv"); miss = []
for f in sorted(os.listdir(D)):
    t = f[:-4]
    for c in pd.read_csv(D + f, nrows=1).columns:
        if not ((dd.table == t) & (dd.column == c)).any(): miss.append(f"{t}.{c}")
chk("Data dictionary documents every column of every table", not miss, miss[:5] or f"{len(dd)} entries")
chk("README carries the mandatory label", "Illustrative model built from public information and synthetic data. Not company internal data." in open(f"{BASE}/README.md", encoding="utf-8").read(), "")
# 9 reproducibility (same seed, regenerate into a temp folder, compare hashes)
tmp = tempfile.mkdtemp(); env = dict(os.environ, OUT_DIR=tmp); subprocess.run([sys.executable, f"{BASE}/generate_dataset.py"], env=env, check=True, capture_output=True)
h = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
diff = [f for f in os.listdir(D) if h(D + f) != h(f"{tmp}/{f}")]
chk("Reproducible: regenerating with seed 42 gives byte-identical CSVs", not diff, diff or f"{len(os.listdir(D))} files identical"); shutil.rmtree(tmp)
val = pd.DataFrame(res); val.to_csv(f"{DOC}validation_report.csv", index=False, encoding="utf-8-sig")
# ---- data profile (informational, baseline behaviour of the generated system)
f2 = fact.copy(); prof = []
tot_iss = f2.issue_value_PKR.sum() / 2; avg_inv = f2.groupby("date").closing_value_PKR.sum().mean()
prof += [("Annual issue value, PKR bn", round(tot_iss / 1e9, 2)), ("Average inventory value, PKR bn", round(avg_inv / 1e9, 2)), ("Inventory turns (annual issues / average inventory)", round(tot_iss / avg_inv, 1)),
         ("Stockout episodes", len(ep)), ("Emergency purchase orders", int((po.po_type == "EMERGENCY").sum())), ("Standard purchase orders", int((po.po_type == "STANDARD").sum())),
         ("Purchase orders open or partial at 30 Jun 2026", int((po.status != "RECEIVED").sum())), ("Mean actual lead time, standard orders (days)", round(po[po.po_type == "STANDARD"].actual_lead_time_days.mean(), 1))]
for cls, gdf in f2.groupby("material_class"):
    prof += [(f"Unit-weighted same-day fill rate, {cls}", round(gdf.fulfilled_demand.sum() / gdf.gross_demand.sum(), 3)), (f"Share of days with a stockout, {cls}", round(gdf.stockout_flag.mean(), 3))]
pd.DataFrame(prof, columns=["metric", "value"]).to_csv(f"{DOC}data_profile.csv", index=False)
print(val.to_string(index=False)); print("\n", pd.DataFrame(prof).to_string(index=False, header=False))
if (val.result == "FAIL").any(): sys.exit("VALIDATION FAILED")

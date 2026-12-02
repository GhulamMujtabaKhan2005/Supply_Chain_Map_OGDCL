"""Collects everything the dashboards need into dashboard_data.json (reads the recalculated analysis workbook, data/ and backtest results)."""
import os, json, numpy as np, pandas as pd, openpyxl
BASE = os.path.dirname(os.path.abspath(__file__)); D = f"{BASE}/data/"; DOC = f"{BASE}/docs/"
wb = openpyxl.load_workbook(f"{BASE}/OGDCL_M2_Inventory_Analysis.xlsx", data_only=True); calc, dg = wb["Calc_ROP_EOQ"], wb["Diagnosis"]
fact = pd.read_csv(D + "fact_sku_location_day.csv", parse_dates=["date"]).sort_values(["sku_location_id", "date"])
pol = pd.read_csv(D + "costs_and_policy.csv").set_index("sku_location_id"); orders = pd.read_csv(D + "replenishment_orders.csv"); exc = pd.read_csv(D + "exceptions.csv")
sup = pd.read_csv(D + "suppliers.csv").set_index("supplier_id"); cat = pd.read_csv(f"{BASE}/00_BOM/supplier_category_map.csv").set_index("category_id")
bt = pd.read_csv(DOC + "backtest_results.csv")
LOCN = {"LOC-F1": "Field Store A", "LOC-F2": "Field Store B", "LOC-DB": "Drilling Base"}
r = lambda v, k=2: None if v is None or (isinstance(v, float) and np.isnan(v)) else round(float(v), k)
skus = []
for i in range(2, 29):
    c = lambda col: calc[f"{col}{i}"].value; d = lambda col: dg[f"{col}{i}"].value; sl = c("A"); p = pol.loc[sl]
    skus.append(dict(id=sl, loc=c("C"), locName=LOCN[c("C")], mat=c("B"), name=c("D"), cls=c("E"), crit=c("F"), uom=c("G"), uv=float(p.unit_value_PKR), d=r(c("J"), 3), sd=r(c("K"), 3), cv=r(c("L"), 3), L=r(c("N"), 1), sL=r(c("O"), 1), nL=int(c("M")),
        sl=c("P"), ss=r(c("T"), 1), ropC=r(c("U"), 1), ropK=r(c("V"), 1), gap=r(c("X"), 3), eoq=r(c("AE"), 1), qRec=r(c("AH"), 1), qCur=r(c("AI"), 1), cap=r(c("AJ"), 1), capChk=c("AK"),
        fill=r(d("E"), 4), so=r(d("F"), 4), issVal=r(d("G"), 0), avgInv=r(d("H"), 0), turns=r(d("I"), 2), dos=r(d("J"), 1), zero=r(d("K"), 3), abc=d("N"), xyz=d("O"), slow=d("P") or "", closeEnd=r(d("Q"), 2), excess=r(d("R"), 2), ipGap=r(d("S"), 2), risk=d("T"), ropAct=d("U"), qAct=d("V")))
ids = [s["id"] for s in skus]
fact["m"] = (fact.date.dt.year - 2024) * 12 + fact.date.dt.month - 7
fact["gv"] = fact.gross_demand * fact.unit_value_PKR; fact["fv"] = fact.fulfilled_demand * fact.unit_value_PKR
mon = fact.groupby(["sku_location_id", "m"]).agg(gv=("gv", "sum"), fv=("fv", "sum"), iv=("issue_value_PKR", "sum"), inv=("closing_value_PKR", "mean"), so=("stockout_flag", "sum"), days=("stockout_flag", "size")).reset_index()
monthly = [[ids.index(a.sku_location_id), int(a.m), round(a.gv), round(a.fv), round(a.iv), round(a.inv), int(a.so), int(a.days)] for a in mon.itertuples()]
daily = {s: dict(close=[round(x, 2) for x in g.closing_stock], ip=[round(x, 2) for x in g.inventory_position], dem=[round(x, 2) for x in g.gross_demand]) for s, g in fact.groupby("sku_location_id")}
for s in skus: s["ipEnd"] = daily[s["id"]]["ip"][-1]
ep = exc[exc.exception_type == "stockout_episode"].copy(); ep["days"] = ep.related_po_id.str.extract(r"days=(\d+)")[0].astype(int)
episodes = [[ids.index(a.sku_location_id), a.date, int(a.days), round(a.quantity, 2), round(a.value_PKR), a.root_cause] for a in ep.itertuples()]
oth = exc[~exc.exception_type.isin(["stockout_episode", "emergency_purchase"])]
writeoffs = [[ids.index(a.sku_location_id), a.date, a.exception_type, round(a.quantity, 2), round(a.value_PKR)] for a in oth.itertuples()]
orders["om"] = (pd.to_datetime(orders.order_date).dt.year - 2024) * 12 + pd.to_datetime(orders.order_date).dt.month - 7
scn = {s: cat.loc[sup.loc[s, "category_id"], "category_name"] for s in sup.index}
ords = [[ids.index(a.sku_location_id), a.po_id, a.supplier_id, scn[a.supplier_id].split(" (")[0], int(a.om), a.po_type, a.status, r(a.late_days_first_receipt, 0), int(a.partial_delivery_flag), round(a.po_value_PKR), a.expected_date, r(a.actual_lead_time_days, 0)] for a in orders.itertuples()]
btr = [[ids.index(a.sku), a.scenario, a.policy, round(a.gross_value), round(a.fulfilled_value), round(a.short_units, 1), round(a.shortage_cost), round(a.avg_inv_value), int(a.orders), round(a.holding_cost), round(a.ordering_cost), round(a.total_cost), int(a.so_days), int(a.days), round(a.rop, 1), round(a.q, 1)] for a in bt.itertuples()]
out = dict(skus=skus, monthly=monthly, daily=daily, episodes=episodes, writeoffs=writeoffs, orders=ords, backtest=btr,
           scenarios=[["S0", "Base case"], ["S1", "Lead time +30%"], ["S2", "Demand volatility +25%"], ["S3", "Service target 90%"], ["S4", "Service target 95%"], ["S5", "Service target 98%"], ["S6", "Holding cost +20%"], ["S7", "Supplier disruption"]])
json.dump(out, open(f"{BASE}/dashboard_data.json", "w"), separators=(",", ":")); print(os.path.getsize(f"{BASE}/dashboard_data.json") // 1024, "KB", len(skus), len(monthly), len(episodes), len(ords), len(btr))

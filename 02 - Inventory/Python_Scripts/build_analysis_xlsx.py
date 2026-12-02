"""Builds OGDCL_M2_Inventory_Analysis.xlsx: cleaned tables, Power Query M scripts, Steps 2-5 as live formulas, Python reconciliation."""
import os, numpy as np, pandas as pd
from scipy.stats import norm
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.worksheet.table import Table, TableStyleInfo
from openpyxl.utils import get_column_letter as L
BASE = os.path.dirname(os.path.abspath(__file__)); D = f"{BASE}/data/"; B = f"{BASE}/00_BOM/"
LABEL = "Illustrative model built from public information and synthetic data. Not company internal data."
rd = lambda n, p=D: pd.read_csv(p + n + ".csv")
fact, orders, pol = rd("fact_sku_location_day"), rd("replenishment_orders"), rd("costs_and_policy")
mm, sites, suplt, exc = rd("material_master", B), rd("sites_and_locations"), rd("suppliers_and_lead_times"), rd("exceptions")
rcp, drill, cal, sup = rd("receipts_log"), rd("drilling_programme"), rd("dim_calendar"), rd("suppliers")
DATE_COLS = {"date","order_date","approval_date","po_release_date","expected_date","first_receipt_date","final_receipt_date","receipt_date","spud_date","release_date","start","end","effective_from"}
INT_PAT = ("_flag","n_receipts","n_orders","spud_day","duration_days","esp_required","review_period_days","receipt_seq","year","month","iso_week","lead_time_days","late_days","lead_time_to_full_days","MOQ_int")
def mtype(name, s):
    if name in DATE_COLS: return "type date"
    if s.dtype == object or str(s.dtype).startswith("str"): return "type text"
    if any(p in name for p in INT_PAT) and name not in ("lead_time_factor","lead_time_cv","historical_lead_time_mean_days","historical_lead_time_std_days"): return "Int64.Type"
    return "type number"
# ---------- data prep
fact["date"] = pd.to_datetime(fact["date"]); fact = fact.sort_values(["sku_location_id", "date"]).reset_index(drop=True)
FCOLS = ["date","material_id","location_id","sku_location_id","bom_version","gross_demand","fulfilled_demand","backorder_cleared","backorder_created","lost_sales","returns","volume_campaign_flag",
         "event_flag","seasonality_index","stockout_flag","opening_stock","receipts","issues","adjustments","closing_stock","on_order","backorders","inventory_position","allocated_stock",
         "unit_value_PKR","material_class","criticality","current_ROP","closing_value_PKR","issue_value_PKR","below_rop_flag","fy"]
fact = fact[FCOLS]; n_f = len(fact); assert (fact.groupby("sku_location_id").size() == 730).all()
for c in ("order_date","approval_date","po_release_date","expected_date","first_receipt_date","final_receipt_date"): orders[c] = pd.to_datetime(orders[c])
rcp["receipt_date"] = pd.to_datetime(rcp.receipt_date); exc["date"] = pd.to_datetime(exc.date); cal["date"] = pd.to_datetime(cal.date)
drill["spud_date"] = pd.to_datetime(drill.spud_date); drill["release_date"] = pd.to_datetime(drill.release_date)
matx = mm[["material_id","material_name","material_type","material_class","stock_uom","unit_cost_PKR","MOQ","lead_time_days","criticality","stockable","sourcing_type","alternate_of","supplier_category_id"]]
DATA = {"Policy": pol, "Material": matx, "Locations": sites, "SupplierLT": suplt, "Orders": orders, "Receipts": rcp, "Exceptions": exc, "Drilling": drill, "Calendar": cal, "Fact": fact}
# ---------- Python reference calculations (independent of Excel formulas)
SL = {"High": 0.98, "Medium": 0.95, "Low": 0.90}
std = orders[(orders.po_type == "STANDARD") & orders.actual_lead_time_days.notna()]
py = []
for sl, g in fact.groupby("sku_location_id", sort=False):
    p = pol.set_index("sku_location_id").loc[sl]; o = std[std.sku_location_id == sl]
    dbar, sd = g.gross_demand.mean(), g.gross_demand.std(ddof=1); Lb, sL = o.actual_lead_time_days.mean(), o.actual_lead_time_days.std(ddof=1)
    z = norm.ppf(SL[p.criticality]); sdlt = np.sqrt(Lb * sd**2 + dbar**2 * sL**2); ss = z * sdlt; rop = dbar * Lb + ss
    Dann = dbar * 365; H = p.unit_value_PKR * (p.holding_cost_rate + p.storage_cost_rate); eoq = np.sqrt(2 * Dann * p.order_cost_PKR / H)
    qrec = max(p.MOQ, np.ceil(eoq / p.lot_size - 1e-9) * p.lot_size)
    py.append(dict(sku_location_id=sl, mean_daily_demand=dbar, sd_daily_demand=sd, n_orders=len(o), mean_LT=Lb, sd_LT=sL, Z=z, sigma_DLT=sdlt, safety_stock=ss, ROP=rop, EOQ=eoq, Q_rec=qrec))
py = pd.DataFrame(py).set_index("sku_location_id")
# ---------- workbook
wb = Workbook(); hf = Font(bold=True, color="FFFFFF"); hfill = PatternFill("solid", fgColor="1F3864"); blue = Font(color="0000FF"); band = PatternFill("solid", fgColor="E8EEF7")
def hdr(ws, row=1, n=None):
    for c in ws[row][: n or ws.max_column]: c.font, c.fill, c.alignment = hf, hfill, Alignment(wrap_text=True, vertical="center", horizontal="center")
colL = {}
for name, df in DATA.items():
    ws = wb.create_sheet(name); ws.append(list(df.columns))
    for row in df.itertuples(index=False): ws.append([None if (isinstance(v, float) and np.isnan(v)) or v is pd.NaT else (v.to_pydatetime() if isinstance(v, pd.Timestamp) else v) for v in row])
    hdr(ws); ws.freeze_panes = "A2"; colL[name] = {c: L(i + 1) for i, c in enumerate(df.columns)}
    for i, c in enumerate(df.columns, 1):
        ws.column_dimensions[L(i)].width = 16 if c not in ("current_review_policy", "material_name") else 40
        if c in DATE_COLS:
            for r in range(2, len(df) + 2): ws.cell(r, i).number_format = "yyyy-mm-dd"
    t = Table(displayName="tbl_" + name, ref=f"A1:{L(len(df.columns))}{len(df) + 1}"); t.tableStyleInfo = TableStyleInfo(name="TableStyleLight9", showRowStripes=True); ws.add_table(t)
last = n_f + 1
def FR(c): return f"Fact!${colL['Fact'][c]}$2:${colL['Fact'][c]}${last}"
def BLK(c): return f"INDEX({FR(c)},$H{{r}}):INDEX({FR(c)},$H{{r}}+$I{{r}}-1)"
def OR(c): return f"Orders!${colL['Orders'][c]}$2:${colL['Orders'][c]}${len(orders) + 1}"
def PR(c): return f"Policy!${colL['Policy'][c]}$2:${colL['Policy'][c]}${len(pol) + 1}"
def PV(c, r): return f"INDEX({PR(c)},MATCH($A{r},{PR('sku_location_id')},0))"
# ---------- Parameters
wp = wb.create_sheet("Parameters"); wp.append(["Parameter", "Value", "Why"])
rowsP = [("Service level, High criticality", 0.98, "Critical items: ESP, casing, bits, diesel, inhibitors; a stockout can interrupt production or drilling"),
         ("Service level, Medium criticality", 0.95, "Standard consumables and spares"), ("Service level, Low criticality", 0.90, "Lubricants: easy to substitute or defer"),
         ("ABC cut-off A (cumulative share of annual issue value)", 0.80, "Standard 80/15/5 rule"), ("ABC cut-off B", 0.95, ""), ("XYZ cut-off X (coefficient of variation below)", 0.5, "Stable demand"),
         ("XYZ cut-off Y (coefficient of variation up to)", 1.0, "Moderate variation; above is Z"), ("Slow-mover threshold: share of days with zero issues above", 0.5, "Intermittent demand flag"),
         ("Stockout risk threshold: share of days with a stockout above", 0.05, "More than 1 day in 20"), ("Overstock threshold: days of supply above", 90, "More than about one quarter of cover"),
         ("ROP change tolerance (+/-)", 0.10, "Differences smaller than 10% are treated as noise")]
for r in rowsP: wp.append(list(r))
hdr(wp)
for r in range(2, 13): wp.cell(r, 2).font = blue
wp.column_dimensions["A"].width = 62; wp.column_dimensions["B"].width = 10; wp.column_dimensions["C"].width = 90
wp["A15"] = "Criticality"; wp["B15"] = "Service level"
for i, (k, rr) in enumerate((("High", 2), ("Medium", 3), ("Low", 4))): wp.cell(16 + i, 1, k); wp.cell(16 + i, 2, f"=B{rr}")
wp["A20"] = "All days are calendar days (demand per calendar day, lead time in calendar days). Blue cells are inputs."; wp["A20"].font = Font(italic=True, color="666666")
# ---------- Calc_ROP_EOQ (Steps 2-4)
wc = wb.create_sheet("Calc_ROP_EOQ"); skus = list(py.index)
H = ["sku_location_id","material_id","location_id","material","class","criticality","stock UoM","first_row_in_Fact","days_in_Fact","mean daily demand (d)","sample sd daily demand (sigma_d)","CV of demand",
     "standard orders with a lead time (n)","mean actual lead time, days (L)","sample sd of lead time, days (sigma_L)","service level","Z","mean demand during lead time","sigma_DLT = sqrt(L*sd^2 + d^2*sigma_L^2)",
     "safety stock = Z x sigma_DLT","ROP calculated = d x L + safety stock","current ROP","ROP gap (calc - current)","ROP gap %","annual demand D = d x 365","order cost S (PKR)","unit value (PKR)",
     "holding rate","storage rate","H = unit value x (holding + storage)","EOQ = sqrt(2DS/H)","MOQ","lot size","recommended Q = max(MOQ, EOQ rounded up to lot)","current order qty","max stock capacity",
     "capacity check (ROP + Q vs capacity)","ROP at 90%","ROP at 95%","ROP at 98%"]
wc.append(H); hdr(wc); wc.row_dimensions[1].height = 62
for i, sl in enumerate(skus):
    r = i + 2; mid, loc = sl.split("|")[1], sl.split("|")[0]
    F = {"A": sl, "B": mid, "C": loc,
     "D": f"=INDEX(Material!$B$2:$B${len(matx)+1},MATCH(B{r},Material!$A$2:$A${len(matx)+1},0))", "E": "=" + PV("material_class", r), "F": "=" + PV("criticality", r), "G": "=" + PV("stock_uom", r),
     "H": f"=MATCH($A{r},{FR('sku_location_id')},0)", "I": f"=COUNTIF({FR('sku_location_id')},$A{r})",
     "J": f"=AVERAGE({BLK('gross_demand').format(r=r)})", "K": f"=STDEV({BLK('gross_demand').format(r=r)})", "L": f"=K{r}/J{r}",
     "M": f"=COUNTIFS({OR('sku_location_id')},$A{r},{OR('po_type')},\"STANDARD\",{OR('actual_lead_time_days')},\">=0\")",
     "N": f"=AVERAGEIFS({OR('actual_lead_time_days')},{OR('sku_location_id')},$A{r},{OR('po_type')},\"STANDARD\")",
     "O": f"=SQRT((SUMPRODUCT(({OR('sku_location_id')}=$A{r})*({OR('po_type')}=\"STANDARD\")*ISNUMBER({OR('actual_lead_time_days')})*({OR('actual_lead_time_days')}^2))-M{r}*N{r}^2)/(M{r}-1))",
     "P": f"=INDEX(Parameters!$B$16:$B$18,MATCH(F{r},Parameters!$A$16:$A$18,0))", "Q": f"=NORMSINV(P{r})", "R": f"=J{r}*N{r}", "S": f"=SQRT(N{r}*K{r}^2+J{r}^2*O{r}^2)",
     "T": f"=Q{r}*S{r}", "U": f"=R{r}+T{r}", "V": "=" + PV("current_ROP", r), "W": f"=U{r}-V{r}", "X": f"=W{r}/V{r}", "Y": f"=J{r}*365", "Z": "=" + PV("order_cost_PKR", r), "AA": "=" + PV("unit_value_PKR", r),
     "AB": "=" + PV("holding_cost_rate", r), "AC": "=" + PV("storage_cost_rate", r), "AD": f"=AA{r}*(AB{r}+AC{r})", "AE": f"=SQRT(2*Y{r}*Z{r}/AD{r})",
     "AF": "=" + PV("MOQ", r), "AG": "=" + PV("lot_size", r), "AH": f"=MAX(AF{r},CEILING(AE{r},AG{r}))", "AI": "=" + PV("current_order_qty", r), "AJ": "=" + PV("max_stock_capacity", r),
     "AK": f"=IF(U{r}+AH{r}>AJ{r},\"Exceeds capacity\",\"OK\")", "AL": f"=R{r}+NORMSINV(0.9)*S{r}", "AM": f"=R{r}+NORMSINV(0.95)*S{r}", "AN": f"=R{r}+NORMSINV(0.98)*S{r}"}
    for k, v in F.items(): wc[f"{k}{r}"] = v
    for k in ("J","K","N","O","R","S","T","U","V","W","Y","AE","AH","AI","AJ","AL","AM","AN","AF","AG","Z","AA","AD"): wc[f"{k}{r}"].number_format = "#,##0.00" if k in ("J","K","N","O","AA") else "#,##0"
    wc[f"L{r}"].number_format = "0.00"; wc[f"X{r}"].number_format = "0%"; wc[f"P{r}"].number_format = "0%"; wc[f"Q{r}"].number_format = "0.000"
for i in range(1, 41): wc.column_dimensions[L(i)].width = 15
wc.column_dimensions["D"].width = 34; wc.freeze_panes = "B2"
# ---------- Diagnosis (Step 5)
wd = wb.create_sheet("Diagnosis"); n = len(skus)
HD = ["sku_location_id","material","class","criticality","fill rate (same day)","share of days with a stockout","annual issue value (PKR)","average inventory value (PKR)","inventory turns","days of supply",
      "zero-issue days %","rank by issue value","cumulative share","ABC","XYZ","slow / intermittent?","closing stock, last day","stock above ROP + Q (last day)","inventory position vs ROP at end","risk flag","ROP action","order quantity action","ROP gap %"]
wd.append(HD); hdr(wd); wd.row_dimensions[1].height = 48
for i, sl in enumerate(skus):
    r = i + 2; c = lambda col: f"Calc_ROP_EOQ!{col}{r}"; blk = lambda col: BLK(col).format(r=r).replace("$H" + str(r), f"Calc_ROP_EOQ!$H{r}").replace("$I" + str(r), f"Calc_ROP_EOQ!$I{r}")
    lastrow = f"Calc_ROP_EOQ!$H{r}+Calc_ROP_EOQ!$I{r}-1"
    G = {"A": sl, "B": f"={c('D')}", "C": f"={c('E')}", "D": f"={c('F')}",
     "E": f"=SUM({blk('fulfilled_demand')})/SUM({blk('gross_demand')})", "F": f"=AVERAGE({blk('stockout_flag')})",
     "G": f"=SUM({blk('issue_value_PKR')})/({c('I')}/365)", "H": f"=AVERAGE({blk('closing_value_PKR')})", "I": f"=G{r}/H{r}",
     "J": f"=AVERAGE({blk('closing_stock')})/AVERAGE({blk('issues')})", "K": f"=COUNTIF({blk('issues')},0)/{c('I')}",
     "L": f"=RANK(G{r},$G$2:$G${n+1})", "M": f"=SUMIF($G$2:$G${n+1},\">=\"&G{r})/SUM($G$2:$G${n+1})",
     "N": f"=IF(M{r}<=Parameters!$B$5,\"A\",IF(M{r}<=Parameters!$B$6,\"B\",\"C\"))", "O": f"=IF({c('L')}<Parameters!$B$7,\"X\",IF({c('L')}<=Parameters!$B$8,\"Y\",\"Z\"))",
     "P": f"=IF(K{r}>Parameters!$B$9,\"Slow / intermittent\",\"\")", "Q": f"=INDEX({FR('closing_stock')},{lastrow})",
     "R": f"=MAX(0,Q{r}-({c('V')}+{c('AI')}))", "S": f"=INDEX({FR('inventory_position')},{lastrow})-{c('V')}",
     "T": f"=IF(AND(F{r}>Parameters!$B$10,J{r}>Parameters!$B$11),\"Stockouts and excess stock\",IF(F{r}>Parameters!$B$10,\"Stockout risk\",IF(J{r}>Parameters!$B$11,\"Overstock risk\",\"OK\")))",
     "U": f"=IF({c('X')}>Parameters!$B$12,\"Raise ROP to calculated\",IF({c('X')}<-Parameters!$B$12,\"Lower ROP to calculated\",\"Keep ROP\"))",
     "V": f"=IF({c('AH')}>{c('AI')}*(1+Parameters!$B$12),\"Raise order qty\",IF({c('AH')}<{c('AI')}*(1-Parameters!$B$12),\"Cut order qty\",\"Keep order qty\"))", "W": f"={c('X')}"}
    for k, v in G.items(): wd[f"{k}{r}"] = v
    for k, f_ in (("E","0.0%"),("F","0.0%"),("G","#,##0"),("H","#,##0"),("I","0.0"),("J","0.0"),("K","0%"),("M","0%"),("Q","#,##0"),("R","#,##0"),("S","#,##0"),("W","0%")): wd[f"{k}{r}"].number_format = f_
for i in range(1, 24): wd.column_dimensions[L(i)].width = 16
wd.column_dimensions["B"].width = 34; wd.column_dimensions["T"].width = 26; wd.column_dimensions["U"].width = 24; wd.freeze_panes = "B2"
# ---------- Reconciliation (Excel vs Python)
wr = wb.create_sheet("Reconciliation"); wr.append(["sku_location_id", "metric", "Excel", "Python (scipy / pandas)", "difference", "status"]); hdr(wr)
metmap = [("mean_daily_demand", "J"), ("sd_daily_demand", "K"), ("n_orders", "M"), ("mean_LT", "N"), ("sd_LT", "O"), ("Z", "Q"), ("sigma_DLT", "S"), ("safety_stock", "T"), ("ROP", "U"), ("EOQ", "AE"), ("Q_rec", "AH")]
rr = 2
for i, sl in enumerate(skus):
    for m_, col in metmap:
        wr[f"A{rr}"] = sl; wr[f"B{rr}"] = m_; wr[f"C{rr}"] = f"=Calc_ROP_EOQ!{col}{i+2}"; wr[f"D{rr}"] = float(py.loc[sl, m_]); wr[f"E{rr}"] = f"=C{rr}-D{rr}"
        wr[f"F{rr}"] = f"=IF(ABS(E{rr})<=0.000001*MAX(1,ABS(D{rr})),\"OK\",\"CHECK\")"; rr += 1
wr["H1"] = "Rows needing attention"; wr["H2"] = f"=COUNTIF(F2:F{rr-1},\"CHECK\")"; wr["H3"] = "Checks passed"; wr["H4"] = f"=COUNTIF(F2:F{rr-1},\"OK\")"
for i in range(1, 9): wr.column_dimensions[L(i)].width = 22
wr.freeze_panes = "A2"
# ---------- Hand checks (three independently checked calculations; inputs are Python values, formulas redo the arithmetic)
wh = wb.create_sheet("Hand_Checks"); wh["A1"] = "Three independently checked calculations (inputs below are pasted values from Python, not links; formulas redo the arithmetic)"; wh["A1"].font = Font(bold=True, size=12)
row = 3
for sl in ("LOC-F1|M01", "LOC-DB|M11", "LOC-F2|M10"):
    p = pol.set_index("sku_location_id").loc[sl]; q = py.loc[sl]; r0 = skus.index(sl) + 2
    wh[f"A{row}"] = sl; wh[f"A{row}"].font = Font(bold=True, color="1F3864")
    items = [("mean daily demand d", float(q.mean_daily_demand)), ("sample sd of daily demand", float(q.sd_daily_demand)), ("mean lead time L (days)", float(q.mean_LT)), ("sd of lead time (days)", float(q.sd_LT)),
             ("service level", SL[p.criticality]), ("order cost S (PKR)", float(p.order_cost_PKR)), ("unit value (PKR)", float(p.unit_value_PKR)), ("holding + storage rate", float(p.holding_cost_rate + p.storage_cost_rate))]
    for k, (lab, v) in enumerate(items): wh[f"A{row+1+k}"] = lab; wh[f"B{row+1+k}"] = v; wh[f"B{row+1+k}"].font = blue
    b = row + 1; s = row + 9
    steps = [("Z = NORMSINV(service level)", f"=NORMSINV(B{b+4})"), ("sigma_DLT = sqrt(L x sd^2 + d^2 x sigma_L^2)", f"=SQRT(B{b+2}*B{b+1}^2+B{b}^2*B{b+3}^2)"),
             ("safety stock = Z x sigma_DLT", f"=B{s}*B{s+1}"), ("ROP = d x L + safety stock", f"=B{b}*B{b+2}+B{s+2}"),
             ("EOQ = sqrt(2 x (d x 365) x S / (unit value x rate))", f"=SQRT(2*B{b}*365*B{b+5}/(B{b+6}*B{b+7}))")]
    for k, (lab, f_) in enumerate(steps):
        wh[f"A{s+k}"] = lab; wh[f"B{s+k}"] = f_; wh[f"C{s+k}"] = ["", "", "", f"=Calc_ROP_EOQ!U{r0}", f"=Calc_ROP_EOQ!AE{r0}"][k]
        if k == 2: wh[f"C{s+k}"] = f"=Calc_ROP_EOQ!T{r0}"
        if k == 1: wh[f"C{s+k}"] = f"=Calc_ROP_EOQ!S{r0}"
        if k == 0: wh[f"C{s+k}"] = f"=Calc_ROP_EOQ!Q{r0}"
        wh[f"D{s+k}"] = f"=IF(ABS(B{s+k}-C{s+k})<=0.000001*MAX(1,ABS(C{s+k})),\"matches Calc sheet\",\"CHECK\")"
    wh[f"C{row}"] = "Calc_ROP_EOQ sheet"; wh[f"D{row}"] = "Result"; row = s + 7
wh.column_dimensions["A"].width = 58; wh.column_dimensions["B"].width = 18; wh.column_dimensions["C"].width = 20; wh.column_dimensions["D"].width = 22
# ---------- Power Query documentation and M code
PQ = {"fact_sku_location_day": ("data", "date x SKU-location (19,710 rows)", "date + sku_location_id", "None expected; quantities stay numeric, flags stay 0/1", "Fact: sku_location_id to Policy; date to Calendar", "Load to Data Model"),
      "demand_daily": ("data", "date x SKU-location", "date + sku_location_id", "exceptional_event_text blank in most rows (kept as null)", "Same as Fact (optional, Fact already joins it)", "Connection only"),
      "inventory_daily": ("data", "date x SKU-location", "date + sku_location_id", "None", "Same as Fact (optional)", "Connection only"),
      "replenishment_orders": ("data", "one row per PO", "po_id", "Receipt dates and lead times are null for open or partial orders: kept on purpose (status column)", "Orders: sku_location_id to Policy; supplier_id to Suppliers", "Load to Data Model"),
      "receipts_log": ("data", "one row per delivery", "receipt_id", "None", "Receipts: po_id to Orders", "Load to Data Model"),
      "costs_and_policy": ("data", "one row per SKU-location (27)", "sku_location_id", "None", "Policy: material_id to Material; bin_id to Locations; primary_supplier_id to Suppliers", "Load to Data Model"),
      "suppliers": ("data", "one row per supplier (16)", "supplier_id", "None", "Suppliers: supplier_id to Orders and SupplierLT", "Load to Data Model"),
      "suppliers_and_lead_times": ("data", "supplier x material", "supplier_id + material_id", "Standard deviation and CV null where only one order exists", "SupplierLT: supplier_id to Suppliers", "Load to Data Model"),
      "exceptions": ("data", "one row per exception or stockout episode", "exception_id", "related_po_id is blank except emergency purchases; for stockout episodes it holds 'end=date; days=n'", "Exceptions: sku_location_id to Policy", "Load to Data Model"),
      "sites_and_locations": ("data", "location x bin (10 rows)", "bin_id", "None", "Locations: bin_id to Policy", "Load to Data Model"),
      "drilling_programme": ("data", "one row per well (23)", "well_id", "None", "none (explains well-material demand)", "Load to Data Model"),
      "dim_calendar": ("data", "one row per day (730)", "date", "None", "Calendar: date to Fact", "Load to Data Model"),
      "material_master": ("bom", "one row per material (19; M05 and alternates not stocked)", "material_id", "alternate_of blank for primary materials", "Material: material_id to Policy", "Load to Data Model")}
mcode = []
for q, (folder, *_ ) in PQ.items():
    df = pd.read_csv((D if folder == "data" else B) + q + ".csv"); types = ", ".join(f'{{"{c}", {mtype(c, df[c])}}}' for c in df.columns)
    fld = "DataFolder" if folder == "data" else "BomFolder"
    mcode.append((q, f'let\n    Source = Csv.Document(File.Contents({fld} & "{q}.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),\n    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),\n    Typed = Table.TransformColumnTypes(Promoted, {{{types}}}, "en-US"),\n    NoDuplicates = Table.Distinct(Typed)\nin\n    NoDuplicates'))
params = [("DataFolder", '"C:\\\\OGDCL_M2_Inventory\\\\data\\\\" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]'),
          ("BomFolder", '"C:\\\\OGDCL_M2_Inventory\\\\00_BOM\\\\" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]')]
wq = wb.create_sheet("PQ_M_Code"); wq.append(["Query name", "M code (paste into Home > Advanced Editor; create the two parameters first; change the folder paths)"]); hdr(wq)
for nme, code in params: wq.append([nme + " (parameter)", code])
for nme, code in mcode: wq.append([nme, code])
for r in wq.iter_rows(min_row=2): 
    for c in r: c.alignment = Alignment(wrap_text=True, vertical="top")
wq.column_dimensions["A"].width = 30; wq.column_dimensions["B"].width = 150
open(f"{BASE}/docs/PowerQuery_M_scripts.txt", "w", encoding="utf-8").write("// OGDCL Milestone 2: Power Query M scripts. " + LABEL + "\n// Create the parameters first, then one blank query per script (Home > Advanced Editor).\n\n" +
    "\n\n".join(f"// ===== {n} (parameter) =====\n{c}" for n, c in params) + "\n\n" + "\n\n".join(f"// ===== {n} =====\n{c}" for n, c in mcode))
ws2 = wb.create_sheet("PQ_Steps"); ws2.append(["Query / table", "Source file", "Row grain", "Key", "Type conversions", "Missing-value handling", "Relationships (Data Model)", "Load destination"]); hdr(ws2)
for q, (folder, grain, key, miss, rel, dest) in PQ.items():
    ws2.append([q, ("data/" if folder == "data" else "00_BOM/") + q + ".csv", grain, key, "Dates to Date; counts and flags to Whole Number; quantities, prices and PKR to Decimal Number; IDs and labels to Text (locale en-US)", miss, rel, dest])
ws2.append([]); ws2.append(["Steps applied in every query", "1 Read CSV (UTF-8); 2 Promote first row to headers; 3 Set column types; 4 Remove exact duplicate rows (none found in the generated data); 5 Keep nulls where they are meaningful (open orders)."])
ws2.append(["Relationships to create", "Fact[sku_location_id] > Policy[sku_location_id] (many to one); Fact[date] > Calendar[date]; Orders[sku_location_id] > Policy; Orders[supplier_id] > Suppliers[supplier_id]; Receipts[po_id] > Orders[po_id]; Exceptions[sku_location_id] > Policy; Policy[material_id] > Material[material_id]; Policy[bin_id] > Locations[bin_id]; Policy[primary_supplier_id] > Suppliers[supplier_id]; SupplierLT[supplier_id] > Suppliers[supplier_id]."])
ws2.append(["Double-counting rule", "Do not relate Orders to Fact directly: one SKU-location has many orders and many days, so totals would multiply. Always go through Policy."])
for r in ws2.iter_rows(min_row=2):
    for c in r: c.alignment = Alignment(wrap_text=True, vertical="top")
for k, w in zip("ABCDEFGH", (28, 34, 30, 24, 52, 52, 60, 20)): ws2.column_dimensions[k].width = w
# ---------- README
wr0 = wb.active; wr0.title = "README"
lines = [LABEL, "", "OGDCL crude oil: Milestone 2 inventory analysis workbook (BOM v1.0, 27 SKU-locations, 730 days).",
 "", "WHAT IS IN HERE", "PQ_Steps: row grain, type conversions, missing-value handling and relationships for each table (brief Step 1).",
 "PQ_M_Code: Power Query M scripts for every table plus two folder parameters. Paste them into Excel's Advanced Editor (also in docs/PowerQuery_M_scripts.txt).",
 "Data sheets (Policy, Material, Locations, SupplierLT, Orders, Receipts, Exceptions, Drilling, Calendar, Fact): the cleaned tables as Excel Tables, i.e. the result of the queries.",
 "Parameters: service levels by criticality, ABC/XYZ cut-offs and risk thresholds (blue = inputs).",
 "Calc_ROP_EOQ: Steps 2 to 4 as live formulas: demand mean and sd, actual lead time and its variability, Z, demand during lead time, safety stock, ROP, annual demand, holding cost, EOQ with MOQ and lot rounding.",
 "Diagnosis: Step 5: fill rate, stockouts, turns, days of supply, ABC/XYZ, slow movers, excess stock, calculated versus current ROP, recommended action.",
 "Reconciliation: every key Excel result next to an independent Python value (scipy and pandas). Hand_Checks: three calculations redone step by step.",
 "", "IMPORTANT, PLEASE READ", "1. This file does not contain live Power Query connections. I cannot create those outside Excel, so the queries are supplied as M scripts and the data are loaded as tables. To make it a true Power Query workbook, create the queries from PQ_M_Code and load them to the Data Model, then relate tables as listed in PQ_Steps.",
 "2. I could not run the M scripts in Excel here. If a type step reports a column error, check the column name against the CSV header.",
 "3. All days are calendar days. Lead time is order date to first receipt. The normal-demand safety stock formulas are weak for lumpy items (ESP units, casing, bits, wellhead): see Step 7 of the brief.",
 "4. Everything is synthetic or assumed; see docs/assumptions_register.csv and docs/evidence_pack.csv in the ZIP."]
for i, t in enumerate(lines, 1): wr0.cell(i, 1, t)
wr0["A1"].font = Font(bold=True, color="C00000"); wr0.column_dimensions["A"].width = 160
for r in (5, 16): wr0.cell(r if r < 16 else 15, 1).font = Font(bold=True)
order = ["README", "PQ_Steps", "PQ_M_Code", "Parameters", "Calc_ROP_EOQ", "Diagnosis", "Reconciliation", "Hand_Checks", "Policy", "Material", "Locations", "SupplierLT", "Orders", "Receipts", "Exceptions", "Drilling", "Calendar", "Fact"]
wb._sheets = [wb[s] for s in order]
wb.calculation.fullCalcOnLoad = True
wb.save(f"{BASE}/OGDCL_M2_Inventory_Analysis.xlsx"); py.to_csv(f"{BASE}/docs/python_reference_calculations.csv")
print("saved", len(skus), "SKU-locations; min standard orders per SKU-loc:", int(py.n_orders.min()))

"""Builds documentation: data dictionary, assumptions register, evidence pack, KPI catalogue, README, ERD, adapted master prompt."""
import os, pandas as pd
BASE = os.path.dirname(os.path.abspath(__file__)); D = f"{BASE}/data/"; DOC = f"{BASE}/docs/"; os.makedirs(DOC, exist_ok=True)
LABEL = "Illustrative model built from public information and synthetic data. Not company internal data."
S, A, DV, R = "SYNTHETIC", "ASSUMED", "DERIVED", "REAL"
C = {  # column: (definition, unit, provenance)
 "date": ("Calendar day of the record", "date", S), "material_id": ("Material ID from approved BOM v1.0 material_master", "id", A), "location_id": ("Store location ID", "id", A),
 "sku_location_id": ("Key = location_id|material_id; one stock-keeping unit at one store", "id", A), "bom_version": ("Version of the approved BOM that the record is tied to (1.0)", "text", A),
 "gross_demand": ("Unconstrained material requirement for the day (what operations wanted to use), BOM usage x crude volume or drilling programme", "stock UoM", S),
 "fulfilled_demand": ("Part of the day's gross demand issued from stock the same day", "stock UoM", S), "backorder_cleared": ("Earlier unmet demand issued today from newly available stock", "stock UoM", S),
 "backorder_created": ("Part of today's unmet demand that stays open as a backorder", "stock UoM", S), "lost_sales": ("Part of today's unmet demand not recoverable (workaround or emergency buy outside the system); called lost requirement for internal materials", "stock UoM", S),
 "returns": ("Unused material returned to stock (well materials at well release)", "stock UoM", S), "volume_campaign_flag": ("1 if the Milestone 1 weekly series flags a demand campaign week (the promotion field; illustrative for crude)", "0/1", S),
 "event_flag": ("1 if the Milestone 1 series flags an event or peak-season week", "0/1", S), "seasonality_index": ("Weekly crude volume divided by its 24-month average", "ratio", DV),
 "stockout_flag": ("1 if any demand went unmet that day (gross demand > fulfilled)", "0/1", DV), "exceptional_event_text": ("One-off shock label from the Milestone 1 series (blank in most weeks)", "text", S),
 "opening_stock": ("On-hand stock at start of day (= previous closing)", "stock UoM", S), "receipts": ("Quantity received into stock today (sum of receipts_log)", "stock UoM", S),
 "issues": ("Quantity issued out of stock today (= fulfilled + backorder cleared)", "stock UoM", S), "adjustments": ("Net signed stock adjustments: returns plus cycle-count variance, damage, expiry and obsolescence", "stock UoM", S),
 "closing_stock": ("On-hand at end of day = opening + receipts - issues + adjustments", "stock UoM", DV), "on_order": ("Ordered but not yet received quantity at end of day", "stock UoM", DV),
 "backorders": ("Open backordered quantity at end of day", "stock UoM", DV), "inventory_position": ("Closing stock + on order - backorders", "stock UoM", DV),
 "allocated_stock": ("Drilling base only: stock reserved for the scheduled well consumption in the next 7 days", "stock UoM", DV),
 "po_id": ("Purchase order ID", "id", S), "pr_id": ("Purchase requisition ID raised when the reorder trigger fired", "id", S), "supplier_id": ("Supplier ID (generic synthetic supplier, no real names)", "id", A),
 "po_type": ("STANDARD (policy-triggered) or EMERGENCY (expedited for a critical backorder)", "text", S), "order_date": ("Date the requisition was raised (reorder trigger)", "date", S), "approval_date": ("Date the requisition was approved", "date", S),
 "po_release_date": ("Date the PO was released to the supplier (same day as approval)", "date", S), "ordered_qty": ("Quantity ordered", "stock UoM", S), "stock_uom": ("Stock and purchasing unit of measure", "text", A),
 "unit_price_PKR": ("Price paid per stock UoM, with 9% annual drift, noise, supplier factor and emergency premium", "PKR per UoM", S), "po_value_PKR": ("Ordered quantity x unit price", "PKR", DV),
 "expected_date": ("PO release date + supplier promised lead time", "date", S), "first_receipt_date": ("Date of first delivery (blank if not yet received)", "date", S),
 "final_receipt_date": ("Date the order was fully received (blank if open or partial)", "date", S), "received_qty": ("Quantity received by 30 Jun 2026", "stock UoM", S),
 "partial_delivery_flag": ("1 if the supplier split the delivery into two parts", "0/1", S), "n_receipts": ("Number of deliveries received so far", "count", S),
 "actual_lead_time_days": ("First receipt date minus order date (calendar days)", "days", DV), "lead_time_to_full_days": ("Final receipt date minus order date (calendar days)", "days", DV),
 "late_days_first_receipt": ("First receipt date minus expected date (positive = late)", "days", DV), "disruption_id": ("ID of a synthetic supplier disruption affecting this order, blank if none", "id", S),
 "status": ("RECEIVED, PARTIAL_OPEN or OPEN at the end of the horizon (open cases preserved deliberately)", "text", S),
 "receipt_id": ("Receipt line ID", "id", S), "receipt_date": ("Date of the delivery", "date", S), "receipt_qty": ("Quantity delivered", "stock UoM", S), "receipt_seq": ("1 = first delivery of the PO, 2 = remainder", "count", S),
 "bin_id": ("Storage bin ID", "id", A), "unit_value_PKR": ("Base unit cost from the BOM material master (FY26 prices)", "PKR per UoM", A), "order_cost_PKR": ("Cost of placing one order (domestic 12,000; mixed 18,000; imported 30,000)", "PKR per order", A),
 "holding_cost_rate": ("Annual capital and obsolescence holding cost as a share of unit value", "share per year", A), "storage_cost_rate": ("Annual storage cost as a share of unit value, by storage type", "share per year", A),
 "shortage_cost_PKR_per_unit": ("Cost per unit not available when needed = multiple of unit value (0.6 high, 0.3 medium, 0.15 low criticality)", "PKR per unit", A),
 "MOQ": ("Minimum order quantity", "stock UoM", A), "lot_size": ("Pack or lot multiple for orders", "stock UoM", A), "plan_daily_use": ("Planner's frozen average daily use (first 56 days of the horizon, or planned wells for the drilling base)", "stock UoM per day", A),
 "current_ROP": ("Baseline reorder point: plan daily use x (promised lead time + 10 days), no statistical safety stock", "stock UoM", A), "current_order_qty": ("Baseline order quantity: 40 days of plan use (30 for slow-moving spares), rounded to lot and MOQ", "stock UoM", A),
 "max_stock_capacity": ("Maximum storable quantity = 2.5 x (ROP + order quantity)", "stock UoM", A), "current_review_policy": ("Text description of the baseline replenishment rule", "text", A), "review_period_days": ("1 = daily review, 7 = weekly (Monday)", "days", A),
 "primary_supplier_id": ("Supplier receiving about 80% of orders", "id", A), "secondary_supplier_id": ("Supplier receiving the other 20% and emergency orders", "id", A), "promised_lead_time_days": ("Promised lead time", "days", A),
 "criticality": ("High, Medium or Low from the BOM material master", "text", A), "material_class": ("Continuous consumable, Slow-moving spare or Project-driven (lumpy)", "text", A), "provenance_tag": ("REAL, DERIVED, ASSUMED or SYNTHETIC", "text", ""),
 "historical_lead_time_mean_days": ("Mean actual lead time of standard orders", "days", DV), "historical_lead_time_std_days": ("Sample standard deviation of actual lead time", "days", DV), "lead_time_cv": ("Standard deviation divided by mean lead time", "ratio", DV),
 "on_time_rate": ("Share of standard orders whose first delivery arrived on or before the expected date", "share", DV), "partial_delivery_rate": ("Share of orders delivered in two parts", "share", DV), "n_orders": ("Number of standard orders", "count", DV),
 "supplier_name": ("Generic synthetic supplier name", "text", A), "category_id": ("Supplier category from the BOM supplier_category_map", "id", A), "sourcing_type": ("Domestic, Mixed or Imported", "text", A),
 "lead_time_factor": ("Supplier lead time as a multiple of the material lead time (A 1.00, B 1.15)", "ratio", A), "price_factor": ("Supplier price as a multiple of unit cost (A 1.00, B 0.97)", "ratio", A),
 "assumed_reliability": ("Assumed on-time reliability (A 0.92, B 0.85); realised value is in suppliers_and_lead_times", "share", A), "partial_delivery_prob": ("Probability that an order is delivered in two parts", "share", A),
 "description": ("Description of the synthetic disruption", "text", S), "start": ("First order date affected", "date", S), "end": ("Last order date affected", "date", S), "extra_days": ("Extra transit days added to affected orders", "days", S),
 "exception_id": ("Exception ID", "id", S), "exception_type": ("stockout_episode, emergency_purchase, cycle_count_variance, damage, expiry_write_off or obsolescence_write_off", "text", S),
 "quantity": ("Signed quantity for adjustments, units short for stockout episodes, units ordered for emergency purchases", "stock UoM", S), "value_PKR": ("Absolute quantity x unit value (emergency: x PO price)", "PKR", DV),
 "related_po_id": ("Emergency purchases: the PO ID. Stockout episodes: text 'end=date; days=n'", "text", S), "root_cause": ("Rule-based cause tag (synthetic)", "text", S),
 "net_saleable_bbl": ("Net saleable crude for the day at the field = Milestone 1 weekly volume / 7 x noise x field share", "bbl", S), "gross_oil_bbl": ("Net bbl x gross-oil factor from BOM header (process losses)", "bbl", DV),
 "lifted_fluid_bbl": ("Gross oil / (1 - 35% water cut)", "bbl", DV), "produced_water_bbl": ("Lifted fluid minus gross oil (by-product)", "bbl", DV), "bom_id": ("BOM ID (BOM-OP operating or BOM-WELL well construction)", "id", A), "parent_sku": ("Parent product SKU of the BOM", "id", A),
 "well_id": ("Development well ID", "id", S), "fiscal_year": ("FY25 (12 wells, ASSUMED) or FY26 (11 wells, REAL per annual report p.40)", "text", ""), "spud_day": ("Day index from 1 Jul 2024 when drilling starts", "days", S),
 "duration_days": ("Drilling and completion duration", "days", S), "depth_factor": ("Well-specific scaling of casing, tubing, cement, mud and diesel (lognormal, mean 1, sd 0.10)", "ratio", S), "esp_required": ("1 if the well gets an ESP", "0/1", S),
 "spud_date": ("Drilling start date", "date", S), "release_date": ("Date the rig is released and returns are booked", "date", S),
 "closing_value_PKR": ("Closing stock x unit value", "PKR", DV), "issue_value_PKR": ("Issues x unit value", "PKR", DV), "below_rop_flag": ("1 if inventory position is at or below the baseline ROP", "0/1", DV), "fy": ("Fiscal year (July to June)", "text", DV),
 "year": ("Calendar year", "year", DV), "month": ("Calendar month", "month", DV), "fiscal_year_dim": ("", "", ""), "iso_week": ("ISO week number", "week", DV), "weekly_crude_bbl": ("Milestone 1 weekly net saleable crude volume", "bbl per week", S), "volume_seasonality_index": ("Weekly volume / 24-month average", "ratio", DV),
 "plant": ("Assumed plant or field name (not a real OGDCL site)", "text", A), "warehouse": ("Store name", "text", A), "region": ("Assumed region", "text", A), "storage_type": ("Type of storage", "text", A), "capacity_description": ("Description of bin capacity (numeric capacity is per SKU in costs_and_policy)", "text", A),
 "component_id": ("Material ID of the BOM component", "id", A), "component_name": ("Component name", "text", A), "material_type": ("Material type from the BOM", "text", A),
 "usage_rate_per_parent_in_stock_uom": ("BOM net requirement per parent output basis (1,000 bbl or one well) in stock UoM", "stock UoM", A), "parent_output_uom": ("Output basis of the parent", "text", A),
 "conversion_factor": ("Usage UoM to stock UoM factor", "ratio", A), "scrap_yield_percent": ("Loss allowance in the BOM", "%", A), "product_family": ("Product family", "text", A), "pack_conversion": ("Pack or conversion note", "text", A), "version": ("BOM version", "text", A),
}
OV = {("costs_and_policy", "promised_lead_time_days"): ("Primary supplier promised lead time", "days", A), ("replenishment_orders", "promised_lead_time_days"): ("Expected date minus order date", "days", S),
      ("suppliers_and_lead_times", "promised_lead_time_days"): ("Mean promised lead time of the supplier's standard orders", "days", DV), ("dim_calendar", "fiscal_year"): ("Fiscal year (July to June)", "text", DV),
      ("drilling_programme", "fiscal_year"): ("FY25 (12 wells, ASSUMED) or FY26 (11 wells, REAL per annual report p.40)", "text", ""), ("fact_sku_location_day", "fy"): ("Fiscal year (July to June)", "text", DV),
      ("supplier_disruption_events", "supplier_id"): ("Supplier affected, blank if the whole sourcing type", "id", S), ("supplier_disruption_events", "sourcing_type"): ("Sourcing type affected, blank if one supplier", "text", S),
      ("costs_and_policy", "criticality"): ("High, Medium or Low from the BOM material master", "text", A)}
rows = []
for f in sorted(os.listdir(D)):
    t = f[:-4]
    for c in pd.read_csv(D + f, nrows=1).columns:
        d = OV.get((t, c)) or C.get(c)
        if d is None: raise SystemExit(f"Undocumented column {t}.{c}")
        prov = d[2] or (S if t not in ("dim_calendar",) else DV)
        rows.append(dict(table=t, column=c, definition=d[0], unit=d[1], provenance_tag=prov))
pd.DataFrame(rows).to_csv(f"{DOC}data_dictionary.csv", index=False, encoding="utf-8-sig")

assump = [
 ("AS01","Sites: Field Store A, Field Store B, Drilling Base Store (all assumed, not real OGDCL sites)","3 stores","2 to 5","Needed for SKU-location demand; 27 SKU-locations give 19,710 daily rows (minimum 15,000)",A),
 ("AS02","Crude volume split between fields A and B","60% / 40%","50/50 to 70/30","Unequal fields make location demand differ",A),
 ("AS03","Daily crude volume = Milestone 1 weekly series / 7 x lognormal noise (sd 3%); weekly series is itself synthetic","seed 42","sd 1% to 6%","Links inventory demand to the earlier forecasting project",S),
 ("AS04","Drilling programme: FY25 12 development wells (ASSUMED), FY26 11 (REAL, report p.40), spacing about 28 days with jitter","23 wells","FY25 10 to 16","FY26 count is public; FY25 count is not in the sources read",A),
 ("AS05","Well depth factor lognormal, sd 10%; duration 45 days x factor (35 to 60)","sd 0.10","0.05 to 0.20","Wells differ in depth",S),
 ("AS06","Continuous consumable noise (daily lognormal sd): M01 12%, M02 12%, M03 15%, M04 18%, M06 25%","see text","0.5x to 1.5x","Dosing and fuel use vary day to day",S),
 ("AS07","Slow-moving spares: issue on 50% (M07), 40% (M08), 30% (M09) of days with lumpy sizes; ESP single units with daily probability equal to its BOM mean","see text","0.5x to 1.5x","Maintenance-job demand is lumpy",S),
 ("AS08","Well material issue schedule: casing 20/59/21% at days 0/10/30; cement 22/55/23% at days 3/18/35; mud daily; bits evenly; tubing, completion kit, wellhead and ESP at the end","see text","n/a","Gives lumpy project demand tied to the BOM-WELL",A),
 ("AS09","Returns at well release: cement 2%, mud chemicals 3%, casing 1% of well requirement","2% / 3% / 1%","0% to 5%","Unused material goes back to stock",S),
 ("AS10","Supplier lead time = promised x lognormal; bias +5% domestic, +8% mixed, +12% imported; sd 12% / 18% / 25%","see text","sd 0.5x to 1.5x","Imported items have longer, more variable lead times",A),
 ("AS11","Two suppliers per category: A (80% of orders, reliability 0.92, partial delivery 10%) and B (20%, 0.85, 18%, lead time 1.15x, price 0.97x)","see text","n/a","Simple dual sourcing",A),
 ("AS12","Approval delay 1 to 3 days domestic, 2 to 5 days mixed or imported","see text","0.5x to 2x","Internal approval time",A),
 ("AS13","Three synthetic disruptions: chemical blender outage (Nov 2024, +20 days), flood delays to domestic deliveries (Aug 2025, +7), shipping delays to imports (Mar to May 2026, +15)","3 events","n/a","Matches the Aug 2025 and Apr 2026 events in Milestone 1; the Nov 2024 event is invented",S),
 ("AS14","Baseline policy: (s,Q) with s = plan daily use x (promised lead time + 10 days), no statistical safety stock; Q = 40 days of plan use (30 for slow-moving spares); weekly review for spares, daily otherwise","see text","buffer 0 to 20 days","A plausible planner rule of thumb that leaves room for improvement",A),
 ("AS15","Plan daily use frozen from the first 56 days (field) or 12 wells a year (drilling base)","frozen","n/a","Planner does not update the plan, so growth and seasonality create stockouts",A),
 ("AS16","Backorder share of unmet demand: High 60%, Medium 70%, Low 30%; the rest is lost requirement","see text","n/a","Some needs are met by workarounds",A),
 ("AS17","Emergency purchase for High criticality after 3 consecutive backorder days (Medium after 7), at most one per 14 days, 25% price premium, lead time 3 / 5 / 12 days","see text","n/a","Critical items are expedited",A),
 ("AS18","Holding cost rate 18% a year plus storage 1% to 3% by type; order cost PKR 12,000 / 18,000 / 30,000; shortage cost 0.6 / 0.3 / 0.15 x unit value","see text","holding 15% to 28%","Standard cost parameters, no company data",A),
 ("AS19","Unit prices from BOM material master (FY26 level) with 9% annual drift and 2% noise on POs","9% a year","5% to 14%","Inflation assumption",A),
 ("AS20","Random adjustment events: damage 0.15% of days; quarterly cycle-count variance sd 0.3%; chemical expiry when cover exceeds 120 days; two obsolescence write-offs for filters, seals and valves per store","see text","0.5x to 2x","Needed for exceptions and adjustments",S),
 ("AS21","Initial stock = ROP + half the order quantity; no open orders at 1 Jul 2024","start-up","n/a","Simplifies start-up",A),
 ("AS22","Weekly crude demand used as a proxy for net saleable crude handled and consumed; shock weeks lower throughput","proxy","n/a","Links to Milestone 1",A),
 ("AS23","Electricity (M05) is a non-stocked utility and excluded; alternates M02A and M11A are used only through emergency substitution and not modelled as separate SKUs","excluded","n/a","Cannot be stored / low volume",A),
 ("AS24","Demand is exogenous: stockouts do not delay wells or production","exogenous","n/a","Simplification; real shortages can cause interruptions",A),
]
pd.DataFrame(assump, columns=["assumption_id", "assumption", "base_value", "low_to_high_range", "rationale", "provenance_tag"]).to_csv(f"{DOC}assumptions_register.csv", index=False, encoding="utf-8-sig")
ev = pd.read_csv(f"{BASE}/00_BOM/evidence_register.csv")
extra = pd.DataFrame([("11 development wells drilled in FY26 (used for the FY26 drilling programme)", "OGDC Annual Report 2026, PDF page 40", "REAL"),
                      ("Average net saleable crude 32,861 bpd in FY26 (cross-check of the volume driver)", "OGDC Annual Report 2026, PDF page 60", "REAL"),
                      ("FY27 plan: 16 development wells", "OGDC Annual Report 2026, PDF page 41", "REAL"),
                      ("Stores, spare parts and loose tools Rs 24.86bn (company total, for scale)", "OGDC Annual Report 2026, PDF page 107", "REAL"),
                      ("Weekly crude volume series (synthetic, calibrated to FY24 to FY26 figures)", "MGT353_Forecasting_M1_OGDC_Dataset.xlsx (Milestone 1)", "SYNTHETIC")],
                     columns=["real_fact", "source_document_page", "provenance_tag"])
pd.concat([ev.rename(columns={"real_fact": "fact"}), extra.rename(columns={"real_fact": "fact"})], ignore_index=True).to_csv(f"{DOC}evidence_pack.csv", index=False, encoding="utf-8-sig")
kpi = [
 ("Fill rate (same day)","All","Sum fulfilled_demand / Sum gross_demand","date x SKU-location, summed over the filter","Exclude M05; filter by class or location","Do not add backorder_cleared to the numerator: it belongs to earlier demand"),
 ("Fill rate (incl. backorders)","COO","(fulfilled_demand + backorder_cleared) / (gross_demand)","period totals","Same","Over a short window backorder_cleared can come from demand outside the window"),
 ("Stockout days %","Inventory Manager","Count of days with stockout_flag = 1 / count of days","date x SKU-location","Per SKU-location","Average of SKU percentages is not the pooled percentage"),
 ("Inventory value","CEO","Sum closing_value_PKR on a date; average over period for working capital","date","Use closing_stock only","Never sum daily values across days to get a balance"),
 ("Inventory turns","CEO","Annual issue_value_PKR / average inventory value","SKU-location or total","Use issues, not gross demand","Do not divide 24 months of issues by a one-year average without annualising"),
 ("Days of supply","Inventory Manager","closing_stock / average daily issues over the previous 30 days","date x SKU-location","Skip SKUs with zero issues","Lumpy items swing wildly day to day; use averages"),
 ("ABC class","Inventory Manager","Rank SKU-locations by annual issue value: A top 80%, B next 15%, C last 5%","SKU-location","Whole horizon","Rank at SKU-location, not material, or shared M04 and M10 are double counted"),
 ("XYZ class","Inventory Manager","Coefficient of variation of daily gross demand: X < 0.5, Y 0.5 to 1, Z > 1","SKU-location","Whole horizon","Zero-demand days are real and must stay in"),
 ("Actual lead time and variability","Inventory Manager","Mean and sample standard deviation of actual_lead_time_days","standard PO","po_type = STANDARD, received orders","Emergency orders distort the mean; open orders have no lead time yet"),
 ("Supplier on-time rate","COO","Share of standard orders with late_days_first_receipt <= 0","PO","STANDARD, received","Partial deliveries count once, by first receipt"),
 ("Reorder alerts","Inventory Manager","inventory_position <= current_ROP (below_rop_flag = 1)","date x SKU-location","Latest date","Use inventory position, not on-hand"),
 ("Emergency purchase spend","COO","Sum po_value_PKR where po_type = EMERGENCY","PO","Whole horizon","Orders open at the end are still committed spend"),
 ("Excess stock value","CEO","Value of closing_stock above ROP + order quantity","date x SKU-location","Latest date or average","Stock plus on-order is not on-hand"),
 ("Avoided stockout exposure","CEO","Sum shortage_cost_PKR_per_unit x units short, baseline minus improved policy","scenario","Same demand history","Do not include backorders twice (created and cleared)"),
]
pd.DataFrame(kpi, columns=["kpi", "audience", "formula", "grain", "filters", "double_counting_risk"]).to_csv(f"{DOC}kpi_definitions.csv", index=False, encoding="utf-8-sig")
open(f"{BASE}/requirements.txt", "w").write("numpy>=1.26\npandas>=2.1\n")
open(f"{DOC}ERD.md", "w", encoding="utf-8").write(f"""# Entity relationship diagram (text)
{LABEL}

```mermaid
erDiagram
  MATERIAL_MASTER ||--o{{ COSTS_AND_POLICY : "material_id"
  SITES_AND_LOCATIONS ||--o{{ COSTS_AND_POLICY : "location_id"
  COSTS_AND_POLICY ||--o{{ DEMAND_DAILY : "sku_location_id"
  COSTS_AND_POLICY ||--o{{ INVENTORY_DAILY : "sku_location_id"
  COSTS_AND_POLICY ||--o{{ REPLENISHMENT_ORDERS : "sku_location_id"
  REPLENISHMENT_ORDERS ||--o{{ RECEIPTS_LOG : "po_id"
  SUPPLIERS ||--o{{ REPLENISHMENT_ORDERS : "supplier_id"
  SUPPLIERS ||--o{{ SUPPLIERS_AND_LEAD_TIMES : "supplier_id"
  COSTS_AND_POLICY ||--o{{ EXCEPTIONS : "sku_location_id"
  BOM_LINES }}o--|| MATERIAL_MASTER : "component_id"
  PRODUCT_VOLUME_DAILY }}o--|| SITES_AND_LOCATIONS : "location_id"
  DRILLING_PROGRAMME }}o--|| BOM_LINES : "BOM-WELL"
  DEMAND_DAILY ||--|| INVENTORY_DAILY : "date + sku_location_id"
  FACT_SKU_LOCATION_DAY ||--|| DEMAND_DAILY : "same grain"
  DIM_CALENDAR ||--o{{ FACT_SKU_LOCATION_DAY : "date"
```
Grains: demand_daily, inventory_daily and fact_sku_location_day = date x SKU-location (19,710 rows). replenishment_orders = one row per PO. receipts_log = one row per delivery. exceptions = one row per event or stockout episode.
""")
prompt = open(f"{DOC}master_prompt_OGDCL.txt", encoding="utf-8").read() if os.path.exists(f"{DOC}master_prompt_OGDCL.txt") else ""
open(f"{BASE}/README.md", "w", encoding="utf-8").write(f"""# OGDCL crude oil: synthetic inventory dataset (MGT-353 Milestone 2)

**{LABEL}**

Built on the approved BOM v1.0 in `00_BOM/` (BOM-OP per 1,000 bbl net crude, BOM-WELL per development well). Demand for the 16 stocked materials is the BOM usage times
daily net crude volume (from the Milestone 1 weekly series) and the drilling programme. 27 SKU-locations x 730 days (1 Jul 2024 to 30 Jun 2026) = 19,710 daily rows.

## Run
```
pip install -r requirements.txt
python generate_dataset.py     # writes data/*.csv  (seed 42)
python build_docs.py           # writes docs/
python validate_dataset.py     # writes docs/validation_report.csv and docs/data_profile.csv
python build_analysis_xlsx.py    # builds OGDCL_M2_Inventory_Analysis.xlsx (needs scipy, openpyxl); open it in Excel to recalculate
python package_zip.py          # makes the ZIP
```
## Tables (grain)
demand_daily, inventory_daily, fact_sku_location_day (date x SKU-location); replenishment_orders (PO); receipts_log (delivery); costs_and_policy (SKU-location);
suppliers, suppliers_and_lead_times (supplier x material); exceptions (event); product_volume_daily (date x field); drilling_programme (well); product_and_bom; sites_and_locations; dim_calendar.

## Excel Power Query (Step 1 of the brief)
1. Data > Get Data > From File > From Folder, point to `data/`, or From Text/CSV for each file.
2. Set types: dates as Date, quantities as Decimal Number, PKR as Fixed Decimal, IDs as Text. Keep blanks in the order receipt dates (open orders are deliberate).
3. Load to the Data Model. Relationships: costs_and_policy[sku_location_id] to demand_daily, inventory_daily, replenishment_orders, exceptions; dim_calendar[date] to fact_sku_location_day[date]; suppliers[supplier_id] to replenishment_orders; replenishment_orders[po_id] to receipts_log.
4. Use fact_sku_location_day for dashboards; do not join orders to it directly (one-to-many duplicates totals).

## Limitations
Everything is synthetic or assumed except the facts in `docs/evidence_pack.csv`. Stock levels cover only the crude-attributable materials at three assumed stores (the company's reported stores and spares are far larger). Demand is exogenous: shortages do not delay wells.
Uncertainty, provenance and validation are in `docs/`. This is a teaching model, not a claim about OGDCL's records.
""")
print("docs built:", len(rows), "dictionary rows")

02 - Inventory: inventory management and analytics excercises

BOM Data:

# Illustrative bill of materials for academic analysis, calibrated to OGDCL's disclosed sector and scale, not OGDCL's actual engineering, procurement or supplier data.

BOM v1.0 for OGDCL crude oil (MGT-353 Portfolio Milestone 2, BOM stage). Two BOMs in one package, one material master:
- BOM-OP: operating inputs per 1,000 bbl net saleable crude (opex, driven by barrels).
- BOM-WELL: materials for one 3,200 m development well (capex, driven by the drilling programme).

Field definitions: gross_usage = quantity_per_parent / (1 - scrap%); net_requirement = gross_usage x conversion_factor, in stock UoM,
before netting stock on hand. line_cost_PKR = net_requirement x unit_cost_PKR. low_base_high_range is unit cost (PKR per stock UoM);
qty_range_low_base_high is usage. Provenance: REAL = cited in OGDC Annual Report 2026 (PDF page numbers); ASSUMED = student teaching assumption.
Reproduce: python generate_bom_v1.py (no random draws at this stage; seed 42 is set). Status: for student review, not a company specification.

Inventory Data:

# OGDCL crude oil: synthetic inventory dataset (MGT-353 Milestone 2)

**Illustrative model built from public information and synthetic data. Not company internal data.**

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

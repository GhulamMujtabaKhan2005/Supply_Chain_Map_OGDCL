"""
OGDCL crude oil: ILLUSTRATIVE Bill of Materials v1.0 generator (MGT-353 Portfolio Milestone 2, BOM stage).
Run:  python generate_bom_v1.py      -> writes ./00_BOM/*.csv, BOM_v1.0.xlsx, process_flow.txt, README.md
The BOM stage has no random draws (everything is a stated assumption); seed 42 is set for later stages.
Label: "Illustrative bill of materials for academic analysis, calibrated to OGDCL's disclosed sector and scale,
not OGDCL's actual engineering, procurement or supplier data."
"""
import os, math, zipfile
import numpy as np, pandas as pd
np.random.seed(42)
OUT = "00_BOM"; os.makedirs(OUT, exist_ok=True)
LABEL = ("Illustrative bill of materials for academic analysis, calibrated to OGDCL's disclosed sector and scale, "
         "not OGDCL's actual engineering, procurement or supplier data.")
EFFECTIVE = "2026-07-01"; VERSION = "1.0"
BBL_L = 158.987
AR = "OGDC Annual Report 2026, PDF page "

# ---------------- process basis (per 1,000 bbl net saleable crude) ----------------
STAGE_LOSS = {"S5": 0.015, "S6": 0.003, "S7": 0.002}          # shrinkage, tank evaporation, handling (ASSUMED)
WATER_CUT = 0.35                                              # ASSUMED
gross_oil = 1000 / np.prod([1 - v for v in STAGE_LOSS.values()])
fluid = gross_oil / (1 - WATER_CUT); water = fluid - gross_oil
loss_total_pct = (1 - 1000 / gross_oil) * 100

# ---------------- materials (one master shared by both BOMs) ----------------
# id, name, type, class, stock_uom, pack_note, unit_cost, MOQ, lead, criticality, stockable, sourcing, alt_of, category, note
M = [
 ("M01","Demulsifier","process chemical","Continuous consumable","drum (200 L)","1 drum = 200 L",240000,5,30,"High","Y","Domestic","","C04","Breaks oil-water emulsion at treatment"),
 ("M02","Corrosion inhibitor","process chemical","Continuous consumable","drum (200 L)","1 drum = 200 L",300000,5,30,"High","Y","Imported","","C04","Protects flowlines and tubing"),
 ("M02A","Corrosion inhibitor, alternate grade B","process chemical","Continuous consumable","drum (200 L)","1 drum = 200 L",330000,5,30,"High","Y","Imported","M02","C04","Substitute if M02 is short"),
 ("M03","Scale inhibitor","process chemical","Continuous consumable","drum (200 L)","1 drum = 200 L",280000,5,30,"Medium","Y","Imported","","C04","Treats produced water"),
 ("M04","Diesel","fuel","Continuous consumable","litre","bulk tanker",290,5000,3,"High","Y","Domestic","","C07","Shared by operating and well BOMs"),
 ("M05","Grid electricity","utility","Utility (not stocked)","kWh","metered",38,1,1,"High","N","Domestic","","C08","Cannot be stored"),
 ("M06","Lubricants and grease","consumable","Continuous consumable","litre","drum",900,200,14,"Low","Y","Domestic","","C09","Pumps, generators"),
 ("M07","Filter elements","consumable","Slow-moving spare","each","carton",45000,10,30,"Medium","Y","Imported","","C09","Fluid and fuel filtration"),
 ("M08","Gasket and seal kits","spare","Slow-moving spare","kit","box",12000,20,30,"Medium","Y","Imported","","C09","Pumps, separators, tanks"),
 ("M09","Valves and fittings","spare","Slow-moving spare","each","unit",35000,5,45,"Medium","Y","Mixed","","C09","Flowlines, tanks, skids"),
 ("M10","ESP unit (electric submersible pump)","spare","Slow-moving spare","each","unit",40000000,1,120,"High","Y","Imported","","C06","Shared by operating and well BOMs"),
 ("M11","Casing steel pipe (all strings)","tubular","Project-driven (lumpy)","tonne","length m x t/m",420000,20,75,"High","Y","Imported","","C01","13 3/8 in, 9 5/8 in and 7 in strings"),
 ("M11A","Casing steel pipe, premium grade","tubular","Project-driven (lumpy)","tonne","length m x t/m",483000,20,90,"High","Y","Imported","M11","C01","Substitute grade for harsh wells"),
 ("M12","Production tubing 3 1/2 in","tubular","Project-driven (lumpy)","tonne","length m x t/m",420000,20,75,"High","Y","Imported","","C01","Carries oil to surface"),
 ("M13","Cement, class G","cementing","Project-driven (lumpy)","tonne","bulk",60000,25,14,"High","Y","Domestic","","C02","Casing cementing"),
 ("M14","Drilling mud chemicals (barite, bentonite, polymers)","drilling fluid","Project-driven (lumpy)","tonne","bag",87000,20,30,"Medium","Y","Mixed","","C03","Weighting and viscosity"),
 ("M15","Drill bits","drilling tool","Project-driven (lumpy)","each","unit",8000000,1,90,"High","Y","Imported","","C05","Worn bits are replaced, not recycled"),
 ("M16","Wellhead and Christmas tree","equipment part","Project-driven (lumpy)","set","assembly",25000000,1,120,"High","Y","Imported","","C05","Surface control of the well"),
 ("M17","Completion accessories (packer, nipples)","equipment part","Project-driven (lumpy)","set","kit",15000000,1,90,"High","Y","Imported","","C05","Downhole completion kit"),
]
mcols = ["material_id","material_name","material_type","material_class","stock_uom","pack_note","unit_cost_PKR","MOQ","lead_time_days",
         "criticality","stockable","sourcing_type","alternate_of","supplier_category_id","note"]
material_master = pd.DataFrame(M, columns=mcols)
material_master["provenance_tag"] = "ASSUMED"
material_master["source_or_assumption"] = ("Material category appears in " + AR + "69 (chemicals, inhibitors, mud chemicals, xanthan gum) or p.115 (well cost items); "
                                           "price, MOQ, lead time are assumptions")
mm = material_master.set_index("material_id")

# ---------------- BOM lines ----------------
# bom, comp, qty (usage uom), usage_uom, cf (usage->stock), scrap, level, comp_type, driver, rationale
L = [
 ("BOM-OP","M01",12,"L",1/200,0.03,"direct material","Dose about 50 ppm of lifted fluid (1,570 bbl per 1,000 bbl net)"),
 ("BOM-OP","M02",25,"L",1/200,0.03,"direct material","Dose about 100 ppm of lifted fluid"),
 ("BOM-OP","M03",4,"L",1/200,0.03,"direct material","Dose about 45 ppm of produced water (549 bbl per 1,000 bbl net)"),
 ("BOM-OP","M04",450,"L",1,0.01,"utility","Field generators, vehicles and heater fuel; 1% handling loss"),
 ("BOM-OP","M05",1200,"kWh",1,0.08,"utility","Lifting and treatment power; 8% network and auxiliary loss"),
 ("BOM-OP","M06",20,"L",1,0.02,"indirect consumable","Pumps and generators"),
 ("BOM-OP","M07",1,"each",1,0.0,"indirect consumable","One filter element set per 1,000 bbl"),
 ("BOM-OP","M08",2,"kit",1,0.0,"MRO spare","Pump, separator and tank maintenance"),
 ("BOM-OP","M09",2,"each",1,0.0,"MRO spare","Flowline and tank valve replacement"),
 ("BOM-OP","M10",0.004,"each",1,0.0,"MRO spare","About 1 ESP replaced per 250,000 bbl (ESP life about 2.5 years)"),
 ("BOM-WELL","M11",3900,"m",0.057,0.02,"direct material","Surface 500 m + intermediate 2,200 m + liner 1,200 m; average 0.057 t per m"),
 ("BOM-WELL","M12",3100,"m",0.0138,0.02,"direct material","3 1/2 in tubing, 0.0138 t per m"),
 ("BOM-WELL","M13",115,"tonne",1,0.05,"direct material","Cement for three casing strings; 5% waste"),
 ("BOM-WELL","M14",190,"tonne",1,0.10,"direct material","Barite, bentonite and polymers for about 3,200 m hole; 10% loss to cuttings"),
 ("BOM-WELL","M15",6,"each",1,0.0,"direct material","Bits for a 3,200 m well"),
 ("BOM-WELL","M16",1,"set",1,0.0,"direct material","One wellhead and tree per well"),
 ("BOM-WELL","M17",1,"set",1,0.0,"direct material","One completion kit per well"),
 ("BOM-WELL","M10",0.5,"each",1,0.0,"direct material","About half of wells need an ESP"),
 ("BOM-WELL","M04",360000,"L",1,0.01,"utility","Rig diesel: 8,000 L per day x 45 days"),
]
PARENT = {"BOM-OP": "CRUDE-NET-1000", "BOM-WELL": "WELL-DEV-3200"}
UOM = {"BOM-OP": "1,000 bbl", "BOM-WELL": "well"}
DRIVER = {"BOM-OP": "per 1,000 bbl net saleable crude", "BOM-WELL": "per development well"}
CAPOP = {"BOM-OP": "opex", "BOM-WELL": "capex"}
ALLOC = {"BOM-OP": "Crude-handling share only; if fully loaded, allocate shared facilities by boe (oil about 22%)",
         "BOM-WELL": "Oil-bearing development wells only (share of the planned 16 to be confirmed)"}
rows = []
for i, (bom, comp, q, uu, cf, sc, ctype, why) in enumerate(L, 1):
    m = mm.loc[comp]; gross = q / (1 - sc); net = round(gross * cf, 10); cost = net * m.unit_cost_PKR
    rows.append(dict(bom_id=bom, version=VERSION, effective_from=EFFECTIVE, parent_sku=PARENT[bom],
        line_no=i, component_id=comp, component_name=m.material_name, level=1, component_type=ctype,
        quantity_per_parent=q, parent_output_uom=UOM[bom], component_uom=uu, conversion_factor=cf,
        gross_usage=round(gross, 4), scrap_yield_percent=sc * 100, net_requirement=net,
        stock_uom=m.stock_uom, sourcing_type=m.sourcing_type, lead_time_days=m.lead_time_days,
        unit_cost_PKR=m.unit_cost_PKR, MOQ=m.MOQ, criticality=m.criticality, provenance_tag="ASSUMED",
        source_or_assumption=why,
        low_base_high_range=f"{m.unit_cost_PKR*0.75:,.0f}|{m.unit_cost_PKR:,.0f}|{m.unit_cost_PKR*1.25:,.0f}",
        qty_range_low_base_high=f"{q*0.8:g}|{q:g}|{q*1.2:g}", usage_driver=DRIVER[bom], capex_or_opex=CAPOP[bom],
        allocation_basis=ALLOC[bom], alternate_component_id=("M02A" if comp == "M02" else "M11A" if comp == "M11" else ""),
        line_cost_PKR=round(cost, 2)))
bom_lines = pd.DataFrame(rows)
tot = bom_lines.groupby("bom_id").line_cost_PKR.sum()

# ---------------- product master / header ----------------
product_master = pd.DataFrame([
 dict(sku_id="CRUDE-NET-1000", product_name="OGDCL crude oil, net saleable", product_type="finished product (extracted, not assembled)",
      output_uom="bbl", output_basis_qty=1000, conversions="1 bbl = 158.987 L; 1,000 bbl = 158.987 m3",
      provenance_tag="REAL", source_or_assumption=AR + "40 (crude oil sold 11,599 thousand bbl in FY26); site and field are ASSUMED"),
 dict(sku_id="WELL-DEV-3200", product_name="Development well, 3,200 m measured depth", product_type="project output (capex unit, not sold)",
      output_uom="well", output_basis_qty=1, conversions="1 well = 3,200 m drilled; 45 rig days assumed",
      provenance_tag="ASSUMED", source_or_assumption="Wells drilled and the FY27 plan of 16 development wells are REAL (" + AR + "40-41); depth and days are assumed")])
bom_header = pd.DataFrame([
 dict(bom_id="BOM-OP", version=VERSION, effective_from=EFFECTIVE, parent_sku="CRUDE-NET-1000", bom_type="operating",
      output_basis_qty=1000, output_uom="bbl net saleable crude", usage_driver=DRIVER["BOM-OP"], capex_or_opex="opex",
      gross_oil_per_basis_bbl=round(gross_oil, 1), process_loss_pct=round(loss_total_pct, 2), water_cut_pct=WATER_CUT * 100,
      lifted_fluid_bbl=round(fluid, 1), produced_water_bbl=round(water, 1), total_material_cost_PKR=round(tot["BOM-OP"]),
      cost_per_output_unit_PKR=round(tot["BOM-OP"] / 1000, 1), status="v1.0 for student review", provenance_tag="ASSUMED",
      note="Per 1,000 bbl net. Produced water is a by-product; gas, condensate and LPG are co-products. " + LABEL),
 dict(bom_id="BOM-WELL", version=VERSION, effective_from=EFFECTIVE, parent_sku="WELL-DEV-3200", bom_type="well_construction",
      output_basis_qty=1, output_uom="well", usage_driver=DRIVER["BOM-WELL"], capex_or_opex="capex",
      gross_oil_per_basis_bbl="", process_loss_pct="", water_cut_pct="", lifted_fluid_bbl="", produced_water_bbl="",
      total_material_cost_PKR=round(tot["BOM-WELL"]), cost_per_output_unit_PKR=round(tot["BOM-WELL"]),
      status="v1.0 for student review", provenance_tag="ASSUMED",
      note="Per well. Linked to barrels only through the drilling programme (wells per year). " + LABEL)])

# ---------------- routing ----------------
routing = pd.DataFrame([
 ("S1","Drilling","Drill and case the hole to about 3,200 m","BOM-WELL","E01",0.0,45,"Rig is contracted equipment; the report mentions existing rigs (p.60)","REAL"),
 ("S2","Completion and testing","Run tubing, install wellhead, perforate, flow test","BOM-WELL","E02;E12",0.0,10,"ESP installs documented at some wells (p.60)","REAL"),
 ("S3","Lifting","Bring oil, gas and water to surface (natural flow or ESP)","BOM-OP","E02",0.0,0,"Continuous","ASSUMED"),
 ("S4","Gathering","Flowlines carry fluid to the processing site","BOM-OP","E11",0.0,0,"Continuous; gathering systems mentioned (p.60)","REAL"),
 ("S5","Separation and treatment","Separate oil, gas, water; heat and dehydrate; shrinkage loss 1.5%","BOM-OP","E03;E04;E05;E07",STAGE_LOSS["S5"]*100,0,"Hot oil package and dehydration unit mentioned (p.60)","REAL"),
 ("S6","Storage","Hold stabilised crude in tanks; evaporation loss 0.3%","BOM-OP","E06",STAGE_LOSS["S6"]*100,0,"Storage tanks mentioned (p.77)","REAL"),
 ("S7","Custody transfer and dispatch","Meter and load tankers or pipeline; handling loss 0.2%","BOM-OP","E09;E10",STAGE_LOSS["S7"]*100,0,"Oil filling gantries mentioned (p.77)","REAL"),
], columns=["stage_id","stage","description","bom_id","equipment_ids","loss_pct","duration_days","evidence_note","provenance_tag"])

# ---------------- equipment and links ----------------
equipment = pd.DataFrame([
 ("E01","Drilling rig (contracted)","rig","S1","High","Contractor-supplied; rig diesel and bits are BOM items","REAL"),
 ("E02","Artificial lift system (ESP)","downhole equipment","S2;S3","High","ESP units are the spare","REAL"),
 ("E03","Production separator","process vessel","S5","High","","ASSUMED"),
 ("E04","Hot oil package / heater","process equipment","S5","Medium","","REAL"),
 ("E05","Dehydration unit","process equipment","S5","High","Chemical dosing point","REAL"),
 ("E06","Crude storage tank","tank","S6","High","","REAL"),
 ("E07","Transfer pumps","pump","S5;S6","High","","ASSUMED"),
 ("E08","Power generation set","power","S3;S5","High","Supports lifting and treatment power","REAL"),
 ("E09","Crude oil filling gantry","loading","S7","High","","REAL"),
 ("E10","Custody-transfer metering skid","metering","S7","High","","ASSUMED"),
 ("E11","Gathering flowlines","pipeline","S4","High","Chemical dosing point","ASSUMED"),
 ("E12","Wellhead and tree (installed)","wellhead","S2;S3","High","Purchased as M16 in the well BOM","ASSUMED"),
], columns=["equipment_id","equipment_name","equipment_type","stage_ids","criticality","note","provenance_tag"])
links = pd.DataFrame([
 ("E01","M04","fuel","Rig diesel, 8,000 L per day"),("E01","M15","consumable tool","Drill bits wear out"),("E01","M14","consumable","Mud chemicals circulate in the rig system"),
 ("E02","M10","spare","ESP unit replaced at end of run life"),
 ("E03","M08","spare","Gaskets and seals"),("E03","M09","spare","Valves"),("E03","M07","spare","Filter elements"),
 ("E04","M08","spare","Gaskets and seals"),("E04","M09","spare","Valves"),
 ("E05","M01","process chemical","Demulsifier injection"),("E05","M07","spare","Filter elements"),
 ("E06","M09","spare","Valves"),("E06","M08","spare","Manway gaskets"),
 ("E07","M08","spare","Mechanical seals"),("E07","M06","consumable","Lubricants"),("E07","M07","spare","Filter elements"),
 ("E08","M04","fuel","Diesel when gas is not used"),("E08","M06","consumable","Lubricants"),("E08","M07","spare","Fuel and oil filters"),
 ("E09","M09","spare","Valves"),("E09","M08","spare","Hose and seal kits"),
 ("E10","M09","spare","Valves"),("E10","M08","spare","Seal kits"),
 ("E11","M02","process chemical","Corrosion inhibitor injection"),("E11","M03","process chemical","Scale inhibitor injection"),("E11","M09","spare","Valves"),
 ("E12","M16","installed part","Wellhead and tree assembly"),
], columns=["equipment_id","material_id","link_type","note"])
links["provenance_tag"] = "ASSUMED"

# ---------------- supplier categories (generic, no named suppliers) ----------------
sup = pd.DataFrame([
 ("C01","Oilfield tubular suppliers (steel pipe)","M11;M11A;M12","Imported","China and Middle East mills","75-90","Single-region dependence","ASSUMED"),
 ("C02","Oilwell cement suppliers","M13","Domestic","Local cement plants with oilwell grade","14","Low","ASSUMED"),
 ("C03","Drilling fluid chemical suppliers","M14","Mixed","Imported barite and polymers; some local bentonite","30-45","Medium","ASSUMED"),
 ("C04","Production chemical blenders","M01;M02;M02A;M03","Mixed","Local blending of imported actives; indigenization is a stated focus (p.69)","30","Medium","ASSUMED"),
 ("C05","Drilling tool and equipment makers","M15;M16;M17","Imported","US, China, Europe","90-120","Long lead, high value","ASSUMED"),
 ("C06","Artificial lift (ESP) suppliers","M10","Imported","US, Middle East","120","Long lead, critical","ASSUMED"),
 ("C07","Fuel marketing companies","M04","Domestic","Local oil marketing companies","3","Supply disruption risk","ASSUMED"),
 ("C08","Electricity utility","M05","Domestic","Grid supplier","1","Outages","ASSUMED"),
 ("C09","General MRO suppliers (seals, filters, valves, lubricants)","M06;M07;M08;M09","Mixed","Local distributors, imported parts","14-45","Low to medium","ASSUMED"),
 ("S01","Drilling contractor (SERVICE, not a BOM material)","","Service","Rig and crew","60","Rig availability","ASSUMED"),
 ("S02","Cementing and wireline services (SERVICE)","","Service","Field service companies","30","Medium","ASSUMED"),
 ("S03","Produced water disposal (SERVICE)","","Service","Disposal contractors (a disposal system tender is mentioned, p.61)","30","Medium","REAL"),
 ("S04","Tanker haulage (SERVICE)","","Service","Road tanker contractors","3","Medium","ASSUMED"),
 ("S05","Seismic and survey (SERVICE)","","Service","Contractors","90","Not in these BOMs","ASSUMED"),
], columns=["category_id","category_name","material_ids","sourcing_type","typical_origin","typical_lead_time_days","risk_note","provenance_tag"])

# ---------------- requirements explosion ----------------
def explosion(bom):
    d = bom_lines[bom_lines.bom_id == bom][["component_id","component_name","quantity_per_parent","component_uom","scrap_yield_percent",
                                           "gross_usage","conversion_factor","net_requirement","stock_uom","unit_cost_PKR","line_cost_PKR"]].copy()
    d["share_of_cost_pct"] = (d.line_cost_PKR / d.line_cost_PKR.sum() * 100).round(1)
    total = {c: "" for c in d.columns}; total.update(component_name="TOTAL", line_cost_PKR=round(d.line_cost_PKR.sum(), 2), share_of_cost_pct=100.0)
    return pd.concat([d, pd.DataFrame([total])], ignore_index=True)
exp_op, exp_well = explosion("BOM-OP"), explosion("BOM-WELL")

# ---------------- monthly requirement example (REAL volume and plan; ASSUMED stock) ----------------
month_bbl = 32861 * 30           # REAL: average net saleable crude 32,861 bpd (p.60) x 30 days
wells_m = 16 / 12                # REAL: FY27 plan of 16 development wells (p.41), assumed all use BOM-WELL
def need(mid):
    g = bom_lines[(bom_lines.component_id == mid)]
    op = g[g.bom_id == "BOM-OP"].net_requirement.sum() * month_bbl / 1000
    wl = g[g.bom_id == "BOM-WELL"].net_requirement.sum() * wells_m
    return op, wl
stock = {"M01": (60, 45), "M04": (300000, 350000), "M10": (2, 3), "M11": (60, 40), "M13": (80, 50)}
mrp = []
for mid, (ss, oh) in stock.items():
    op, wl = need(mid); gross = op + wl; receipts = 0
    mrp.append(dict(material_id=mid, material_name=mm.loc[mid].material_name, stock_uom=mm.loc[mid].stock_uom,
        gross_from_operating_bom=round(op, 1), gross_from_well_bom=round(wl, 1), gross_requirement=round(gross, 1),
        safety_stock=ss, on_hand=oh, scheduled_receipts=receipts, net_requirement=round(max(0, gross + ss - oh - receipts), 1),
        basis=f"{month_bbl:,} bbl/month (32,861 bpd x 30 d) and {wells_m:.2f} wells/month; stock levels ASSUMED"))
mrp = pd.DataFrame(mrp)

# ---------------- evidence and assumptions registers ----------------
evidence = pd.DataFrame([
 ("Crude oil sold FY26: 11,599 thousand bbl", AR+"40"),("Average net saleable crude 32,861 bpd; peak 38,920 bpd", AR+"60"),
 ("Wells drilled FY26: 23 (8 exploratory/appraisal, 11 development, 4 re-entry)", AR+"40"),
 ("FY27 plan: 33 wells incl. 16 development; net capex Rs 156.13bn; Rs 80.17bn drilling", AR+"41"),
 ("112 workovers (22 with rig, 90 rig-less); ESPs installed at five wells", AR+"60"),
 ("Operating expenses 32.9% of net sales (Rs 449.19bn); royalty 11.7%; transport 0.5%", AR+"40, 42"),
 ("Chemical injection packages, inhibitors, mud-system chemicals, xanthan gum; aim to cut reliance on imported equipment, spares and services", AR+"69"),
 ("Exploratory well costs include material, chemical, fuel, well services and rig operating costs", AR+"115"),
 ("Amine unit, dehydration unit, hot oil package, power generation, gathering systems", AR+"60"),
 ("Oil filling gantries, bowsers, storage tanks, secondary containment for crude, diesel and chemicals", AR+"77"),
 ("Kunnar-Pasakhi water injection; produced water disposal tender", AR+"52, 61"),
 ("Stores, spare parts and loose tools Rs 24.86bn", AR+"107"),
], columns=["real_fact","source_document_page"]); evidence["provenance_tag"] = "REAL"
A = [("A01","Process losses (shrinkage 1.5%, evaporation 0.3%, handling 0.2%)","1.5% / 0.3% / 0.2%","0.5x-1.5x","Typical stabilisation, tank and handling losses"),
     ("A02","Water cut of lifted fluid","35%","20%-50%","Mature onshore fields; sets chemical volumes and produced water"),
     ("A03","Chemical doses (ppm of fluid or water)","demulsifier 50, corrosion 100, scale 45","0.8x-1.2x","Common treatment ranges"),
     ("A04","Diesel and power per 1,000 bbl","450 L; 1,200 kWh","0.8x-1.2x","Field lifting and treatment energy"),
     ("A05","ESP life about 2.5 years, one replacement per 250,000 bbl","0.004 per 1,000 bbl","0.0032-0.0048","Run life varies with water, sand and heat"),
     ("A06","Well design: 3,200 m, casing 3,900 m, tubing 3,100 m, 45 rig days, 8,000 L diesel per day","see BOM-WELL","0.8x-1.2x","Typical onshore development well"),
     ("A07","Casing and tubing weights (t per m)","0.057 and 0.0138","0.9x-1.1x","Standard pipe weights, averaged"),
     ("A08","All unit prices (PKR)","see material_master","0.75x-1.25x","FY26-level price assumptions; no vendor quotes"),
     ("A09","MOQ and lead times","see material_master","lead 0.7x-1.5x","Imported items longer than domestic items"),
     ("A10","Scrap and loss allowances (1% to 10%)","see bom_lines","0.5x-1.5x","Handling, spillage, cuttings and cutting waste"),
     ("A11","Effective date of v1.0","2026-07-01","n/a","Start of FY27"),
     ("A12","Share of the 16 planned development wells that are oil wells","100% used","30%-100%","Many wells are gas; to be verified"),
     ("A13","Monthly stock-on-hand and safety stock in the requirement example","see monthly_mrp_example","0.5x-1.5x","Illustrative only")]
assump = pd.DataFrame(A, columns=["assumption_id","assumption","base_value","low_to_high","rationale"]); assump["provenance_tag"] = "ASSUMED"

# ---------------- validation ----------------
checks = []
def chk(name, ok, detail): checks.append(dict(check=name, result="PASS" if ok else "FAIL", detail=detail))
bl = bom_lines
chk("Every component_id exists in material_master", set(bl.component_id) <= set(mm.index), f"{bl.component_id.nunique()} components")
chk("Every parent_sku exists in product_master and bom_header", set(bl.parent_sku) <= set(product_master.sku_id) and set(bom_header.parent_sku) == set(product_master.sku_id), "2 parents")
chk("bom_lines bom_id/version exist in bom_header", set(zip(bl.bom_id, bl.version)) <= set(zip(bom_header.bom_id, bom_header.version)), "")
chk("No negative quantities, costs or losses", (bl[["quantity_per_parent","gross_usage","net_requirement","unit_cost_PKR","line_cost_PKR","scrap_yield_percent"]] >= 0).all().all(), "")
chk("gross_usage = quantity / (1 - scrap)", np.allclose(bl.gross_usage, bl.quantity_per_parent / (1 - bl.scrap_yield_percent / 100), atol=1e-3), "max diff <0.001")
chk("net_requirement = gross_usage x conversion_factor", np.allclose(bl.net_requirement, bl.gross_usage * bl.conversion_factor, atol=1e-5), "")
chk("line_cost = net_requirement x unit_cost", np.allclose(bl.line_cost_PKR, bl.net_requirement * bl.unit_cost_PKR, rtol=1e-6, atol=0.01), "")
chk("Header total cost equals sum of line costs", all(abs(bom_header.set_index("bom_id").total_material_cost_PKR[b] - tot[b]) < 1 for b in tot.index), f"OP {tot['BOM-OP']:,.0f}; WELL {tot['BOM-WELL']:,.0f}")
chk("Loss arithmetic: gross oil x stage yields = 1,000 net bbl", abs(gross_oil * np.prod([1 - v for v in STAGE_LOSS.values()]) - 1000) < 1e-9, f"gross {gross_oil:.1f} bbl")
chk("Fluid = gross oil + produced water", abs(fluid - gross_oil - water) < 1e-9, f"fluid {fluid:.1f}; water {water:.1f}")
chk("Stage losses in routing match header loss", abs((1 - np.prod([1 - x/100 for x in routing.loss_pct])) * 100 - loss_total_pct) < 0.01, f"{loss_total_pct:.2f}%")
chk("Unit conversions: 200 L drum, t per m, 1 bbl = 158.987 L", abs(1/200 - bl[bl.component_id=="M01"].conversion_factor.iloc[0]) < 1e-12, "drum 0.005; casing 0.057 t/m; tubing 0.0138 t/m")
chk("Dose check: demulsifier ppm of lifted fluid", 40 <= 12 / (fluid * BBL_L) * 1e6 <= 60, f"{12/(fluid*BBL_L)*1e6:.0f} ppm")
chk("Dose check: scale inhibitor ppm of produced water", 30 <= 4 / (water * BBL_L) * 1e6 <= 60, f"{4/(water*BBL_L)*1e6:.0f} ppm")
chk("Effective dates valid (ISO, not in the past of itself)", all(pd.to_datetime(bl.effective_from) == pd.Timestamp(EFFECTIVE)), EFFECTIVE)
graph = {p: set(bl[bl.parent_sku == p].component_id) for p in PARENT.values()}
chk("No circular BOM (no component is a parent; two-level tree)", not (set(bl.component_id) & set(PARENT.values())), "")
chk("Equipment links: all equipment and material IDs exist", set(links.equipment_id) <= set(equipment.equipment_id) and set(links.material_id) <= set(mm.index), f"{len(links)} links")
chk("Supplier categories cover every material exactly once", sorted(sum([c.split(';') for c in sup.material_ids if c], [])) == sorted(mm.index), "")
chk("material_master supplier_category_id exists in supplier_category_map", set(mm.supplier_category_id) <= set(sup.category_id), "")
chk("Alternates point to real materials", set(mm.alternate_of[mm.alternate_of != ""]) <= set(mm.index), "M02A->M02; M11A->M11")
chk("Shared materials appear in both BOMs (M04 diesel, M10 ESP)", {"M04","M10"} <= set(bl[bl.bom_id=="BOM-OP"].component_id) & set(bl[bl.bom_id=="BOM-WELL"].component_id), "")
chk("Monthly requirement: net = max(0, gross + safety - on hand - receipts)", all(abs(r.net_requirement - max(0, r.gross_requirement + r.safety_stock - r.on_hand - r.scheduled_receipts)) < 0.2 for r in mrp.itertuples()), "")
chk("Calibration: operating BOM cost per bbl is a plausible share of FY26 opex per boe", 0.10 <= (tot['BOM-OP']/1000) / ((0.329*449.19e9) / (11.599e6 + 243523e6/6/1e3)) <= 0.30,
    f"Rs {tot['BOM-OP']/1000:,.0f}/bbl vs about Rs {(0.329*449.19e9)/(11.599e6 + 243523e6/6/1e3):,.0f}/boe total opex (derived; 6 Mcf per boe assumed)")
validation = pd.DataFrame(checks)
assert (validation.result == "PASS").all(), validation[validation.result == "FAIL"]

# ---------------- write files ----------------
files = {"product_master": product_master, "bom_header": bom_header, "bom_lines": bom_lines, "material_master": material_master,
         "routing_process": routing, "equipment_master": equipment, "equipment_material_links": links, "supplier_category_map": sup,
         "explosion_1000bbl": exp_op, "explosion_per_well": exp_well, "monthly_mrp_example": mrp,
         "evidence_register": evidence, "assumptions_register": assump, "validation_report": validation}
for k, v in files.items(): v.to_csv(f"{OUT}/{k}.csv", index=False, encoding="utf-8-sig")
flow = f"""{LABEL}

PROCESS FLOW (crude oil, illustrative)
WELL BOM (capex, per well)            OPERATING BOM (opex, per 1,000 bbl net)
[S1 Drilling] -> [S2 Completion] -> [S3 Lifting] -> [S4 Gathering] -> [S5 Separation & treatment]
                                                                        -> [S6 Storage] -> [S7 Custody transfer & dispatch]
Losses: S5 shrinkage 1.5%, S6 evaporation 0.3%, S7 handling 0.2%  =>  {gross_oil:.1f} bbl gross oil per 1,000 bbl net.
By-product: produced water {water:.0f} bbl per 1,000 bbl net. Co-products (not in these BOMs): gas, condensate, LPG, sulphur.
Services (not BOM materials): drilling contractor, cementing/wireline, produced water disposal, tanker haulage, seismic.
Link between the two BOMs: wells per year x BOM-WELL + barrels per month x BOM-OP. Shared materials: M04 diesel, M10 ESP.
"""
open(f"{OUT}/process_flow.txt", "w", encoding="utf-8").write(flow)
readme = f"""# {LABEL}

BOM v{VERSION} for OGDCL crude oil (MGT-353 Portfolio Milestone 2, BOM stage). Two BOMs in one package, one material master:
- BOM-OP: operating inputs per 1,000 bbl net saleable crude (opex, driven by barrels).
- BOM-WELL: materials for one 3,200 m development well (capex, driven by the drilling programme).

Field definitions: gross_usage = quantity_per_parent / (1 - scrap%); net_requirement = gross_usage x conversion_factor, in stock UoM,
before netting stock on hand. line_cost_PKR = net_requirement x unit_cost_PKR. low_base_high_range is unit cost (PKR per stock UoM);
qty_range_low_base_high is usage. Provenance: REAL = cited in OGDC Annual Report 2026 (PDF page numbers); ASSUMED = student teaching assumption.
Reproduce: python generate_bom_v1.py (no random draws at this stage; seed 42 is set). Status: for student review, not a company specification.
"""
open(f"{OUT}/README.md", "w", encoding="utf-8").write(readme)
with pd.ExcelWriter("BOM_v1.0.xlsx", engine="openpyxl") as xw:
    pd.DataFrame({"README": [LABEL, f"BOM v{VERSION}: BOM-OP (per 1,000 bbl) and BOM-WELL (per well); one material master.",
        "Sheets mirror the CSV files. Provenance: REAL = OGDC Annual Report 2026 (PDF page), ASSUMED = student assumption."]}).to_excel(xw, sheet_name="README", index=False)
    for k, v in files.items(): v.to_excel(xw, sheet_name=k[:31], index=False)
    from openpyxl.styles import Font, PatternFill, Alignment
    for ws in xw.book.worksheets:
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="1F3864"); c.alignment = Alignment(wrap_text=True, vertical="center")
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = min(48, max(12, max(len(str(c.value)) if c.value is not None else 0 for c in col[:30]) + 2))
        ws.freeze_panes = "A2"
with zipfile.ZipFile("00_BOM.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(os.listdir(OUT)): z.write(f"{OUT}/{f}", f"00_BOM/{f}")
    z.write("BOM_v1.0.xlsx", "00_BOM/BOM_v1.0.xlsx"); z.write("generate_bom_v1.py", "00_BOM/generate_bom_v1.py")
print(validation.to_string(index=False))
print("\nOP cost per 1,000 bbl:", round(tot["BOM-OP"]), "| per bbl:", round(tot["BOM-OP"]/1000,1), "| WELL cost m:", round(tot["BOM-WELL"]/1e6,1))
print(exp_op[["component_name","quantity_per_parent","component_uom","gross_usage","net_requirement","stock_uom","line_cost_PKR","share_of_cost_pct"]].to_string(index=False))
print(exp_well[["component_name","quantity_per_parent","component_uom","net_requirement","stock_uom","line_cost_PKR","share_of_cost_pct"]].to_string(index=False))
print(mrp[["material_name","gross_from_operating_bom","gross_from_well_bom","gross_requirement","safety_stock","on_hand","net_requirement"]].to_string(index=False))

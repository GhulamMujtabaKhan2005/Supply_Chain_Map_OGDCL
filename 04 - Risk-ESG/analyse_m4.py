"""Milestone 4 analytics (Steps 3 to 8): supplier scorecards and segmentation, concentration, savings and leakage, cycle times, working capital, improved sourcing decision (PuLP), scenarios and sensitivity.
Run after generate_m4_data.py. Outputs docs/an_*.csv. Seed 42 (no random draws)."""
import os, json, numpy as np, pandas as pd, pulp
BASE = os.path.dirname(os.path.abspath(__file__)); D = f"{BASE}/data/"; DOC = f"{BASE}/docs/"; os.makedirs(DOC, exist_ok=True)
rd = lambda n: pd.read_csv(D + n + ".csv")
f = rd("p2p_po_line_fact"); sm = rd("supplier_master").set_index("supplier_id"); ncr = rd("ncr_cases"); gl = rd("grn_lines"); qi = rd("quality_inspections"); ih = rd("invoice_headers"); il = rd("invoice_lines"); tw = rd("three_way_match_exceptions"); mm = rd("materials_machines").set_index("item_id")
for c in ("po_issue_date", "pr_date", "first_grn_date", "promised_date", "required_by_date"): f[c] = pd.to_datetime(f[c])
T1 = pd.Timestamp("2026-06-30"); f["fy"] = np.where(f.po_issue_date >= "2025-07-01", "FY26", "FY25"); F26 = f[f.fy == "FY26"].copy()
# ---------- Step 7: supplier scorecard
gx = gl.merge(rd("grn_headers")[["grn_id", "po_id"]], on="grn_id").merge(f[["po_line_id", "supplier_id"]], on="po_line_id"); insp = gx[(gx.inspection_required == 1) & (gx.pending_qty == 0)]
q = insp.groupby("supplier_id").agg(insp_recv=("received_qty", "sum"), insp_acc=("accepted_qty", "sum"), insp_rej=("rejected_qty", "sum"))
iv = il.merge(ih[["invoice_id", "supplier_id", "status"]], on="invoice_id"); iv = iv[iv.status != "duplicate - rejected"]; inv_lines = iv.groupby("supplier_id").size()
exc_n = tw[tw.exception_type != "DUPLICATE_INVOICE"].merge(ih[["invoice_id", "supplier_id"]], on="invoice_id").groupby("supplier_id").size()
rec = f[f.first_grn_date.notna()]
sc = f.groupby("supplier_id").agg(lines=("po_line_id", "count"), spend_PKR=("committed_PKR", "sum"), critical_share=("criticality", lambda s: (s == "High").mean()), ppv_PKR=("ppv_PKR", "sum"), neg_saving_PKR=("negotiated_saving_PKR", "sum"), leakage_PKR=("leakage_PKR", "sum"), disc_exp=("discount_expected_PKR", "sum"), disc_app=("discount_applied_PKR", "sum"), outstanding_PKR=("outstanding_PKR", "sum"), overdue_PKR=("overdue_PKR", "sum"))
r_ = rec.groupby("supplier_id").agg(otif=("otif_flag", "mean"), on_time=("on_time_flag", "mean"), lt_var_mean=("lead_time_variance_days", "mean"), lt_var_sd=("lead_time_variance_days", "std"), late_req=("days_late_vs_required", lambda s: s.clip(lower=0).mean()))
sc = sc.join(r_).join(q).join(sm[["supplier_name", "category_id", "origin", "currency", "risk_rating", "sole_source_capable", "default_payment_terms"]])
sc["acceptance_rate"] = (sc.insp_acc / sc.insp_recv).where(sc.insp_recv > 0); sc["defect_rate"] = (sc.insp_rej / sc.insp_recv).where(sc.insp_recv > 0)
sc["ncr_count"] = ncr.groupby("supplier_id").size().reindex(sc.index).fillna(0); sc["ncr_resolution_days"] = ncr.groupby("supplier_id").days_to_resolve.mean().reindex(sc.index); sc["ncr_response_days"] = (pd.to_datetime(ncr.supplier_response_date) - pd.to_datetime(ncr.supplier_informed_date)).dt.days.groupby(ncr.supplier_id).mean().reindex(sc.index)
sc["invoice_exceptions_per_100_lines"] = (exc_n.reindex(sc.index).fillna(0) / inv_lines.reindex(sc.index) * 100); sc["discount_capture"] = (sc.disc_app / sc.disc_exp).where(sc.disc_exp > 0)
sc["price_index"] = (f.assign(a=f.unit_price_PKR * f.ordered_qty, b=f.standard_price_PKR * f.ordered_qty).groupby("supplier_id").apply(lambda g: g.a.sum() / g.b.sum(), include_groups=False))
sc["spend_share"] = sc.spend_PKR / sc.spend_PKR.sum()
pr_ = sc.groupby("category_id").price_index.transform(lambda s: (s - s.min()) / (s.max() - s.min() + 1e-9)); sc["price_score"] = 1 - pr_.where(sc.groupby("category_id").price_index.transform("count") > 1, 0.5)
sc["quality_score"] = sc.acceptance_rate.fillna(1.0); sc["invoice_score"] = 1 - (sc.invoice_exceptions_per_100_lines / 40).clip(0, 1); sc["response_score"] = 1 - (sc.ncr_response_days.fillna(0) / 20).clip(0, 1)
sc["composite_score"] = (100 * (0.30 * sc.otif.fillna(0.7) + 0.25 * sc.quality_score + 0.20 * sc.price_score + 0.10 * sc.invoice_score + 0.15 * sc.response_score)).round(1)
hi_imp = (sc.spend_share >= 0.03) | (sc.groupby("category_id").spend_PKR.transform("max") == sc.spend_PKR); hi_risk = (sc.critical_share >= 0.5) | (sc.origin == "Import") | (sc.risk_rating == "High") | (sc.sole_source_capable == 1)
sc["segment"] = np.select([hi_imp & hi_risk, hi_imp & ~hi_risk, ~hi_imp & hi_risk], ["Strategic", "Leverage", "Bottleneck"], "Routine")
sc.round(4).reset_index().to_csv(DOC + "an_supplier_scorecard.csv", index=False)
# ---------- concentration
tot = sc.spend_PKR.sum(); top5 = sc.spend_PKR.nlargest(5).sum() / tot; hhi = float(((sc.spend_PKR / tot) ** 2).sum() * 10000)
cc = sc.groupby("category_id").apply(lambda g: pd.Series(dict(spend_PKR=g.spend_PKR.sum(), suppliers=len(g), top_supplier_share=g.spend_PKR.max() / g.spend_PKR.sum(), hhi=float(((g.spend_PKR / g.spend_PKR.sum()) ** 2).sum() * 10000))), include_groups=False).reset_index(); cc.to_csv(DOC + "an_concentration.csv", index=False)
# ---------- savings and leakage
sav = f.groupby("sourcing_method").agg(lines=("po_line_id", "count"), spend_PKR=("committed_PKR", "sum"), negotiated_saving_PKR=("negotiated_saving_PKR", "sum"), discount_leakage_PKR=("discount_leakage_PKR", "sum"), price_overbilling_PKR=("price_overbilling_PKR", "sum"), off_contract_premium_PKR=("off_contract_premium_PKR", "sum"), realised_saving_PKR=("realised_saving_PKR", "sum"), ppv_PKR=("ppv_PKR", "sum")).reset_index(); sav.to_csv(DOC + "an_savings_by_method.csv", index=False)
# ---------- cycle times
cyc_cols = ["pr_approval_days", "pr_to_po_days", "rfq_cycle_days", "actual_lead_time_days", "promised_lead_time_days", "grn_to_invoice_days", "invoice_to_payment_days"]
cyc = f.groupby("sourcing_method")[cyc_cols].mean().round(1); cyc.loc["ALL"] = f[cyc_cols].mean().round(1); cyc.reset_index().to_csv(DOC + "an_cycle_times.csv", index=False)
# ---------- working capital at 30 Jun 2026
rcv_val = ((f.received_qty.clip(upper=f.ordered_qty) - f.billed_qty.clip(upper=f.received_qty)).clip(lower=0) * f.unit_price_PKR).sum(); fy26_pay = F26.invoiced_payable_PKR.sum()
wc = dict(payables_outstanding_PKR_m=round(f.outstanding_PKR.sum() / 1e6, 1), overdue_PKR_m=round(f.overdue_PKR.sum() / 1e6, 1), disputed_PKR_m=round(f.disputed_PKR.sum() / 1e6, 1), grni_PKR_m=round(rcv_val / 1e6, 1), fy26_invoiced_payable_PKR_m=round(fy26_pay / 1e6, 1), dpo_days=round(f.outstanding_PKR.sum() / fy26_pay * 365, 1), committed_PKR_m=round(f.committed_PKR.sum() / 1e6, 1), invoiced_exTax_PKR_m=round(f.invoiced_exTax_PKR.sum() / 1e6, 1), paid_exTax_PKR_m=round(f.paid_exTax_PKR.sum() / 1e6, 1), open_order_value_PKR_m=round(((f.open_qty * f.unit_price_PKR).sum()) / 1e6, 1))
pd.Series(wc).to_csv(DOC + "an_working_capital.csv", header=["value"], index_label="metric")
# ---------- improved decision: reallocation LP by category (PuLP/CBC), recapture of leakage, dual sourcing, FX cover
K_DEF, K_LATE, FX_LOAD, CAP = 3.0, 0.004, 0.02, 0.60
def alloc_lp(k_def=K_DEF, k_late=K_LATE, cap=CAP):
    rows = []; sc2 = sc.copy(); sc2["idx"] = sc2.price_index * (1 + sc2.defect_rate.fillna(sc2.defect_rate.mean()) * k_def + sc2.late_req.fillna(0) * k_late + (sc2.origin == "Import") * FX_LOAD)
    for c, g in sc2.groupby("category_id"):
        cur = (g.spend_PKR / g.spend_PKR.sum()).to_dict(); ids = list(g.index)
        if len(ids) == 1: rows += [dict(category_id=c, supplier_id=ids[0], current_share=1.0, improved_share=1.0, index=g.idx.iloc[0])]; continue
        m = pulp.LpProblem("alloc", pulp.LpMinimize); x = {s: pulp.LpVariable(f"x_{s.replace('-', '_')}", lowBound=0) for s in ids}; m += pulp.lpSum(x[s] * float(g.idx[s]) for s in ids); m += pulp.lpSum(x.values()) == 1
        for s in ids: m += x[s] <= min(cap, max(cur[s] * 1.5, cur[s] + 0.15)); m += x[s] >= cur[s] * 0.4
        m.solve(pulp.PULP_CBC_CMD(msg=False)); st = pulp.LpStatus[m.status]
        for s in ids: rows.append(dict(category_id=c, supplier_id=s, current_share=cur[s], improved_share=(x[s].value() if st == "Optimal" else cur[s]), index=float(g.idx[s]), lp_status=st))
    return pd.DataFrame(rows).merge(sc2[["spend_PKR", "defect_rate", "origin", "composite_score", "segment"]], left_on="supplier_id", right_index=True)
al = alloc_lp(); cat_sp = sc.groupby("category_id").spend_PKR.sum(); al["category_spend_PKR"] = al.category_id.map(cat_sp)
al["index_gain_PKR"] = al.category_spend_PKR * (al.current_share - al.improved_share) * al["index"]; gain_realloc = float(al.groupby("category_id").apply(lambda g: g.category_spend_PKR.iloc[0] * ((g.current_share * g["index"]).sum() - (g.improved_share * g["index"]).sum()) / (g.current_share * g["index"]).sum() * (g.current_share * g["index"]).sum(), include_groups=False).sum())
al.round(4).to_csv(DOC + "an_allocation.csv", index=False)
# run-rate (FY26) value of each lever
rr = dict(off_contract=float(F26.off_contract_premium_PKR.sum()), disc=float(F26.discount_leakage_PKR.sum()), over=float(F26.price_overbilling_PKR.sum()))
REC = dict(off_contract=0.80, disc=0.90, over=0.90); levers = dict(contract_compliance=REC["off_contract"] * rr["off_contract"], discount_capture=REC["disc"] * rr["disc"], invoice_price_control=REC["over"] * rr["over"], reallocation=gain_realloc * (F26.committed_PKR.sum() / f.committed_PKR.sum()))
imp_usd = float(F26[F26.currency == "USD"].committed_PKR.sum()); HEDGE, HEDGE_COST = 0.50, 0.015; levers["fx_cover_cost"] = -HEDGE * HEDGE_COST * imp_usd
pd.Series(levers).to_csv(DOC + "an_levers.csv", header=["annual_PKR"], index_label="lever")
# ---------- scenarios (FY26 run-rate)
big = F26.groupby("supplier_id").committed_PKR.sum().idxmax(); big_sp = float(F26[F26.supplier_id == big].committed_PKR.sum()); big_cat = sm.loc[big, "category_id"]; cat26 = float(F26[F26.category_id == big_cat].committed_PKR.sum())
new_share = float(al[al.supplier_id == big].improved_share.iloc[0]); cur_share = float(al[al.supplier_id == big].current_share.iloc[0])
rej_val = float((F26.rejected_qty * F26.unit_price_PKR).sum()); contract_sp = float(F26[F26.sourcing_method == "CONTRACT_CALLOFF"].committed_PKR.sum()); noncon_sp = float(F26.committed_PKR.sum() - contract_sp)
defect_ratio = float((al.improved_share * al.category_spend_PKR * al.defect_rate.fillna(0)).sum() / (al.current_share * al.category_spend_PKR * al.defect_rate.fillna(0)).sum())
late_base = F26[F26.first_grn_date.notna()]; lt25 = (late_base.actual_lead_time_days * 1.25 + (late_base.po_issue_date - late_base.po_issue_date).dt.days); late25 = ((late_base.po_issue_date + pd.to_timedelta(lt25.round(), unit="D")) > late_base.required_by_date); crit = late_base.criticality == "High"
avg_lead = float(F26.promised_lead_time_days.mean()); wc_cost = float(F26.committed_PKR.sum()) / 365 * avg_lead * 0.25 * 0.19
sc_rows = [
 dict(scenario="S1 Supplier failure (largest supplier, 60 days)", plan="Baseline", cost_impact_PKR_m=round(big_sp * 60 / 365 * (0.12 + 0.15) / 1e6, 1), service_metric=round(cur_share * 100, 1), service_label="share of the category spend on the failed supplier, %", note=f"supplier {big} category {big_cat}; alternate price premium 12% plus 15% expedite (ASSUMED)"),
 dict(scenario="S1 Supplier failure (largest supplier, 60 days)", plan="Improved", cost_impact_PKR_m=round(new_share / cur_share * big_sp * 60 / 365 * (0.12 + 0.05) / 1e6, 1), service_metric=round(new_share * 100, 1), service_label="share of the category spend on the failed supplier, %", note="share capped at 60%, alternate pre-qualified so expedite premium falls to 5% (ASSUMED)"),
 dict(scenario="S2 FX +15% on USD-priced purchases", plan="Baseline", cost_impact_PKR_m=round(0.15 * imp_usd / 1e6, 1), service_metric=0.0, service_label="share hedged, %", note="no forward cover today"),
 dict(scenario="S2 FX +15% on USD-priced purchases", plan="Improved", cost_impact_PKR_m=round((0.15 * imp_usd * (1 - HEDGE) + HEDGE * HEDGE_COST * imp_usd) / 1e6, 1), service_metric=HEDGE * 100, service_label="share hedged, %", note="50% forward cover at 1.5% cost (ASSUMED)"),
 dict(scenario="S3 Material cost +12%", plan="Baseline", cost_impact_PKR_m=round(0.12 * (noncon_sp + 0.5 * contract_sp) / 1e6, 1), service_metric=round((noncon_sp + 0.5 * contract_sp) / F26.committed_PKR.sum() * 100, 1), service_label="share of spend exposed, %", note="non-contract spend plus half of contract spend (mid-year re-pricing) exposed"),
 dict(scenario="S3 Material cost +12%", plan="Improved", cost_impact_PKR_m=round(0.12 * (0.6 * noncon_sp + 0.25 * contract_sp) / 1e6, 1), service_metric=round((0.6 * noncon_sp + 0.25 * contract_sp) / F26.committed_PKR.sum() * 100, 1), service_label="share of spend exposed, %", note="repeat RFQs converted to fixed-price contracts (ASSUMED)"),
 dict(scenario="S4 Defect rate doubles", plan="Baseline", cost_impact_PKR_m=round(rej_val * 0.40 / 1e6, 1), service_metric=round(F26.rejected_qty.sum() / F26.received_qty.sum() * 200, 2), service_label="rejected share of received qty after doubling, %", note="extra rejected value x 40% (handling 15%, unrecovered 15%, replacement expedite 10%; ASSUMED)"),
 dict(scenario="S4 Defect rate doubles", plan="Improved", cost_impact_PKR_m=round(rej_val * 0.40 * defect_ratio * 0.8 / 1e6, 1), service_metric=round(F26.rejected_qty.sum() / F26.received_qty.sum() * 200 * defect_ratio * 0.8, 2), service_label="rejected share of received qty after doubling, %", note="volume moves to lower-defect suppliers and pre-shipment inspection cuts defects 20% (ASSUMED)"),
 dict(scenario="S5 Promised lead time +25%", plan="Baseline", cost_impact_PKR_m=0.0, service_metric=int((late25 & crit).sum()), service_label="critical lines arriving after the required date", note=f"{int(late25.sum())} of {len(late_base)} lines would miss the required date"),
 dict(scenario="S5 Promised lead time +25%", plan="Improved", cost_impact_PKR_m=round(wc_cost / 1e6, 1), service_metric=0, service_label="critical lines arriving after the required date", note="order 25% of the lead time earlier; extra pipeline stock carried at 19% a year (Milestone 2 rate)")]
sc_df = pd.DataFrame(sc_rows); sc_df.to_csv(DOC + "an_scenarios.csv", index=False)
# ---------- sensitivity of the improved package's annual benefit (top five assumptions)
def benefit(rec_oc=0.8, rec_d=0.9, k_late=K_LATE, hedge_cost=HEDGE_COST, cap=CAP):
    a = alloc_lp(k_late=k_late, cap=cap); a["category_spend_PKR"] = a.category_id.map(cat_sp)
    g = sum(float(x.category_spend_PKR.iloc[0] * ((x.current_share * x["index"]).sum() - (x.improved_share * x["index"]).sum())) for _, x in a.groupby("category_id")) * (F26.committed_PKR.sum() / f.committed_PKR.sum())
    return (rec_oc * rr["off_contract"] + rec_d * (rr["disc"] + rr["over"]) + g - HEDGE * hedge_cost * imp_usd) / 1e6
base_b = benefit(); sens = []
for lab, kw, lo, hi in (("Share of off-contract premium recaptured", "rec_oc", 0.5, 0.95), ("Share of discount and invoice leakage recaptured", "rec_d", 0.5, 1.0), ("Cost of one day of late delivery (share of line value)", "k_late", 0.002, 0.008), ("Cost of FX forward cover", "hedge_cost", 0.005, 0.03), ("Maximum share per supplier", "cap", 0.4, 0.8)):
    for v in (lo, {"rec_oc": 0.8, "rec_d": 0.9, "k_late": K_LATE, "hedge_cost": HEDGE_COST, "cap": CAP}[kw], hi): sens.append(dict(assumption=lab, parameter=kw, value=v, annual_benefit_PKR_m=round(benefit(**{kw: v}), 1)))
pd.DataFrame(sens).to_csv(DOC + "an_sensitivity.csv", index=False)
summ = dict(committed_PKR_m=round(f.committed_PKR.sum() / 1e6, 1), fy26_spend_PKR_m=round(F26.committed_PKR.sum() / 1e6, 1), top5_share=round(top5, 3), hhi=round(hhi), negotiated_saving_PKR_m=round(f.negotiated_saving_PKR.sum() / 1e6, 1), leakage_PKR_m=round(f.leakage_PKR.sum() / 1e6, 1), realised_saving_PKR_m=round(f.realised_saving_PKR.sum() / 1e6, 1), otif=round(rec.otif_flag.mean(), 3), on_time=round(rec.on_time_flag.mean(), 3), annual_benefit_PKR_m=round(base_b, 1), fy26_usd_spend_PKR_m=round(imp_usd / 1e6, 1), largest_supplier=big)
pd.Series(summ).to_csv(DOC + "an_summary.csv", header=["value"], index_label="metric")
pd.set_option("display.width", 220); pd.set_option("display.max_columns", 30)
print(pd.Series(summ).to_string()); print(pd.Series(levers).div(1e6).round(1).to_string()); print(sc.sort_values("spend_PKR", ascending=False)[["supplier_name", "spend_share", "otif", "acceptance_rate", "price_index", "composite_score", "segment"]].head(10).round(3).to_string())
print(sc.segment.value_counts().to_dict()); print(sc_df[["scenario", "plan", "cost_impact_PKR_m", "service_metric"]].to_string(index=False)); print(pd.DataFrame(sens)[["assumption", "value", "annual_benefit_PKR_m"]].to_string(index=False)); print(wc)

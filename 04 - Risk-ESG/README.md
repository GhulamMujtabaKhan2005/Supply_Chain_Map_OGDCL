# OGDCL crude oil: procurement and source-to-pay dataset (MGT-353 Milestone 4)

**Illustrative model built from public information and synthetic data. Not company internal data.**

Uses the approved BOM v1.0 (`00_BOM/`) and the Milestone 2 consumption. Exactly 10,000 PO lines (24 months), 28 linked tables, about 490 fields, 41 generic suppliers.

## Run order
```
pip install -r requirements.txt
python generate_m4_data.py      # data/*.csv (seed 42)
python analyse_m4.py            # docs/an_*.csv (scorecards, savings, scenarios, allocation LP)
python build_docs_m4.py         # docs/
python validate_m4.py           # docs/validation_report.csv
python package_zip.py
```
## Power Query (Step 2)
Data > Get Data > From Folder > `data/`. Types: dates as Date, PKR and quantities as Decimal Number, IDs as Text. Relationships follow `docs/ERD.md`. Use `p2p_po_line_fact.csv` for dashboards. Never join PO lines directly to GRN, invoice or payment lines and sum values: aggregate the children to PO-line grain first (that is what the fact does).

## Limitations
All transactions are synthetic. Replacement deliveries after NCRs, advance payments, customs bills of entry and supplier price indexation are not modelled. Tax rates and approval limits are assumptions. Savings and scenario results depend on the assumptions in `docs/assumptions_register.csv`.

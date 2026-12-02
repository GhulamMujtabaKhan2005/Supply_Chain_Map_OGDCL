# Entity relationship diagram (text)
Illustrative model built from public information and synthetic data. Not company internal data.

```mermaid
erDiagram
  MATERIAL_MASTER ||--o{ COSTS_AND_POLICY : "material_id"
  SITES_AND_LOCATIONS ||--o{ COSTS_AND_POLICY : "location_id"
  COSTS_AND_POLICY ||--o{ DEMAND_DAILY : "sku_location_id"
  COSTS_AND_POLICY ||--o{ INVENTORY_DAILY : "sku_location_id"
  COSTS_AND_POLICY ||--o{ REPLENISHMENT_ORDERS : "sku_location_id"
  REPLENISHMENT_ORDERS ||--o{ RECEIPTS_LOG : "po_id"
  SUPPLIERS ||--o{ REPLENISHMENT_ORDERS : "supplier_id"
  SUPPLIERS ||--o{ SUPPLIERS_AND_LEAD_TIMES : "supplier_id"
  COSTS_AND_POLICY ||--o{ EXCEPTIONS : "sku_location_id"
  BOM_LINES }o--|| MATERIAL_MASTER : "component_id"
  PRODUCT_VOLUME_DAILY }o--|| SITES_AND_LOCATIONS : "location_id"
  DRILLING_PROGRAMME }o--|| BOM_LINES : "BOM-WELL"
  DEMAND_DAILY ||--|| INVENTORY_DAILY : "date + sku_location_id"
  FACT_SKU_LOCATION_DAY ||--|| DEMAND_DAILY : "same grain"
  DIM_CALENDAR ||--o{ FACT_SKU_LOCATION_DAY : "date"
```
Grains: demand_daily, inventory_daily and fact_sku_location_day = date x SKU-location (19,710 rows). replenishment_orders = one row per PO. receipts_log = one row per delivery. exceptions = one row per event or stockout episode.

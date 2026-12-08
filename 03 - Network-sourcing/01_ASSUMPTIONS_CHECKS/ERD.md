# Entity relationship diagram
Illustrative model built from public information and synthetic data. Not company internal data.
```mermaid
erDiagram
  NODES ||--o{ LANES_AND_DISTANCES : "origin, destination"
  LANES_AND_DISTANCES ||--|| FREIGHT_RATES : "lane_id"
  NODES ||--o| SUPPLY : "plant_id"
  NODES ||--o| DC_COSTS : "dc_id"
  NODES ||--o| INVENTORY_PARAMS : "location_id"
  NODES ||--o{ DEMAND_MONTHLY : "zone_id"
  LANES_AND_DISTANCES ||--o{ SHIPMENTS : "lane_id"
  SHIPMENTS }o--|| FACT_LANE_MONTH : "month + lane_id"
  FUEL_INDEX_MONTHLY ||--o{ SHIPMENTS : "month"
```
Grains: shipments = one dispatch batch; demand_monthly = month x zone; lanes = one lane; fact_lane_month = month x lane (dashboard fact, one row per lane-month, no one-to-many joins).

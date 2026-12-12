# Table Relationships (Foreign Keys)

```
providers (1) ----< containers (many)         via provider_id
providers (1) ----< shipments (many)          via provider_id

containers (1) ----< container_inspections    via container_id
containers (1) ----< iot_sensor_data          via container_id
containers (1) ----< shipments                via container_id
containers (1) ----< loading_plans            via container_id
containers (1) ----< recommendations          via container_id
containers (1) ----< consolidation            via container_id

cargo (1) ----< compatibility (as cargo_id_a) via cargo_id
cargo (1) ----< compatibility (as cargo_id_b) via cargo_id
cargo (1) ----< shipments                     via cargo_id
cargo (1) ----< recommendations               via cargo_id
cargo (1) ----< consolidation (as cargo_id_1) via cargo_id
cargo (1) ----< consolidation (as cargo_id_2) via cargo_id

shipments (1) ----< tracking_events           via shipment_id
shipments (1) ----< sustainability            via shipment_id
```

## Verified integrity (checked at generation time)

All the following were confirmed to have zero orphan foreign keys:
- shipments.cargo_id -> cargo.cargo_id
- shipments.container_id -> containers.container_id
- shipments.provider_id -> providers.provider_id
- compatibility.cargo_id_a / cargo_id_b -> cargo.cargo_id
- recommendations.cargo_id / container_id -> cargo.cargo_id / containers.container_id
- container_inspections.container_id -> containers.container_id
- iot_sensor_data.container_id -> containers.container_id

## Known non-relational fields (do not treat as FK-consistent)

- `tracking_events.location` and `iot_sensor_data.gps_lat/lon` are independently randomized —
  they are NOT guaranteed to fall along the actual route between the shipment's origin/destination.
  Fine for UI/dashboard demos; add real geocoding logic before using for actual route-deviation alerts.
- `shipments.route_matched = False` rows (~18%) mean the assigned container's route does not match
  the cargo's route. Kept intentionally (real fraud-detection/edge-case realism) — filter them out
  with `WHERE route_matched = true` for a clean happy-path demo.

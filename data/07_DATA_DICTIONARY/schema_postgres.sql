-- CargoLink AI: PostgreSQL schema matching the 13 CSVs in 03_SYNTHETIC_OPERATIONAL_DATA/
-- Load order matters because of foreign keys: providers -> containers -> cargo -> everything else.

CREATE TABLE providers (
    provider_id            VARCHAR(10) PRIMARY KEY,
    company_name           TEXT,
    hq_city                TEXT,
    gst_verified           BOOLEAN,
    years_in_business      INT,
    fleet_size             INT,
    verification_status    TEXT,
    trust_score            NUMERIC(5,1),
    on_time_delivery_pct   NUMERIC(5,1),
    past_disputes          INT,
    registered_on          DATE
);

CREATE TABLE containers (
    container_id            VARCHAR(10) PRIMARY KEY,
    provider_id              VARCHAR(10) REFERENCES providers(provider_id),
    container_type            TEXT,
    capacity_m3               NUMERIC(6,2),
    current_utilization_pct   NUMERIC(5,1),
    available_space_m3        NUMERIC(6,2),
    origin_city                TEXT,
    destination_city           TEXT,
    departure_date             DATE,
    temperature_capability     TEXT,
    health_score                NUMERIC(5,1),
    status                       TEXT
);

CREATE TABLE container_inspections (
    inspection_id              VARCHAR(10) PRIMARY KEY,
    container_id                VARCHAR(10) REFERENCES containers(container_id),
    inspection_date               DATE,
    damage_detected                 TEXT,
    confidence_score                 NUMERIC(5,3),
    health_score                      NUMERIC(5,1),
    inspection_mode                    TEXT,
    space_estimated_m3                   NUMERIC(6,2),
    space_provider_declared_m3            NUMERIC(6,2),
    result                                  TEXT
);

CREATE TABLE cargo (
    cargo_id                    VARCHAR(10) PRIMARY KEY,
    exporter_name                 TEXT,
    cargo_type                      TEXT,
    weight_kg                         NUMERIC(8,2),
    volume_m3                           NUMERIC(6,2),
    origin_city                           TEXT,
    destination_city                        TEXT,
    temperature_requirement                   TEXT,
    manufacturing_date                          DATE,
    expiry_date                                   DATE,
    remaining_shelf_life_days                       INT,
    estimated_transit_days                            INT,
    is_hazardous                                        BOOLEAN,
    hazard_class                                          TEXT,
    fragility                                               TEXT,
    sharing_preference                                        TEXT
);

CREATE TABLE consolidation (
    consolidation_group_id   VARCHAR(12) PRIMARY KEY,
    container_id                VARCHAR(10) REFERENCES containers(container_id),
    cargo_id_1                     VARCHAR(10) REFERENCES cargo(cargo_id),
    cargo_id_2                        VARCHAR(10) REFERENCES cargo(cargo_id),
    route                                TEXT,
    combined_weight_kg                     NUMERIC(8,2),
    combined_volume_m3                        NUMERIC(6,2),
    status                                      TEXT
);

CREATE TABLE compatibility (
    pair_id                    VARCHAR(10) PRIMARY KEY,
    cargo_id_a                   VARCHAR(10) REFERENCES cargo(cargo_id),
    cargo_id_b                     VARCHAR(10) REFERENCES cargo(cargo_id),
    temperature_conflict              BOOLEAN,
    hazard_conflict                     BOOLEAN,
    expiry_risk                           BOOLEAN,
    fragility_a                             TEXT,
    fragility_b                               TEXT,
    compatibility_decision                      TEXT
);

CREATE TABLE routes (
    route_id                VARCHAR(10) PRIMARY KEY,
    origin                     TEXT,
    destination                   TEXT,
    modes_available                 TEXT,
    distance_km                       INT,
    avg_transit_days                    NUMERIC(4,1),
    avg_cost_inr_per_kg                   NUMERIC(6,2),
    port_used                               TEXT,
    avg_co2e_kg_per_ton                       NUMERIC(6,1)
);

CREATE TABLE shipments (
    shipment_id             VARCHAR(10) PRIMARY KEY,
    cargo_id                  VARCHAR(10) REFERENCES cargo(cargo_id),
    container_id                VARCHAR(10) REFERENCES containers(container_id),
    provider_id                   VARCHAR(10) REFERENCES providers(provider_id),
    route_matched                   BOOLEAN,   -- FALSE = synthetic edge case, filter these out for clean demos
    booking_date                      DATE,
    status                              TEXT,
    price_inr                            INT,
    consolidated                           BOOLEAN,
    delay_days                               INT,
    delivered_on_time                          BOOLEAN
);

CREATE TABLE tracking_events (
    event_id             VARCHAR(10) PRIMARY KEY,
    shipment_id             VARCHAR(10) REFERENCES shipments(shipment_id),
    event_status               TEXT,
    event_timestamp               TIMESTAMP,
    location                        TEXT
);

CREATE TABLE iot_sensor_data (
    reading_id            VARCHAR(10) PRIMARY KEY,
    container_id             VARCHAR(10) REFERENCES containers(container_id),
    timestamp                   TIMESTAMP,
    temperature_c                  NUMERIC(5,1),
    humidity_pct                     NUMERIC(5,1),
    shock_g                            NUMERIC(4,2),
    gps_lat                              NUMERIC(8,5),
    gps_lon                                NUMERIC(8,5),
    door_open                               BOOLEAN,
    anomaly_flag                              BOOLEAN
);

CREATE TABLE recommendations (
    recommendation_id       VARCHAR(10) PRIMARY KEY,
    cargo_id                   VARCHAR(10) REFERENCES cargo(cargo_id),
    container_id                  VARCHAR(10) REFERENCES containers(container_id),
    compatibility_score              NUMERIC(5,1),
    space_fit_score                     NUMERIC(5,1),
    route_match_score                     NUMERIC(5,1),
    container_health_score                  NUMERIC(5,1),
    overall_score                             NUMERIC(5,1),
    decision                                    TEXT
);

CREATE TABLE loading_plans (
    loading_plan_id          VARCHAR(10) PRIMARY KEY,
    container_id                 VARCHAR(10) REFERENCES containers(container_id),
    num_cargo_items                 INT,
    utilization_after_pct              NUMERIC(5,1),
    weight_distribution                   TEXT,
    loading_risk                            TEXT
);

CREATE TABLE sustainability (
    metric_id              VARCHAR(10) PRIMARY KEY,
    shipment_id               VARCHAR(10) REFERENCES shipments(shipment_id),
    baseline_co2e_kg            NUMERIC(8,1),
    optimized_co2e_kg              NUMERIC(8,1),
    estimated_co2e_saved_kg           NUMERIC(8,1),
    saving_ratio                        NUMERIC(5,3),
    assumption_note                       TEXT
);

CREATE TABLE llm_intent_tool_calls (
    sample_id              VARCHAR(10) PRIMARY KEY,
    user_utterance             TEXT,
    intent_label                  TEXT,
    tool_called                     TEXT,
    extraction_confidence              NUMERIC(5,3)
);

-- ============================================================
-- LOAD DATA (run from psql, adjust path to where you extracted the CSVs)
-- ============================================================
-- \copy providers               FROM '03_SYNTHETIC_OPERATIONAL_DATA/providers.csv'               CSV HEADER;
-- \copy containers              FROM '03_SYNTHETIC_OPERATIONAL_DATA/containers.csv'              CSV HEADER;
-- \copy container_inspections   FROM '03_SYNTHETIC_OPERATIONAL_DATA/container_inspections.csv'   CSV HEADER;
-- \copy cargo                   FROM '03_SYNTHETIC_OPERATIONAL_DATA/cargo.csv'                   CSV HEADER;
-- \copy compatibility          FROM '03_SYNTHETIC_OPERATIONAL_DATA/compatibility.csv'     CSV HEADER;
-- \copy consolidation            FROM '03_SYNTHETIC_OPERATIONAL_DATA/consolidation.csv'      CSV HEADER;
-- \copy routes                  FROM '03_SYNTHETIC_OPERATIONAL_DATA/routes.csv'                  CSV HEADER;
-- \copy shipments               FROM '03_SYNTHETIC_OPERATIONAL_DATA/shipments.csv'               CSV HEADER;
-- \copy tracking_events         FROM '03_SYNTHETIC_OPERATIONAL_DATA/tracking_events.csv'         CSV HEADER;
-- \copy iot_sensor_data         FROM '03_SYNTHETIC_OPERATIONAL_DATA/iot_sensor_data.csv'         CSV HEADER;
-- \copy recommendations        FROM '03_SYNTHETIC_OPERATIONAL_DATA/recommendations.csv'      CSV HEADER;
-- \copy loading_plans           FROM '03_SYNTHETIC_OPERATIONAL_DATA/loading_plans.csv'           CSV HEADER;
-- \copy sustainability         FROM '03_SYNTHETIC_OPERATIONAL_DATA/sustainability.csv'  CSV HEADER;
-- llm_intent_tool_calls table is OPTIONAL: source data now lives split across
-- 05_LLM_DATA/intent_dataset.csv and 05_LLM_DATA/tool_call_dataset.csv instead.

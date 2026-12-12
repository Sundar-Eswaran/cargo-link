-- CargoLink AI MVP + Refinement Extensions (PostgreSQL & SQLite compatible definitions via SQLAlchemy / SQL)

CREATE TABLE IF NOT EXISTS users (
    user_id        VARCHAR(20) PRIMARY KEY,
    email          TEXT UNIQUE NOT NULL,
    full_name      TEXT NOT NULL,
    password_hash  TEXT NOT NULL,
    role           TEXT NOT NULL CHECK (role IN ('exporter', 'provider', 'admin')),
    provider_id    VARCHAR(10) REFERENCES providers(provider_id),
    exporter_name  TEXT,
    phone          TEXT,
    created_at     TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS bookings (
    booking_id           VARCHAR(16) PRIMARY KEY,
    cargo_id             VARCHAR(10) REFERENCES cargo(cargo_id),
    container_id         VARCHAR(10) REFERENCES containers(container_id),
    provider_id          VARCHAR(10) REFERENCES providers(provider_id),
    shipment_id          VARCHAR(10) REFERENCES shipments(shipment_id),
    exporter_user_id     VARCHAR(20) REFERENCES users(user_id),
    recommendation_id    VARCHAR(10),
    amount_inr           INT NOT NULL,
    price_breakdown_json TEXT,
    razorpay_order_id    TEXT NOT NULL,
    razorpay_payment_id  TEXT,
    razorpay_signature   TEXT,
    payment_mode         TEXT DEFAULT 'MOCK_SANDBOX',
    payment_method       TEXT DEFAULT 'UPI',
    payment_status       TEXT NOT NULL DEFAULT 'CREATED',
    booking_status       TEXT NOT NULL DEFAULT 'PENDING_PAYMENT',
    qr_token             TEXT,
    handover_otp         VARCHAR(10),
    handover_verified    BOOLEAN DEFAULT FALSE,
    handover_at          TIMESTAMP,
    idempotency_key      TEXT,
    created_at           TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS container_digital_twin (
    container_id                 VARCHAR(10) PRIMARY KEY REFERENCES containers(container_id),
    location                     TEXT,
    destination                  TEXT,
    capacity_m3                  NUMERIC(6,2),
    available_space_m3           NUMERIC(6,2),
    utilization_pct              NUMERIC(5,1),
    health_score                 NUMERIC(5,1),
    status                       TEXT,
    last_inspection_result       TEXT,
    space_verification_required  BOOLEAN DEFAULT FALSE,
    last_inspection_id           VARCHAR(10),
    last_reading_id              VARCHAR(10),
    emergency_mode               BOOLEAN DEFAULT FALSE,
    updated_at                   TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS twin_state_history (
    history_id     SERIAL PRIMARY KEY,
    container_id   VARCHAR(10) REFERENCES containers(container_id),
    timestamp      DATE,
    status         TEXT,
    utilization_pct NUMERIC(5,1),
    health_score   NUMERIC(5,1)
);

CREATE TABLE IF NOT EXISTS sms_outbox (
    sms_id          VARCHAR(16) PRIMARY KEY,
    recipient_phone TEXT NOT NULL,
    recipient_role  TEXT,
    language        VARCHAR(8) DEFAULT 'en',
    event_type      TEXT NOT NULL,
    message_body    TEXT NOT NULL,
    adapter         TEXT NOT NULL DEFAULT 'MOCK',
    status          TEXT NOT NULL DEFAULT 'SENT_MOCK',
    retry_count     INT DEFAULT 0,
    shipment_id     VARCHAR(10),
    booking_id      VARCHAR(16),
    created_at      TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS sms_opt_outs (
    phone      TEXT PRIMARY KEY,
    opted_out  BOOLEAN DEFAULT TRUE,
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS emergency_incidents (
    incident_id              VARCHAR(16) PRIMARY KEY,
    container_id             VARCHAR(10) REFERENCES containers(container_id),
    shipment_id              VARCHAR(10),
    severity                 TEXT NOT NULL CHECK (severity IN ('INFO', 'WARNING', 'CRITICAL')),
    rule_triggered           TEXT NOT NULL,
    title                    TEXT NOT NULL,
    description              TEXT NOT NULL,
    recommended_actions_json TEXT,
    status                   TEXT NOT NULL DEFAULT 'ACTIVE',
    is_simulated             BOOLEAN DEFAULT FALSE,
    audit_log_json           TEXT,
    created_at               TIMESTAMP DEFAULT NOW(),
    updated_at               TIMESTAMP DEFAULT NOW()
);

ALTER TABLE container_inspections
    ADD COLUMN IF NOT EXISTS space_mismatch_m3 NUMERIC(6,2),
    ADD COLUMN IF NOT EXISTS space_verification_required BOOLEAN DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS image_filename TEXT,
    ADD COLUMN IF NOT EXISTS model_source TEXT DEFAULT 'SYNTHETIC_SEED';

ALTER TABLE cargo
    ADD COLUMN IF NOT EXISTS packing_type TEXT DEFAULT 'Palletized',
    ADD COLUMN IF NOT EXISTS pickup_address TEXT,
    ADD COLUMN IF NOT EXISTS pickup_window TEXT,
    ADD COLUMN IF NOT EXISTS delivery_address TEXT,
    ADD COLUMN IF NOT EXISTS consignee_name TEXT,
    ADD COLUMN IF NOT EXISTS consignee_phone TEXT,
    ADD COLUMN IF NOT EXISTS consignee_email TEXT;

ALTER TABLE users
    ADD COLUMN IF NOT EXISTS phone TEXT;

ALTER TABLE bookings
    ADD COLUMN IF NOT EXISTS price_breakdown_json TEXT,
    ADD COLUMN IF NOT EXISTS payment_method TEXT DEFAULT 'UPI',
    ADD COLUMN IF NOT EXISTS qr_token TEXT,
    ADD COLUMN IF NOT EXISTS handover_otp VARCHAR(10),
    ADD COLUMN IF NOT EXISTS handover_verified BOOLEAN DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS handover_at TIMESTAMP,
    ADD COLUMN IF NOT EXISTS idempotency_key TEXT;

ALTER TABLE container_digital_twin
    ADD COLUMN IF NOT EXISTS emergency_mode BOOLEAN DEFAULT FALSE;

CREATE INDEX IF NOT EXISTS idx_containers_route ON containers(origin_city, destination_city);
CREATE INDEX IF NOT EXISTS idx_cargo_route ON cargo(origin_city, destination_city);
CREATE INDEX IF NOT EXISTS idx_shipments_route_matched ON shipments(route_matched);
CREATE INDEX IF NOT EXISTS idx_tracking_shipment ON tracking_events(shipment_id, event_timestamp);
CREATE INDEX IF NOT EXISTS idx_iot_container_ts ON iot_sensor_data(container_id, timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_inspections_container ON container_inspections(container_id, inspection_date DESC);
CREATE INDEX IF NOT EXISTS idx_twin_hist_container ON twin_state_history(container_id, timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_emergency_status ON emergency_incidents(status, severity);

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.sql import func

from app.database import Base


class Provider(Base):
    __tablename__ = "providers"

    provider_id = Column(String(10), primary_key=True)
    company_name = Column(Text)
    hq_city = Column(Text)
    gst_verified = Column(Boolean)
    years_in_business = Column(Integer)
    fleet_size = Column(Integer)
    verification_status = Column(Text)
    trust_score = Column(Numeric(5, 1))
    on_time_delivery_pct = Column(Numeric(5, 1))
    past_disputes = Column(Integer)
    registered_on = Column(Date)


class Container(Base):
    __tablename__ = "containers"

    container_id = Column(String(10), primary_key=True)
    provider_id = Column(String(10), ForeignKey("providers.provider_id"))
    container_type = Column(Text)
    capacity_m3 = Column(Numeric(6, 2))
    current_utilization_pct = Column(Numeric(5, 1))
    available_space_m3 = Column(Numeric(6, 2))
    origin_city = Column(Text)
    destination_city = Column(Text)
    departure_date = Column(Date)
    temperature_capability = Column(Text)
    health_score = Column(Numeric(5, 1))
    status = Column(Text)


class ContainerInspection(Base):
    __tablename__ = "container_inspections"

    inspection_id = Column(String(10), primary_key=True)
    container_id = Column(String(10), ForeignKey("containers.container_id"))
    inspection_date = Column(Date)
    damage_detected = Column(Text)
    confidence_score = Column(Numeric(5, 3))
    health_score = Column(Numeric(5, 1))
    inspection_mode = Column(Text)
    space_estimated_m3 = Column(Numeric(6, 2))
    space_provider_declared_m3 = Column(Numeric(6, 2))
    result = Column(Text)
    space_mismatch_m3 = Column(Numeric(6, 2))
    space_verification_required = Column(Boolean, default=False)
    image_filename = Column(Text)
    model_source = Column(Text, default="SYNTHETIC_SEED")


class Cargo(Base):
    __tablename__ = "cargo"

    cargo_id = Column(String(10), primary_key=True)
    exporter_name = Column(Text)
    cargo_type = Column(Text)
    weight_kg = Column(Numeric(8, 2))
    volume_m3 = Column(Numeric(6, 2))
    origin_city = Column(Text)
    destination_city = Column(Text)
    temperature_requirement = Column(Text)
    manufacturing_date = Column(Date)
    expiry_date = Column(Date)
    remaining_shelf_life_days = Column(Integer)
    estimated_transit_days = Column(Integer)
    is_hazardous = Column(Boolean)
    hazard_class = Column(Text)
    fragility = Column(Text)
    sharing_preference = Column(Text)
    packing_type = Column(Text, default="Palletized")
    pickup_address = Column(Text)
    pickup_window = Column(Text)
    delivery_address = Column(Text)
    consignee_name = Column(Text)
    consignee_phone = Column(Text)
    consignee_email = Column(Text)


class Consolidation(Base):
    __tablename__ = "consolidation"

    consolidation_group_id = Column(String(12), primary_key=True)
    container_id = Column(String(10), ForeignKey("containers.container_id"))
    cargo_id_1 = Column(String(10), ForeignKey("cargo.cargo_id"))
    cargo_id_2 = Column(String(10), ForeignKey("cargo.cargo_id"))
    route = Column(Text)
    combined_weight_kg = Column(Numeric(8, 2))
    combined_volume_m3 = Column(Numeric(6, 2))
    status = Column(Text)


class Compatibility(Base):
    __tablename__ = "compatibility"

    pair_id = Column(String(10), primary_key=True)
    cargo_id_a = Column(String(10), ForeignKey("cargo.cargo_id"))
    cargo_id_b = Column(String(10), ForeignKey("cargo.cargo_id"))
    temperature_conflict = Column(Boolean)
    hazard_conflict = Column(Boolean)
    expiry_risk = Column(Boolean)
    fragility_a = Column(Text)
    fragility_b = Column(Text)
    compatibility_decision = Column(Text)


class Route(Base):
    __tablename__ = "routes"

    route_id = Column(String(10), primary_key=True)
    origin = Column(Text)
    destination = Column(Text)
    modes_available = Column(Text)
    distance_km = Column(Integer)
    avg_transit_days = Column(Numeric(4, 1))
    avg_cost_inr_per_kg = Column(Numeric(6, 2))
    port_used = Column(Text)
    avg_co2e_kg_per_ton = Column(Numeric(6, 1))


class Shipment(Base):
    __tablename__ = "shipments"

    shipment_id = Column(String(10), primary_key=True)
    cargo_id = Column(String(10), ForeignKey("cargo.cargo_id"))
    container_id = Column(String(10), ForeignKey("containers.container_id"))
    provider_id = Column(String(10), ForeignKey("providers.provider_id"))
    route_matched = Column(Boolean)
    booking_date = Column(Date)
    status = Column(Text)
    price_inr = Column(Integer)
    consolidated = Column(Boolean)
    delay_days = Column(Integer)
    delivered_on_time = Column(Boolean)


class TrackingEvent(Base):
    __tablename__ = "tracking_events"

    event_id = Column(String(10), primary_key=True)
    shipment_id = Column(String(10), ForeignKey("shipments.shipment_id"))
    event_status = Column(Text)
    event_timestamp = Column(DateTime)
    location = Column(Text)


class IoTSensorData(Base):
    __tablename__ = "iot_sensor_data"

    reading_id = Column(String(10), primary_key=True)
    container_id = Column(String(10), ForeignKey("containers.container_id"))
    timestamp = Column(DateTime)
    temperature_c = Column(Numeric(5, 1))
    humidity_pct = Column(Numeric(5, 1))
    shock_g = Column(Numeric(4, 2))
    gps_lat = Column(Numeric(8, 5))
    gps_lon = Column(Numeric(8, 5))
    door_open = Column(Boolean)
    anomaly_flag = Column(Boolean)


class Recommendation(Base):
    __tablename__ = "recommendations"

    recommendation_id = Column(String(10), primary_key=True)
    cargo_id = Column(String(10), ForeignKey("cargo.cargo_id"))
    container_id = Column(String(10), ForeignKey("containers.container_id"))
    compatibility_score = Column(Numeric(5, 1))
    space_fit_score = Column(Numeric(5, 1))
    route_match_score = Column(Numeric(5, 1))
    container_health_score = Column(Numeric(5, 1))
    overall_score = Column(Numeric(5, 1))
    decision = Column(Text)


class LoadingPlan(Base):
    __tablename__ = "loading_plans"

    loading_plan_id = Column(String(10), primary_key=True)
    container_id = Column(String(10), ForeignKey("containers.container_id"))
    num_cargo_items = Column(Integer)
    utilization_after_pct = Column(Numeric(5, 1))
    weight_distribution = Column(Text)
    loading_risk = Column(Text)


class Sustainability(Base):
    __tablename__ = "sustainability"

    metric_id = Column(String(10), primary_key=True)
    shipment_id = Column(String(10), ForeignKey("shipments.shipment_id"))
    baseline_co2e_kg = Column(Numeric(8, 1))
    optimized_co2e_kg = Column(Numeric(8, 1))
    estimated_co2e_saved_kg = Column(Numeric(8, 1))
    saving_ratio = Column(Numeric(5, 3))
    assumption_note = Column(Text)


class LLMIntentToolCall(Base):
    __tablename__ = "llm_intent_tool_calls"

    sample_id = Column(String(10), primary_key=True)
    user_utterance = Column(Text)
    intent_label = Column(Text)
    tool_called = Column(Text)
    extraction_confidence = Column(Numeric(5, 3))


class User(Base):
    __tablename__ = "users"

    user_id = Column(String(20), primary_key=True)
    email = Column(Text, unique=True, nullable=False)
    full_name = Column(Text, nullable=False)
    password_hash = Column(Text, nullable=False)
    role = Column(Text, nullable=False)
    provider_id = Column(String(10), ForeignKey("providers.provider_id"), nullable=True)
    exporter_name = Column(Text, nullable=True)
    phone = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())


class Booking(Base):
    __tablename__ = "bookings"

    booking_id = Column(String(16), primary_key=True)
    cargo_id = Column(String(10), ForeignKey("cargo.cargo_id"))
    container_id = Column(String(10), ForeignKey("containers.container_id"))
    provider_id = Column(String(10), ForeignKey("providers.provider_id"))
    shipment_id = Column(String(10), ForeignKey("shipments.shipment_id"))
    exporter_user_id = Column(String(20), ForeignKey("users.user_id"), nullable=True)
    recommendation_id = Column(String(10), nullable=True)
    amount_inr = Column(Integer, nullable=False)
    price_breakdown_json = Column(Text, nullable=True)
    razorpay_order_id = Column(Text, nullable=False)
    razorpay_payment_id = Column(Text, nullable=True)
    razorpay_signature = Column(Text, nullable=True)
    payment_mode = Column(Text, default="MOCK_SANDBOX")
    payment_method = Column(Text, default="UPI")
    payment_status = Column(Text, nullable=False, default="CREATED")
    booking_status = Column(Text, nullable=False, default="PENDING_PAYMENT")
    qr_token = Column(Text, nullable=True)
    handover_otp = Column(String(10), nullable=True)
    handover_verified = Column(Boolean, default=False)
    handover_at = Column(DateTime, nullable=True)
    idempotency_key = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())


class ContainerDigitalTwin(Base):
    __tablename__ = "container_digital_twin"

    container_id = Column(String(10), ForeignKey("containers.container_id"), primary_key=True)
    location = Column(Text)
    destination = Column(Text)
    capacity_m3 = Column(Numeric(6, 2))
    available_space_m3 = Column(Numeric(6, 2))
    utilization_pct = Column(Numeric(5, 1))
    health_score = Column(Numeric(5, 1))
    status = Column(Text)
    last_inspection_result = Column(Text)
    space_verification_required = Column(Boolean, default=False)
    last_inspection_id = Column(String(10), nullable=True)
    last_reading_id = Column(String(10), nullable=True)
    emergency_mode = Column(Boolean, default=False)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class TwinStateHistory(Base):
    __tablename__ = "twin_state_history"

    history_id = Column(Integer, primary_key=True, autoincrement=True)
    container_id = Column(String(10), ForeignKey("containers.container_id"))
    timestamp = Column(Date)
    status = Column(Text)
    utilization_pct = Column(Numeric(5, 1))
    health_score = Column(Numeric(5, 1))


class SMSOutbox(Base):
    __tablename__ = "sms_outbox"

    sms_id = Column(String(16), primary_key=True)
    recipient_phone = Column(Text, nullable=False)
    recipient_role = Column(Text, nullable=True)
    language = Column(String(8), default="en")
    event_type = Column(Text, nullable=False)
    message_body = Column(Text, nullable=False)
    adapter = Column(Text, nullable=False, default="MOCK")
    status = Column(Text, nullable=False, default="SENT_MOCK")
    retry_count = Column(Integer, default=0)
    shipment_id = Column(String(10), nullable=True)
    booking_id = Column(String(16), nullable=True)
    created_at = Column(DateTime, server_default=func.now())


class SMSOptOut(Base):
    __tablename__ = "sms_opt_outs"

    phone = Column(Text, primary_key=True)
    opted_out = Column(Boolean, default=True)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())


class EmergencyIncident(Base):
    __tablename__ = "emergency_incidents"

    incident_id = Column(String(16), primary_key=True)
    container_id = Column(String(10), ForeignKey("containers.container_id"))
    shipment_id = Column(String(10), nullable=True)
    severity = Column(Text, nullable=False)
    rule_triggered = Column(Text, nullable=False)
    title = Column(Text, nullable=False)
    description = Column(Text, nullable=False)
    recommended_actions_json = Column(Text, nullable=True)
    status = Column(Text, nullable=False, default="ACTIVE")
    is_simulated = Column(Boolean, default=False)
    audit_log_json = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

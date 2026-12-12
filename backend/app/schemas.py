from datetime import date, datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class LoginRequest(BaseModel):
    email: str
    password: str


class RegisterRequest(BaseModel):
    email: str
    password: str
    full_name: str
    role: Literal["exporter", "provider", "admin"] = "exporter"
    provider_id: Optional[str] = None
    exporter_name: Optional[str] = None
    phone: Optional[str] = None


class UserOut(BaseModel):
    user_id: str
    email: str
    full_name: str
    role: str
    provider_id: Optional[str] = None
    exporter_name: Optional[str] = None
    phone: Optional[str] = None
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ProviderCreate(BaseModel):
    provider_id: Optional[str] = None
    company_name: str
    hq_city: str
    gst_verified: bool = True
    years_in_business: int = 1
    fleet_size: int = 10
    verification_status: str = "PENDING"
    trust_score: float = 75.0
    on_time_delivery_pct: float = 85.0
    past_disputes: int = 0
    registered_on: Optional[date] = None


class ProviderUpdate(BaseModel):
    company_name: Optional[str] = None
    hq_city: Optional[str] = None
    gst_verified: Optional[bool] = None
    years_in_business: Optional[int] = None
    fleet_size: Optional[int] = None
    verification_status: Optional[str] = None
    trust_score: Optional[float] = None
    on_time_delivery_pct: Optional[float] = None
    past_disputes: Optional[int] = None


class ProviderVerifyRequest(BaseModel):
    verification_status: Literal["APPROVED", "REJECTED", "PENDING"]
    note: Optional[str] = None


class ProviderOut(BaseModel):
    provider_id: str
    company_name: Optional[str]
    hq_city: Optional[str]
    gst_verified: Optional[bool]
    years_in_business: Optional[int]
    fleet_size: Optional[int]
    verification_status: Optional[str]
    trust_score: Optional[float]
    on_time_delivery_pct: Optional[float]
    past_disputes: Optional[int]
    registered_on: Optional[date]
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())


class ContainerCreate(BaseModel):
    container_id: Optional[str] = None
    provider_id: str
    container_type: str
    capacity_m3: float
    current_utilization_pct: float = 0.0
    available_space_m3: Optional[float] = None
    origin_city: str
    destination_city: str
    departure_date: date
    temperature_capability: str = "Ambient"
    health_score: float = 90.0
    status: str = "EMPTY"


class ContainerUpdate(BaseModel):
    container_type: Optional[str] = None
    capacity_m3: Optional[float] = None
    current_utilization_pct: Optional[float] = None
    available_space_m3: Optional[float] = None
    origin_city: Optional[str] = None
    destination_city: Optional[str] = None
    departure_date: Optional[date] = None
    temperature_capability: Optional[str] = None
    health_score: Optional[float] = None
    status: Optional[str] = None


class ContainerOut(BaseModel):
    container_id: str
    provider_id: Optional[str]
    container_type: Optional[str]
    capacity_m3: Optional[float]
    current_utilization_pct: Optional[float]
    available_space_m3: Optional[float]
    origin_city: Optional[str]
    destination_city: Optional[str]
    departure_date: Optional[date]
    temperature_capability: Optional[str]
    health_score: Optional[float]
    status: Optional[str]
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())


class CargoCreate(BaseModel):
    cargo_id: Optional[str] = None
    exporter_name: str
    cargo_type: str
    weight_kg: float
    volume_m3: float
    origin_city: str
    destination_city: str
    temperature_requirement: str = "Ambient"
    manufacturing_date: Optional[date] = None
    expiry_date: Optional[date] = None
    remaining_shelf_life_days: int = 120
    estimated_transit_days: int = 7
    is_hazardous: bool = False
    hazard_class: Optional[str] = "None"
    fragility: Literal["Low", "Medium", "High"] = "Medium"
    sharing_preference: Literal["OPEN", "CONTROLLED", "PRIVATE"] = "OPEN"
    packing_type: Optional[str] = "Palletized"
    pickup_address: Optional[str] = None
    pickup_window: Optional[str] = None
    delivery_address: Optional[str] = None
    consignee_name: Optional[str] = None
    consignee_phone: Optional[str] = None
    consignee_email: Optional[str] = None


class CargoUpdate(BaseModel):
    cargo_type: Optional[str] = None
    weight_kg: Optional[float] = None
    volume_m3: Optional[float] = None
    origin_city: Optional[str] = None
    destination_city: Optional[str] = None
    temperature_requirement: Optional[str] = None
    remaining_shelf_life_days: Optional[int] = None
    estimated_transit_days: Optional[int] = None
    is_hazardous: Optional[bool] = None
    hazard_class: Optional[str] = None
    fragility: Optional[str] = None
    sharing_preference: Optional[str] = None
    packing_type: Optional[str] = None
    pickup_address: Optional[str] = None
    pickup_window: Optional[str] = None
    delivery_address: Optional[str] = None
    consignee_name: Optional[str] = None
    consignee_phone: Optional[str] = None
    consignee_email: Optional[str] = None


class CargoOut(BaseModel):
    cargo_id: str
    exporter_name: Optional[str]
    cargo_type: Optional[str]
    weight_kg: Optional[float]
    volume_m3: Optional[float]
    origin_city: Optional[str]
    destination_city: Optional[str]
    temperature_requirement: Optional[str]
    manufacturing_date: Optional[date]
    expiry_date: Optional[date]
    remaining_shelf_life_days: Optional[int]
    estimated_transit_days: Optional[int]
    is_hazardous: Optional[bool]
    hazard_class: Optional[str]
    fragility: Optional[str]
    sharing_preference: Optional[str]
    packing_type: Optional[str] = None
    pickup_address: Optional[str] = None
    pickup_window: Optional[str] = None
    delivery_address: Optional[str] = None
    consignee_name: Optional[str] = None
    consignee_phone: Optional[str] = None
    consignee_email: Optional[str] = None
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())


class CompatibilityCargoInput(BaseModel):
    cargo_id: Optional[str] = None
    cargo_type: Optional[str] = None
    temperature_requirement: str = "Ambient"
    remaining_shelf_life_days: int = 120
    estimated_transit_days: int = 7
    is_hazardous: bool = False
    hazard_class: Optional[str] = "None"
    fragility: str = "Medium"


class CompatibilityRequest(BaseModel):
    cargo_id_a: Optional[str] = None
    cargo_id_b: Optional[str] = None
    cargo_a: Optional[CompatibilityCargoInput] = None
    cargo_b: Optional[CompatibilityCargoInput] = None
    reject_expired: bool = True


class CompatibilityResult(BaseModel):
    decision: Literal["APPROVED", "CONDITIONAL", "REJECTED"]
    temperature_conflict: bool
    hazard_conflict: bool
    expiry_risk: bool
    expired_in_transit: bool
    shelf_margin_a_days: int
    shelf_margin_b_days: int
    fragility_a: str
    fragility_b: str
    fragility_mismatch: bool
    compatibility_score: float
    explanation: str
    advisory_note: str


class ConsolidationRequest(BaseModel):
    cargo_id: Optional[str] = None
    cargo: Optional[CargoCreate] = None
    max_proposals: int = 5


class RecommendationRequest(BaseModel):
    cargo_id: Optional[str] = None
    cargo: Optional[CargoCreate] = None
    top_k: int = 5
    include_not_recommended: bool = False


class CargoMixItem(BaseModel):
    cargo_id: Optional[str] = None
    cargo_type: str
    temperature_requirement: str = "Ambient"
    is_hazardous: bool = False
    fragility: str = "Medium"


class CargoMixRequest(BaseModel):
    cargos: Optional[List[CargoMixItem]] = None
    cargo_ids: Optional[List[str]] = None
    container_id: Optional[str] = None


class SafetyCheckRequest(BaseModel):
    cargo_id: str
    container_id: str


class WhatIfRequest(BaseModel):
    origin: str
    destination: str
    weight_kg: float = 300
    remaining_shelf_life_days: int = 15


class CopilotQueryRequest(BaseModel):
    message: str = Field(..., min_length=1)
    context: Optional[Dict[str, Any]] = None


class InspectionOut(BaseModel):
    inspection_id: str
    container_id: str
    inspection_date: Optional[date]
    damage_detected: Optional[str]
    confidence_score: Optional[float]
    health_score: Optional[float]
    inspection_mode: Optional[str]
    space_estimated_m3: Optional[float]
    space_provider_declared_m3: Optional[float]
    result: Optional[str]
    space_mismatch_m3: Optional[float] = None
    space_verification_required: Optional[bool] = False
    image_filename: Optional[str] = None
    model_source: Optional[str] = None
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())


class BookingCreateRequest(BaseModel):
    cargo_id: str
    container_id: str
    recommendation_id: Optional[str] = None
    consolidated: bool = False
    include_insurance: bool = True
    payment_method: Literal["UPI", "CARD", "NETBANKING"] = "UPI"
    idempotency_key: Optional[str] = None


class PaymentConfirmRequest(BaseModel):
    razorpay_order_id: str
    razorpay_payment_id: Optional[str] = None
    razorpay_signature: Optional[str] = None
    payment_method: Optional[str] = None
    simulate_failure: bool = False


class RescheduleBookingRequest(BaseModel):
    new_container_id: str


class HandoverVerifyRequest(BaseModel):
    qr_token: str
    otp: str


class ShipmentStatusUpdateRequest(BaseModel):
    next_status: str
    location: Optional[str] = None


class ShipmentOut(BaseModel):
    shipment_id: str
    cargo_id: Optional[str]
    container_id: Optional[str]
    provider_id: Optional[str]
    route_matched: Optional[bool]
    booking_date: Optional[date]
    status: Optional[str]
    price_inr: Optional[int]
    consolidated: Optional[bool]
    delay_days: Optional[int]
    delivered_on_time: Optional[bool]
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())


class SMSSendRequest(BaseModel):
    recipient_phone: str
    event_type: str = "OTP_VERIFICATION"
    language: Literal["en", "ta"] = "en"
    params: Optional[Dict[str, Any]] = None


class SMSOptOutRequest(BaseModel):
    phone: str
    opted_out: bool = True


class SimulateEmergencyRequest(BaseModel):
    container_id: str
    severity: Literal["INFO", "WARNING", "CRITICAL"] = "CRITICAL"
    rule_triggered: str = "IOT_ANOMALY_SIMULATED"
    title: str = "Simulated Reefer Temperature & Shock Excursion"
    description: str = "Simulated emergency event triggered for jury demo verification."


class IncidentActionRequest(BaseModel):
    note: Optional[str] = None

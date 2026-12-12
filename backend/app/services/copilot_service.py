import csv
import json
import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List, Optional, Tuple

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Cargo, Container, ContainerDigitalTwin, ContainerInspection, Route, Shipment, TrackingEvent
from app.services.compatibility_engine import evaluate_compatibility
from app.services.recommendation_service import generate_recommendations

INTENT_TO_TOOL = {
    "SEARCH_CONTAINER": "searchContainers",
    "ROUTE_OPTIMIZATION": "optimizeRoute",
    "TRACK_SHIPMENT": "getShipmentStatus",
    "CREATE_SHIPMENT_REQUEST": "createShipmentRequest",
    "CHECK_COMPATIBILITY": "calculateCompatibility",
    "CHECK_CONTAINER_SPACE": "getContainerSpace",
    "FAQ_RAG": "searchLogisticsKnowledge",
}

CITY_ALIASES = {
    "bangalore": "Bengaluru",
    "bengaluru": "Bengaluru",
    "chennai": "Chennai",
    "mumbai": "Mumbai",
    "delhi": "Delhi",
    "coimbatore": "Coimbatore",
    "kochi": "Kochi",
    "hyderabad": "Hyderabad",
    "pune": "Pune",
    "surat": "Surat",
    "ahmedabad": "Ahmedabad",
    "kolkata": "Kolkata",
    "nagpur": "Nagpur",
    "tuticorin": "Tuticorin",
    "trivandrum": "Trivandrum",
    "vizag": "Vizag",
    "visakhapatnam": "Vizag",
}

CARGO_TYPE_KEYWORDS = [
    "frozen seafood",
    "dairy products",
    "fresh produce",
    "pharmaceuticals",
    "electronics",
    "machinery parts",
    "auto parts",
    "batteries (hazardous)",
    "batteries",
    "chemicals (non-hazard)",
    "chemicals",
    "cotton yarn",
    "leather goods",
    "rubber products",
    "furniture",
    "textiles",
]


class CopilotEngine:
    def __init__(self, data_dir: Path):
        self.data_dir = data_dir
        self.rag_docs: List[Dict[str, str]] = []
        self._load_rag_corpus()
        self.rag_vectorizer = TfidfVectorizer(ngram_range=(1, 2), stop_words="english")
        if self.rag_docs:
            self.rag_matrix = self.rag_vectorizer.fit_transform(
                [d["title"] + " " + d["content"] for d in self.rag_docs]
            )
        else:
            self.rag_matrix = None

    def _load_rag_corpus(self):
        faq_path = self.data_dir / "05_LLM_DATA" / "faq.json"
        if faq_path.exists():
            faqs = json.loads(faq_path.read_text(encoding="utf-8"))
            for i, item in enumerate(faqs, start=1):
                self.rag_docs.append(
                    {
                        "source": f"faq.json#Q{i}",
                        "title": item["question"],
                        "content": item["answer"],
                    }
                )
        kn_dir = self.data_dir / "05_LLM_DATA" / "logistics_knowledge"
        if kn_dir.exists():
            for md_file in sorted(kn_dir.glob("*.md")):
                self.rag_docs.append(
                    {
                        "source": f"logistics_knowledge/{md_file.name}",
                        "title": md_file.stem.replace("_", " ").title(),
                        "content": md_file.read_text(encoding="utf-8"),
                    }
                )

    def retrieve_rag(self, query: str, top_k: int = 2) -> List[Dict[str, Any]]:
        if not self.rag_docs or self.rag_matrix is None:
            return []
        q_vec = self.rag_vectorizer.transform([query])
        sims = cosine_similarity(q_vec, self.rag_matrix).flatten()
        ranked = sorted(enumerate(sims), key=lambda x: x[1], reverse=True)[:top_k]
        return [
            {
                "source": self.rag_docs[idx]["source"],
                "title": self.rag_docs[idx]["title"],
                "content": self.rag_docs[idx]["content"],
                "similarity": round(float(score), 3),
            }
            for idx, score in ranked
            if score > 0.08
        ]

    @staticmethod
    def detect_language(text: str) -> str:
        has_tamil = bool(re.search(r"[\u0B80-\u0BFF]", text))
        tanglish = any(w in text.lower() for w in ["enakku", "venuma", "edhu", "irukku", "eppo", "rendum"])
        if has_tamil or tanglish:
            return "ta-en"
        return "en"

    def extract_intent(self, text: str) -> Tuple[str, float]:
        q = text.lower().strip()

        # 1. Explicit FAQ / knowledge check
        if any(
            kw in q
            for kw in [
                "how is available container space",
                "co2e",
                "who is responsible",
                "no internet",
                "offline",
                "what happens if cargo is hazardous",
                "imdg",
                "hazard class",
                "shelf life",
                "reefer",
                "how is the recommended container",
                "can two different exporters",
            ]
        ):
            return "FAQ_RAG", 0.94

        # 2. Space check (English & Tamil-English)
        if (
            "how much space" in q
            or "space is left" in q
            or "available space" in q
            or ("space" in q and ("எவ்வளவு" in text or "irukku" in q or "ctr" in q))
        ):
            return "CHECK_CONTAINER_SPACE", 0.96

        # 3. Compatibility check (English & Tamil-English)
        if (
            "travel together" in q
            or "compatible" in q
            or "compatibility" in q
            or "same container" in q
            or "ஒரே container" in text
            or "ரெண்டும்" in text
            or "cargo rendum" in q
        ):
            return "CHECK_COMPATIBILITY", 0.95

        # 4. Track shipment (English & Tamil-English)
        if (
            "status of my shipment" in q
            or "track" in q
            or "where is my shipment" in q
            or "எங்க இருக்கு" in text
            or "enga irukku" in q
            or bool(re.search(r"\bSHP\d+\b", text, re.I))
        ):
            return "TRACK_SHIPMENT", 0.96

        # 5. Route optimization (English & Tamil-English)
        if (
            "cheapest route" in q
            or "fastest route" in q
            or "best route" in q
            or "route from" in q
            or ("route" in q and ("edhu" in q or "optimize" in q or "co2" in q))
        ):
            return "ROUTE_OPTIMIZATION", 0.95

        # 6. Create shipment request (English & Tamil-English)
        if (
            "i want to send" in q
            or "send " in q
            or "ship " in q
            or "அனுப்பணும்" in text
            or "anuppanum" in q
            or bool(re.search(r"\b\d+\s*kg\b", q))
        ):
            return "CREATE_SHIPMENT_REQUEST", 0.93

        # 7. Search container (English & Tamil-English)
        if "container" in q or "venuma" in q or "find" in q:
            return "SEARCH_CONTAINER", 0.91

        # Fallback to FAQ RAG if anything matches
        rag_hits = self.retrieve_rag(text, top_k=1)
        if rag_hits and rag_hits[0]["similarity"] >= 0.15:
            return "FAQ_RAG", 0.78

        return "SEARCH_CONTAINER", 0.60

    @staticmethod
    def _extract_cities(text: str) -> Tuple[Optional[str], Optional[str]]:
        # Handle patterns like "Chennai-ல இருந்து Mumbai-க்கு" or "from X to Y" or "X to Y"
        cleaned = re.sub(r"[-–](?:ல|க்கு|la|kku|il|ku)\b", " ", text, flags=re.I)
        positions: List[Tuple[int, str]] = []
        lower = cleaned.lower()
        for alias, canonical in CITY_ALIASES.items():
            for m in re.finditer(rf"\b{re.escape(alias)}\b", lower):
                positions.append((m.start(), canonical))
        positions.sort(key=lambda x: x[0])
        ordered: List[str] = []
        for _, city in positions:
            if not ordered or ordered[-1] != city:
                ordered.append(city)
        origin = ordered[0] if len(ordered) >= 1 else None
        destination = ordered[1] if len(ordered) >= 2 else None
        return origin, destination

    @staticmethod
    def _extract_cargo_types(text: str) -> List[str]:
        lower = text.lower()
        found: List[Tuple[int, str]] = []
        for kw in CARGO_TYPE_KEYWORDS:
            idx = lower.find(kw)
            if idx != -1:
                # avoid matching "batteries" twice if "batteries (hazardous)" matched
                if not any(abs(idx - f_idx) < 4 for f_idx, _ in found):
                    found.append((idx, kw))
        found.sort(key=lambda x: x[0])
        return [kw for _, kw in found]

    def run_query(
        self,
        db: Session,
        message: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        context = context or {}
        lang = self.detect_language(message)
        intent, confidence = self.extract_intent(message)
        tool_called = INTENT_TO_TOOL[intent]

        origin, destination = self._extract_cities(message)
        if not origin and context.get("origin_city"):
            origin = context["origin_city"]
        if not destination and context.get("destination_city"):
            destination = context["destination_city"]

        ctr_match = re.search(r"\b(CTR\d{4})\b", message, re.I)
        shp_match = re.search(r"\b(SHP\d{6})\b", message, re.I)
        cgo_matches = re.findall(r"\b(CGO\d{6})\b", message, re.I)
        kg_match = re.search(r"(\d+(?:\.\d+)?)\s*kg", message, re.I)

        tool_args: Dict[str, Any] = {}
        tool_result: Dict[str, Any] = {}
        rag_sources: List[Dict[str, Any]] = []

        if intent == "SEARCH_CONTAINER":
            tool_args = {
                "origin_city": origin,
                "destination_city": destination,
                "available_only": True,
            }
            q = db.query(Container).filter(Container.status.in_(["EMPTY", "PARTIALLY_FILLED"]))
            if origin:
                q = q.filter(Container.origin_city.ilike(origin))
            if destination:
                q = q.filter(Container.destination_city.ilike(destination))
            rows = q.order_by(Container.available_space_m3.desc()).limit(5).all()
            tool_result = {
                "count": len(rows),
                "containers": [
                    {
                        "container_id": c.container_id,
                        "container_type": c.container_type,
                        "origin_city": c.origin_city,
                        "destination_city": c.destination_city,
                        "available_space_m3": float(c.available_space_m3 or 0),
                        "temperature_capability": c.temperature_capability,
                        "health_score": float(c.health_score or 0),
                        "status": c.status,
                        "departure_date": str(c.departure_date),
                    }
                    for c in rows
                ],
            }
            if rows:
                top_c = rows[0]
                response_text = (
                    f"Found {len(rows)} available container(s)"
                    + (f" from {origin} to {destination}" if origin and destination else "")
                    + f". Top match: {top_c.container_id} ({top_c.container_type}, "
                    f"{float(top_c.available_space_m3 or 0)} m3 free, health {float(top_c.health_score or 0)}, "
                    f"departs {top_c.departure_date})."
                )
            else:
                response_text = (
                    f"No open containers found in database for {origin or 'any origin'} -> {destination or 'any destination'}."
                )

        elif intent == "CHECK_CONTAINER_SPACE":
            cid = ctr_match.group(1).upper() if ctr_match else context.get("container_id", "CTR0102")
            tool_args = {"container_id": cid}
            ctr = db.query(Container).filter(Container.container_id == cid).first()
            if not ctr:
                tool_result = {"found": False, "container_id": cid}
                response_text = f"Container {cid} was not found in the database."
            else:
                twin = db.query(ContainerDigitalTwin).filter(ContainerDigitalTwin.container_id == cid).first()
                insp = (
                    db.query(ContainerInspection)
                    .filter(ContainerInspection.container_id == cid)
                    .order_by(ContainerInspection.inspection_date.desc())
                    .first()
                )
                verif_req = bool(twin.space_verification_required) if twin else False
                tool_result = {
                    "found": True,
                    "container_id": ctr.container_id,
                    "origin_city": ctr.origin_city,
                    "destination_city": ctr.destination_city,
                    "capacity_m3": float(ctr.capacity_m3 or 0),
                    "available_space_m3": float(ctr.available_space_m3 or 0),
                    "utilization_pct": float(ctr.current_utilization_pct or 0),
                    "status": ctr.status,
                    "space_verification_required": verif_req,
                    "latest_inspection_space_estimated_m3": float(insp.space_estimated_m3) if insp else None,
                }
                verif_msg = (
                    " Note: latest inspection flagged 'Space verification required' due to declared vs AI-estimated space mismatch."
                    if verif_req
                    else ""
                )
                response_text = (
                    f"Container {ctr.container_id} ({ctr.origin_city} -> {ctr.destination_city}, {ctr.status}) "
                    f"has {float(ctr.available_space_m3 or 0)} m3 available out of {float(ctr.capacity_m3 or 0)} m3 "
                    f"({float(ctr.current_utilization_pct or 0)}% utilized).{verif_msg}"
                )

        elif intent == "ROUTE_OPTIMIZATION":
            tool_args = {"origin": origin, "destination": destination, "objective": "cheapest"}
            q = db.query(Route)
            if origin:
                q = q.filter(Route.origin.ilike(origin))
            if destination:
                q = q.filter(Route.destination.ilike(destination))
            routes = q.order_by(Route.avg_cost_inr_per_kg.asc()).all()
            if not routes and origin:
                alt = db.query(Route).filter(Route.origin.ilike(origin)).order_by(Route.avg_cost_inr_per_kg.asc()).limit(3).all()
                tool_result = {
                    "direct_route_found": False,
                    "origin": origin,
                    "destination": destination,
                    "alternative_routes_from_origin": [
                        {
                            "route_id": r.route_id,
                            "origin": r.origin,
                            "destination": r.destination,
                            "modes_available": r.modes_available,
                            "avg_cost_inr_per_kg": float(r.avg_cost_inr_per_kg or 0),
                            "avg_transit_days": float(r.avg_transit_days or 0),
                        }
                        for r in alt
                    ],
                }
                response_text = (
                    f"No direct route entry for {origin} -> {destination} in the routes table. "
                    + (
                        f"Available routes from {origin}: "
                        + ", ".join(f"{r.destination} ({r.modes_available}, INR {r.avg_cost_inr_per_kg}/kg)" for r in alt)
                        if alt
                        else "No routes found from that origin."
                    )
                )
            else:
                tool_result = {
                    "direct_route_found": True,
                    "routes": [
                        {
                            "route_id": r.route_id,
                            "origin": r.origin,
                            "destination": r.destination,
                            "modes_available": r.modes_available,
                            "distance_km": r.distance_km,
                            "avg_transit_days": float(r.avg_transit_days or 0),
                            "avg_cost_inr_per_kg": float(r.avg_cost_inr_per_kg or 0),
                            "port_used": r.port_used,
                            "avg_co2e_kg_per_ton": float(r.avg_co2e_kg_per_ton or 0),
                        }
                        for r in routes
                    ],
                }
                best = routes[0] if routes else None
                response_text = (
                    f"Cheapest route {best.origin} -> {best.destination}: {best.route_id} via {best.modes_available} "
                    f"(INR {float(best.avg_cost_inr_per_kg or 0)}/kg, ~{float(best.avg_transit_days or 0)} days, "
                    f"{best.distance_km} km, port: {best.port_used})."
                    if best
                    else "No routes found."
                )

        elif intent == "TRACK_SHIPMENT":
            sid = shp_match.group(1).upper() if shp_match else context.get("shipment_id")
            tool_args = {"shipment_id": sid or "LATEST_MATCHED"}
            if sid:
                shp = db.query(Shipment).filter(Shipment.shipment_id == sid).first()
            else:
                shp = (
                    db.query(Shipment)
                    .filter(Shipment.route_matched.is_(True))
                    .order_by(Shipment.booking_date.desc(), Shipment.shipment_id.desc())
                    .first()
                )
            if not shp:
                tool_result = {"found": False}
                response_text = f"Shipment {sid or ''} not found."
            else:
                events = (
                    db.query(TrackingEvent)
                    .filter(TrackingEvent.shipment_id == shp.shipment_id)
                    .order_by(TrackingEvent.event_timestamp.desc())
                    .limit(5)
                    .all()
                )
                latest_ev = events[0] if events else None
                tool_result = {
                    "found": True,
                    "shipment_id": shp.shipment_id,
                    "status": shp.status,
                    "container_id": shp.container_id,
                    "cargo_id": shp.cargo_id,
                    "route_matched": shp.route_matched,
                    "latest_event": (
                        {
                            "event_status": latest_ev.event_status,
                            "location": latest_ev.location,
                            "event_timestamp": latest_ev.event_timestamp.isoformat() if latest_ev.event_timestamp else None,
                        }
                        if latest_ev
                        else None
                    ),
                }
                loc_str = f" at {latest_ev.location} ({latest_ev.event_timestamp})" if latest_ev else ""
                response_text = (
                    f"Shipment {shp.shipment_id} (container {shp.container_id}) is currently {shp.status}{loc_str}."
                )

        elif intent == "CHECK_COMPATIBILITY":
            if len(cgo_matches) >= 2:
                ca = db.query(Cargo).filter(Cargo.cargo_id == cgo_matches[0].upper()).first()
                cb = db.query(Cargo).filter(Cargo.cargo_id == cgo_matches[1].upper()).first()
                tool_args = {"cargo_id_a": cgo_matches[0].upper(), "cargo_id_b": cgo_matches[1].upper()}
            else:
                types = self._extract_cargo_types(message)
                t_a = types[0] if len(types) >= 1 else context.get("cargo_type_a", "electronics")
                t_b = types[1] if len(types) >= 2 else context.get("cargo_type_b", "machinery parts")
                ca = db.query(Cargo).filter(Cargo.cargo_type.ilike(f"%{t_a}%")).first()
                cb = db.query(Cargo).filter(Cargo.cargo_type.ilike(f"%{t_b}%")).first()
                tool_args = {"cargo_type_a": t_a, "cargo_type_b": t_b}

            if not ca or not cb:
                tool_result = {"found": False}
                response_text = "Could not find matching cargo profiles in the database to run compatibility check."
            else:
                res = evaluate_compatibility(ca, cb, reject_expired=True)
                tool_result = res.model_dump()
                tool_result["cargo_a_id"] = ca.cargo_id
                tool_result["cargo_a_type"] = ca.cargo_type
                tool_result["cargo_b_id"] = cb.cargo_id
                tool_result["cargo_b_type"] = cb.cargo_type
                response_text = (
                    f"Compatibility between {ca.cargo_type} ({ca.cargo_id}) and {cb.cargo_type} ({cb.cargo_id}): "
                    f"{res.decision} (score {res.compatibility_score}/100). {res.explanation} [{res.advisory_note}]"
                )

        elif intent == "CREATE_SHIPMENT_REQUEST":
            types = self._extract_cargo_types(message)
            cargo_type_kw = types[0] if types else "General Cargo"
            weight_kg = float(kg_match.group(1)) if kg_match else 250.0
            est_vol = round(max(1.0, weight_kg / 55.0), 2)
            orig = origin or "Chennai"
            dest = destination or "Mumbai"
            temp_req = (
                "-18 to -10C"
                if "frozen" in cargo_type_kw
                else ("2 to 8C" if ("dairy" in cargo_type_kw or "pharma" in cargo_type_kw) else "Ambient")
            )
            is_haz = "batteries" in cargo_type_kw or "hazard" in message.lower()

            temp_cargo = SimpleNamespace(
                cargo_id="COPILOT_REQ",
                cargo_type=cargo_type_kw.title(),
                origin_city=orig,
                destination_city=dest,
                volume_m3=est_vol,
                weight_kg=weight_kg,
                temperature_requirement=temp_req,
                remaining_shelf_life_days=60,
                estimated_transit_days=7,
                is_hazardous=is_haz,
                hazard_class="Class 9 - Miscellaneous Dangerous Goods" if is_haz else "None",
                fragility="Medium",
                sharing_preference="OPEN",
            )

            tool_args = {
                "cargo_type": temp_cargo.cargo_type,
                "weight_kg": weight_kg,
                "estimated_volume_m3": est_vol,
                "origin_city": orig,
                "destination_city": dest,
                "temperature_requirement": temp_req,
            }
            rec_out = generate_recommendations(db, temp_cargo, top_k=3)
            tool_result = rec_out
            recs = rec_out.get("recommendations", [])
            if recs:
                best = recs[0]
                response_text = (
                    f"Prepared shipment request for {weight_kg} kg ({est_vol} m3 est.) of {temp_cargo.cargo_type} "
                    f"from {orig} to {dest} (temp: {temp_req}). Top container recommendation: "
                    f"{best['container_id']} ({best['container_type']}, {best['decision']}, "
                    f"overall score {best['overall_score']}/100, est. INR {best['estimated_price_inr']})."
                )
            else:
                response_text = f"Shipment request parsed ({orig} -> {dest}, {weight_kg} kg), but no matching containers are currently open."

        else:  # FAQ_RAG
            rag_sources = self.retrieve_rag(message, top_k=2)
            tool_args = {"query": message}
            tool_result = {"matches": rag_sources}
            if rag_sources:
                top_rag = rag_sources[0]
                response_text = f"{top_rag['content']} (Source: {top_rag['source']})"
            else:
                response_text = (
                    "I can help search containers, check container space, check cargo compatibility, "
                    "optimize routes, track shipments, or answer CargoLink AI platform FAQs."
                )

        if lang == "ta-en":
            response_text = f"[Tamil-English query detected] {response_text}"

        return {
            "query": message,
            "language_detected": lang,
            "intent": intent,
            "confidence": confidence,
            "tool_called": tool_called,
            "tool_args": tool_args,
            "tool_result": tool_result,
            "rag_sources": rag_sources,
            "response_text": response_text,
        }

    def evaluate_datasets(self) -> Dict[str, Any]:
        llm_dir = self.data_dir / "05_LLM_DATA"
        tool_path = llm_dir / "tool_call_dataset.csv"
        multi_path = llm_dir / "multilingual_queries.csv"

        en_total = 0
        en_intent_ok = 0
        en_tool_ok = 0
        with tool_path.open("r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                en_total += 1
                pred_intent, _ = self.extract_intent(row["user_utterance"])
                pred_tool = INTENT_TO_TOOL[pred_intent]
                if pred_intent == row["intent_label"]:
                    en_intent_ok += 1
                if pred_tool == row["tool_called"]:
                    en_tool_ok += 1

        multi_total = 0
        multi_intent_ok = 0
        with multi_path.open("r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                multi_total += 1
                pred_intent, _ = self.extract_intent(row["user_utterance"])
                if pred_intent == row["intent_label"]:
                    multi_intent_ok += 1

        return {
            "english_dataset_rows": en_total,
            "english_intent_accuracy_pct": round(100.0 * en_intent_ok / max(en_total, 1), 2),
            "english_tool_routing_accuracy_pct": round(100.0 * en_tool_ok / max(en_total, 1), 2),
            "multilingual_ta_en_rows": multi_total,
            "multilingual_intent_accuracy_pct": round(100.0 * multi_intent_ok / max(multi_total, 1), 2),
            "rag_documents_loaded": len(self.rag_docs),
            "honesty_note": "Evaluated on synthetic template datasets (05_LLM_DATA); real-world user phrasing is more diverse.",
        }


copilot_engine = CopilotEngine(settings.data_dir)

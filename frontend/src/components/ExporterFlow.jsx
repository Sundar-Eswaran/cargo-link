import { Suspense, lazy, useEffect, useState } from "react";
import { QRCodeSVG } from "qrcode.react";
import { AlertTriangle, CheckCircle2, FileDown, Mic, ShieldAlert, Sparkles } from "lucide-react";
import { apiFetch } from "../api";
import { Badge, Button, Card, EmptyState, Modal, Skeleton, Stepper } from "./ui";

const Container3D = lazy(() => import("./3d/Container3D"));

const CITIES = [
  "Ahmedabad", "Bengaluru", "Chennai", "Coimbatore", "Delhi", "Hyderabad", "Kochi",
  "Kolkata", "Mumbai", "Nagpur", "Pune", "Surat", "Trivandrum", "Tuticorin", "Vizag",
];

const CARGO_TYPES = [
  "Auto Parts", "Batteries (Hazardous)", "Chemicals (Non-Hazard)", "Cotton Yarn",
  "Dairy Products", "Electronics", "Fresh Produce", "Frozen Seafood", "Furniture",
  "Glassware", "Leather Goods", "Machinery Parts", "Packaged Food", "Paints (Hazardous)",
  "Pharmaceuticals", "Plastic Granules", "Rubber Products", "Textiles",
];

const STEPS = [
  "Search",
  "Availability",
  "Cargo Details",
  "Safety Check",
  "Review & Price",
  "Payment",
  "Confirmation",
];

export default function ExporterFlow({ token, user, onTrackShipment, notify }) {
  const [subTab, setSubTab] = useState("wizard"); // wizard | bookings
  const [step, setStep] = useState(0);

  // Step 1: Search + NL Copilot + Voice
  const [search, setSearch] = useState({
    origin_city: "Chennai",
    destination_city: "Mumbai",
    departure_date: "2026-12-20",
    cargo_type: "Electronics",
    weight_kg: 300,
    volume_m3: 4.5,
    temperature_requirement: "Ambient",
    sharing_preference: "OPEN",
  });
  const [nlPrompt, setNlPrompt] = useState("");
  const [voiceActive, setVoiceActive] = useState(false);
  const [voiceLang, setVoiceLang] = useState("en-IN");

  // Step 2: Availability + What-If + 3D Modal
  const [recs, setRecs] = useState(null);
  const [consolidation, setConsolidation] = useState(null);
  const [selectedContainer, setSelectedContainer] = useState(null);
  const [modalTwin, setModalTwin] = useState(null);
  const [whatIf, setWhatIf] = useState(null);

  // Step 3: Full Cargo Details
  const [cargoForm, setCargoForm] = useState({
    manufacturing_date: "2026-11-15",
    expiry_date: "2027-06-15",
    remaining_shelf_life_days: 150,
    estimated_transit_days: 5,
    fragility: "High",
    is_hazardous: false,
    packing_type: "Crated",
    pickup_address: "Ambattur Industrial Estate, Chennai",
    pickup_window: "09:00 - 13:00 IST",
    delivery_address: "Bhiwandi Logistics Park, Mumbai",
    consignee_name: "Arun Logistics Pvt Ltd",
    consignee_phone: "+919840055555",
    consignee_email: "consignee@example.com",
  });
  const [createdCargo, setCreatedCargo] = useState(null);
  const [formErrors, setFormErrors] = useState({});

  // Step 4: Safety Check
  const [safetyResult, setSafetyResult] = useState(null);

  // Step 5: Review & Price
  const [includeInsurance, setIncludeInsurance] = useState(true);
  const [pricingData, setPricingData] = useState(null);

  // Step 6: Payment
  const [paymentMethod, setPaymentMethod] = useState("UPI");
  const [pendingBooking, setPendingBooking] = useState(null);
  const [idempotencyKey, setIdempotencyKey] = useState("");
  const [payState, setPayState] = useState("idle"); // idle | processing | failed | success
  const [payError, setPayError] = useState("");

  // Step 7: Confirmation & My Bookings
  const [confirmedBooking, setConfirmedBooking] = useState(null);
  const [myBookings, setMyBookings] = useState([]);
  const [bookingFilter, setBookingFilter] = useState("ALL");
  const [busy, setBusy] = useState(false);

  async function loadBookings() {
    if (!token) return;
    try {
      const list = await apiFetch("/bookings", { token });
      setMyBookings(list);
    } catch {
      // ignore
    }
  }

  useEffect(() => {
    loadBookings();
  }, [token]);

  function startVoiceInput() {
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRec) {
      notify("Web Speech API not supported in this browser; please type your query.", "error");
      return;
    }
    const rec = new SpeechRec();
    rec.lang = voiceLang;
    rec.interimResults = false;
    setVoiceActive(true);
    rec.onresult = (e) => {
      const transcript = e.results?.[0]?.[0]?.transcript || "";
      setNlPrompt(transcript);
      setVoiceActive(false);
    };
    rec.onerror = () => setVoiceActive(false);
    rec.onend = () => setVoiceActive(false);
    rec.start();
  }

  async function applyCopilotSearch() {
    if (!nlPrompt.trim()) return;
    setBusy(true);
    try {
      const res = await apiFetch("/copilot/query", {
        method: "POST",
        body: { message: nlPrompt },
      });
      const args = res.tool_args || {};
      setSearch((prev) => ({
        ...prev,
        origin_city: args.origin_city || prev.origin_city,
        destination_city: args.destination_city || prev.destination_city,
        weight_kg: args.weight_kg || prev.weight_kg,
        volume_m3: args.estimated_volume_m3 || prev.volume_m3,
        cargo_type: args.cargo_type || prev.cargo_type,
        temperature_requirement: args.temperature_requirement || prev.temperature_requirement,
      }));
      notify(`Copilot (${res.intent}) parsed your query and updated search parameters.`, "success");
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setBusy(false);
    }
  }

  async function runAvailabilitySearch(e) {
    e?.preventDefault();
    setBusy(true);
    try {
      const payloadCargo = {
        exporter_name: user?.exporter_name || "Exporter_197",
        cargo_type: search.cargo_type,
        weight_kg: Number(search.weight_kg),
        volume_m3: Number(search.volume_m3),
        origin_city: search.origin_city,
        destination_city: search.destination_city,
        temperature_requirement: search.temperature_requirement,
        sharing_preference: search.sharing_preference,
        remaining_shelf_life_days: Number(cargoForm.remaining_shelf_life_days),
        estimated_transit_days: Number(cargoForm.estimated_transit_days),
        is_hazardous: search.cargo_type.includes("Hazardous"),
        fragility: cargoForm.fragility,
      };
      const [recRes, consRes, wifRes] = await Promise.all([
        apiFetch("/ai/recommendations", {
          method: "POST",
          body: { cargo: payloadCargo, top_k: 8, include_not_recommended: true },
        }),
        apiFetch("/ai/consolidation/propose", {
          method: "POST",
          body: { cargo: payloadCargo, max_proposals: 3 },
        }),
        apiFetch("/ai/what-if", {
          method: "POST",
          body: {
            origin: search.origin_city,
            destination: search.destination_city,
            weight_kg: Number(search.weight_kg),
            remaining_shelf_life_days: Number(cargoForm.remaining_shelf_life_days),
          },
        }),
      ]);
      setRecs(recRes);
      setConsolidation(consRes);
      setWhatIf(wifRes);
      setStep(1);
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setBusy(false);
    }
  }

  async function open3DModal(containerId) {
    try {
      const twin = await apiFetch(`/containers/${containerId}/digital-twin`);
      setModalTwin(twin);
    } catch (err) {
      notify(err.message, "error");
    }
  }

  function validateCargoDetails() {
    const errs = {};
    if (Number(search.weight_kg) <= 0) errs.weight_kg = "Weight must be > 0 kg";
    if (Number(search.volume_m3) <= 0) errs.volume_m3 = "Volume must be > 0 m3";
    if (!cargoForm.pickup_address.trim()) errs.pickup_address = "Pickup address is required";
    if (!cargoForm.delivery_address.trim()) errs.delivery_address = "Delivery address is required";
    if (!cargoForm.consignee_name.trim()) errs.consignee_name = "Consignee name is required";
    if (!/^\+?\d{8,15}$/.test(cargoForm.consignee_phone.replace(/\s+/g, ""))) {
      errs.consignee_phone = "Enter valid phone number";
    }
    if (!cargoForm.consignee_email.includes("@")) errs.consignee_email = "Valid email required";
    setFormErrors(errs);
    return Object.keys(errs).length === 0;
  }

  async function submitCargoAndSafetyCheck(e) {
    e.preventDefault();
    if (!validateCargoDetails()) return;
    if (!token) {
      notify("Please sign in as Exporter or Admin to create cargo and book.", "error");
      return;
    }
    setBusy(true);
    try {
      const cargo = await apiFetch("/cargo", {
        method: "POST",
        token,
        body: {
          exporter_name: user.exporter_name || user.full_name,
          cargo_type: search.cargo_type,
          weight_kg: Number(search.weight_kg),
          volume_m3: Number(search.volume_m3),
          origin_city: search.origin_city,
          destination_city: search.destination_city,
          temperature_requirement: search.temperature_requirement,
          manufacturing_date: cargoForm.manufacturing_date,
          expiry_date: cargoForm.expiry_date,
          remaining_shelf_life_days: Number(cargoForm.remaining_shelf_life_days),
          estimated_transit_days: Number(cargoForm.estimated_transit_days),
          is_hazardous: cargoForm.is_hazardous || search.cargo_type.includes("Hazardous"),
          fragility: cargoForm.fragility,
          sharing_preference: search.sharing_preference,
          packing_type: cargoForm.packing_type,
          pickup_address: cargoForm.pickup_address,
          pickup_window: cargoForm.pickup_window,
          delivery_address: cargoForm.delivery_address,
          consignee_name: cargoForm.consignee_name,
          consignee_phone: cargoForm.consignee_phone,
          consignee_email: cargoForm.consignee_email,
        },
      });
      setCreatedCargo(cargo);
      const safety = await apiFetch("/ai/safety-check", {
        method: "POST",
        body: { cargo_id: cargo.cargo_id, container_id: selectedContainer.container_id },
      });
      setSafetyResult(safety);
      setStep(3);
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setBusy(false);
    }
  }

  async function goToReviewAndPrice(insOverride = includeInsurance) {
    if (!createdCargo || !selectedContainer) return;
    setBusy(true);
    try {
      const p = await apiFetch(
        `/ai/pricing-hint?cargo_id=${createdCargo.cargo_id}&container_id=${selectedContainer.container_id}&include_insurance=${insOverride}`
      );
      setPricingData(p);
      setStep(4);
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setBusy(false);
    }
  }

  async function startPaymentStep() {
    if (!createdCargo || !selectedContainer) return;
    setBusy(true);
    setPayError("");
    const key = idempotencyKey || `idem-${createdCargo.cargo_id}-${selectedContainer.container_id}`;
    setIdempotencyKey(key);
    try {
      const bkg = await apiFetch("/bookings", {
        method: "POST",
        token,
        body: {
          cargo_id: createdCargo.cargo_id,
          container_id: selectedContainer.container_id,
          include_insurance: includeInsurance,
          payment_method: paymentMethod,
          idempotency_key: key,
        },
      });
      setPendingBooking(bkg);
      setPayState("idle");
      setStep(5);
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setBusy(false);
    }
  }

  async function executePayment(simulateFailure = false) {
    if (!pendingBooking) return;
    setPayState("processing");
    setPayError("");
    try {
      await new Promise((r) => setTimeout(r, 700));
      const res = await apiFetch(`/bookings/${pendingBooking.booking_id}/confirm-payment`, {
        method: "POST",
        token,
        body: {
          razorpay_order_id: pendingBooking.razorpay_order.order_id,
          payment_method: paymentMethod,
          simulate_failure: simulateFailure,
        },
      });
      setPayState("success");
      setConfirmedBooking(res);
      setStep(6);
      await loadBookings();
      notify(`Booking ${res.booking_id} confirmed! SMS notification queued in Outbox.`, "success");
    } catch (err) {
      setPayState("failed");
      setPayError(err.message);
    }
  }

  async function cancelBooking(bookingId) {
    try {
      await apiFetch(`/bookings/${bookingId}/cancel`, { method: "POST", token });
      notify(`Booking ${bookingId} cancelled and container capacity restored.`, "success");
      await loadBookings();
    } catch (err) {
      notify(err.message, "error");
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-display font-bold text-champagne">Exporter Shipping Studio</h1>
          <p className="text-xs text-cream/75">
            Search, inspect 3D space, validate cargo-mix safety, and book shared container space.
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant={subTab === "wizard" ? "primary" : "secondary"} size="sm" onClick={() => setSubTab("wizard")}>
            New Shipment Flow
          </Button>
          <Button variant={subTab === "bookings" ? "primary" : "secondary"} size="sm" onClick={() => { setSubTab("bookings"); loadBookings(); }}>
            My Bookings ({myBookings.length})
          </Button>
        </div>
      </div>

      {subTab === "bookings" ? (
        <Card className="space-y-4">
          <div className="flex flex-wrap justify-between items-center gap-2">
            <h2 className="text-xl font-display font-bold text-champagne">My Bookings</h2>
            <div className="flex gap-1.5">
              {["ALL", "CONFIRMED", "PENDING_PAYMENT", "CANCELLED"].map((st) => (
                <Button
                  key={st}
                  size="sm"
                  variant={bookingFilter === st ? "primary" : "ghost"}
                  onClick={() => setBookingFilter(st)}
                >
                  {st}
                </Button>
              ))}
            </div>
          </div>
          {myBookings.length === 0 ? (
            <EmptyState title="No bookings yet" description="Complete the 7-step shipment wizard to create your first booking." />
          ) : (
            <div className="space-y-2.5">
              {myBookings
                .filter((b) => bookingFilter === "ALL" || b.booking_status === bookingFilter)
                .map((b) => (
                  <div key={b.booking_id} className="p-3.5 rounded-xl bg-espresso-deep/70 border border-champagne/20 flex flex-wrap justify-between items-center gap-3">
                    <div className="space-y-1 text-xs">
                      <div className="flex items-center gap-2">
                        <strong className="text-sm text-champagne">{b.booking_id}</strong>
                        <Badge tone={b.booking_status === "CONFIRMED" ? "sage" : b.booking_status === "CANCELLED" ? "crimson" : "amber"}>
                          {b.booking_status}
                        </Badge>
                        {b.handover_verified && <Badge tone="sage">QR+OTP Handover Done</Badge>}
                      </div>
                      <div className="text-cream/80">
                        Container: {b.container_id} • Cargo: {b.cargo_id} • INR {b.amount_inr} ({b.payment_mode}) • OTP: <code>{b.handover_otp || "N/A"}</code>
                      </div>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      {b.shipment_id && (
                        <Button size="sm" variant="secondary" onClick={() => onTrackShipment(b.shipment_id)}>
                          Track {b.shipment_id}
                        </Button>
                      )}
                      <a
                        href={`/api/bookings/${b.booking_id}/documents/pdf`}
                        target="_blank"
                        rel="noreferrer"
                        className="px-3 py-1.5 rounded-lg text-xs border border-champagne/30 text-champagne hover:bg-mocha/40 inline-flex items-center gap-1"
                      >
                        <FileDown className="w-3.5 h-3.5" /> Draft PDF
                      </a>
                      {b.booking_status !== "CANCELLED" && (
                        <Button size="sm" variant="danger" onClick={() => cancelBooking(b.booking_id)}>
                          Cancel
                        </Button>
                      )}
                    </div>
                  </div>
                ))}
            </div>
          )}
        </Card>
      ) : (
        <>
          <Stepper steps={STEPS} currentStep={step} onStepClick={setStep} />

          {/* STEP 1: SEARCH */}
          {step === 0 && (
            <Card className="space-y-5">
              <div className="p-3.5 rounded-xl bg-espresso-deep/70 border border-champagne/25 space-y-2.5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold text-champagne inline-flex items-center gap-1.5">
                    <Sparkles className="w-4 h-4" /> Natural-Language & Voice Search (English / தமிழ்)
                  </span>
                  <select
                    value={voiceLang}
                    onChange={(e) => setVoiceLang(e.target.value)}
                    aria-label="Voice input language"
                    className="bg-mocha/60 text-champagne text-xs rounded-lg px-2 py-1 border border-champagne/25"
                  >
                    <option value="en-IN">Voice: English (en-IN)</option>
                    <option value="ta-IN">Voice: Tamil (ta-IN)</option>
                  </select>
                </div>
                <div className="flex flex-col sm:flex-row gap-2">
                  <input
                    type="text"
                    value={nlPrompt}
                    onChange={(e) => setNlPrompt(e.target.value)}
                    placeholder="e.g. Chennai-ல இருந்து Mumbai-க்கு 300 kg auto parts அனுப்பணும் or Send 200 kg Frozen Seafood..."
                    className="flex-1 px-3 py-2 rounded-xl bg-espresso border border-champagne/30 text-sm text-cream"
                  />
                  <Button type="button" variant="secondary" onClick={startVoiceInput}>
                    <Mic className={`w-4 h-4 ${voiceActive ? "text-crimson animate-pulse" : ""}`} />
                    {voiceActive ? "Listening..." : "Speak"}
                  </Button>
                  <Button type="button" onClick={applyCopilotSearch} disabled={busy}>
                    Parse with Copilot
                  </Button>
                </div>
              </div>

              <form onSubmit={runAvailabilitySearch} className="grid grid-cols-1 md:grid-cols-4 gap-3.5">
                <div>
                  <label className="block text-xs text-champagne/85 mb-1">Origin City</label>
                  <select
                    value={search.origin_city}
                    onChange={(e) => setSearch({ ...search, origin_city: e.target.value })}
                    className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm"
                  >
                    {CITIES.map((c) => <option key={c}>{c}</option>)}
                  </select>
                </div>
                <div>
                  <label className="block text-xs text-champagne/85 mb-1">Destination City</label>
                  <select
                    value={search.destination_city}
                    onChange={(e) => setSearch({ ...search, destination_city: e.target.value })}
                    className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm"
                  >
                    {CITIES.map((c) => <option key={c}>{c}</option>)}
                  </select>
                </div>
                <div>
                  <label className="block text-xs text-champagne/85 mb-1">Target Departure Date</label>
                  <input
                    type="date"
                    value={search.departure_date}
                    onChange={(e) => setSearch({ ...search, departure_date: e.target.value })}
                    className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs text-champagne/85 mb-1">Cargo Type</label>
                  <select
                    value={search.cargo_type}
                    onChange={(e) => setSearch({ ...search, cargo_type: e.target.value })}
                    className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm"
                  >
                    {CARGO_TYPES.map((t) => <option key={t}>{t}</option>)}
                  </select>
                </div>
                <div>
                  <label className="block text-xs text-champagne/85 mb-1">Weight (kg)</label>
                  <input
                    type="number"
                    value={search.weight_kg}
                    onChange={(e) => setSearch({ ...search, weight_kg: e.target.value })}
                    className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs text-champagne/85 mb-1">Volume (m3)</label>
                  <input
                    type="number"
                    step="0.1"
                    value={search.volume_m3}
                    onChange={(e) => setSearch({ ...search, volume_m3: e.target.value })}
                    className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs text-champagne/85 mb-1">Temperature Requirement</label>
                  <select
                    value={search.temperature_requirement}
                    onChange={(e) => setSearch({ ...search, temperature_requirement: e.target.value })}
                    className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm"
                  >
                    <option>Ambient</option>
                    <option>15 to 25C</option>
                    <option>2 to 8C</option>
                    <option>-18 to -10C</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs text-champagne/85 mb-1">Sharing Preference</label>
                  <select
                    value={search.sharing_preference}
                    onChange={(e) => setSearch({ ...search, sharing_preference: e.target.value })}
                    className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm"
                  >
                    <option value="OPEN">OPEN (Best Savings)</option>
                    <option value="CONTROLLED">CONTROLLED</option>
                    <option value="PRIVATE">PRIVATE (Dedicated)</option>
                  </select>
                </div>
                <div className="md:col-span-4 flex justify-end pt-2">
                  <Button type="submit" size="lg" disabled={busy}>
                    {busy ? "Searching Containers..." : "Check Availability & AI Scores"}
                  </Button>
                </div>
              </form>
            </Card>
          )}

          {/* STEP 2: AVAILABILITY */}
          {step === 1 && (
            <div className="space-y-5">
              <Card className="space-y-4">
                <div className="flex flex-wrap justify-between items-center gap-2">
                  <div>
                    <h2 className="text-xl font-display font-bold text-champagne">
                      Available Containers ({search.origin_city} -&gt; {search.destination_city})
                    </h2>
                    <p className="text-xs text-cream/70">{recs?.advisory_note}</p>
                  </div>
                  <Button variant="ghost" size="sm" onClick={() => setStep(0)}>Edit Search</Button>
                </div>

                {!recs?.recommendations?.length ? (
                  <EmptyState title="No matching containers" description="Try adjusting origin/destination or volume." />
                ) : (
                  <div className="space-y-3">
                    {recs.recommendations.map((r) => (
                      <div key={r.container_id} className="p-4 rounded-xl bg-espresso-deep/75 border border-champagne/20 flex flex-col md:flex-row justify-between gap-4">
                        <div className="space-y-1.5">
                          <div className="flex flex-wrap items-center gap-2">
                            <strong className="text-base text-champagne">{r.container_id}</strong>
                            <Badge tone="neutral">{r.container_type}</Badge>
                            <Badge tone={r.decision === "RECOMMENDED" ? "sage" : "amber"}>
                              {r.decision} • {r.overall_score}/100
                            </Badge>
                            <Badge tone={r.provider_verification_status === "APPROVED" ? "sage" : "amber"}>
                              {r.provider_name} ({r.provider_verification_status})
                            </Badge>
                          </div>
                          <p className="text-xs text-cream/85">{r.explanation}</p>
                          <div className="text-xs text-champagne/80 flex flex-wrap gap-3">
                            <span>Free Space (Declared): <strong>{r.available_space_m3} / {r.capacity_m3} m3</strong></span>
                            <span>Health: <strong>{r.container_health_score}</strong></span>
                            <span>Route Match: <strong>{r.route_match_score}%</strong></span>
                            <span>Compatibility: <strong>{r.compatibility_score}%</strong></span>
                            <span>Est. Freight: <strong>INR {r.estimated_price_inr}</strong></span>
                          </div>
                        </div>
                        <div className="flex flex-row md:flex-col gap-2 shrink-0 justify-center">
                          <Button size="sm" variant="secondary" onClick={() => open3DModal(r.container_id)}>
                            View in 3D
                          </Button>
                          <Button
                            size="sm"
                            disabled={r.status === "FULL" || r.status === "MAINTENANCE"}
                            onClick={() => {
                              setSelectedContainer(r);
                              setStep(2);
                            }}
                          >
                            Select Container
                          </Button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </Card>

              {/* What-If Multimodal Simulator (P0) */}
              {whatIf && (
                <Card className="space-y-3">
                  <div className="flex justify-between items-center">
                    <h3 className="text-lg font-display font-bold text-champagne">What-If Route Mode Simulator</h3>
                    <Badge tone="neutral">{whatIf.estimate_note}</Badge>
                  </div>
                  <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                    {whatIf.scenarios.map((s) => (
                      <div key={s.mode} className="p-3 rounded-xl bg-espresso-deep/70 border border-champagne/20 text-xs space-y-1">
                        <div className="flex justify-between items-center">
                          <strong className="text-champagne">{s.mode}</strong>
                          <Badge tone={s.status === "VIABLE" ? "sage" : s.status === "CONDITIONAL" ? "amber" : "crimson"}>
                            {s.status}
                          </Badge>
                        </div>
                        <div>Est. Cost: INR {s.estimated_cost_inr} • ETA: {s.estimated_eta_days}d</div>
                        <div>Est. CO2e: {s.estimated_co2e_kg} kg • Shelf Margin: {s.shelf_margin_days}d</div>
                        <div className="text-cream/70">{s.reason}</div>
                      </div>
                    ))}
                  </div>
                </Card>
              )}

              {consolidation?.proposals?.length > 0 && (
                <Card className="space-y-2">
                  <h3 className="text-lg font-display font-bold text-champagne">Predictive Consolidation Opportunities</h3>
                  {consolidation.proposals.map((p, i) => (
                    <div key={i} className="p-3 rounded-xl bg-sage/15 border border-sage/40 text-xs space-y-1">
                      <div className="font-semibold text-[#CFE3C4]">
                        {p.container_id} + Partner {p.partner_cargo_id} ({p.partner_cargo_type}) • {p.compatibility_decision} ({p.compatibility_score}/100)
                      </div>
                      <div>{p.explanation}</div>
                      <div className="text-champagne/80">Est. CO2e saved: {p.estimated_co2e_saved_kg} kg ({p.co2e_note})</div>
                    </div>
                  ))}
                </Card>
              )}
            </div>
          )}

          {/* STEP 3: CARGO DETAILS FORM */}
          {step === 2 && (
            <Card className="space-y-4">
              <div className="flex justify-between items-center">
                <h2 className="text-xl font-display font-bold text-champagne">
                  Cargo & Consignee Details (Container {selectedContainer?.container_id})
                </h2>
                <Button variant="ghost" size="sm" onClick={() => setStep(1)}>Back</Button>
              </div>
              <form onSubmit={submitCargoAndSafetyCheck} className="grid grid-cols-1 md:grid-cols-3 gap-3.5">
                <div>
                  <label className="block text-xs text-champagne/85 mb-1">Manufacturing Date</label>
                  <input type="date" value={cargoForm.manufacturing_date} onChange={(e) => setCargoForm({ ...cargoForm, manufacturing_date: e.target.value })} className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm" />
                </div>
                <div>
                  <label className="block text-xs text-champagne/85 mb-1">Expiry Date</label>
                  <input type="date" value={cargoForm.expiry_date} onChange={(e) => setCargoForm({ ...cargoForm, expiry_date: e.target.value })} className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm" />
                </div>
                <div>
                  <label className="block text-xs text-champagne/85 mb-1">Remaining Shelf Life (days)</label>
                  <input type="number" value={cargoForm.remaining_shelf_life_days} onChange={(e) => setCargoForm({ ...cargoForm, remaining_shelf_life_days: e.target.value })} className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm" />
                </div>
                <div>
                  <label className="block text-xs text-champagne/85 mb-1">Fragility</label>
                  <select value={cargoForm.fragility} onChange={(e) => setCargoForm({ ...cargoForm, fragility: e.target.value })} className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm">
                    <option>Low</option><option>Medium</option><option>High</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs text-champagne/85 mb-1">Packing Type</label>
                  <select value={cargoForm.packing_type} onChange={(e) => setCargoForm({ ...cargoForm, packing_type: e.target.value })} className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm">
                    <option>Palletized</option><option>Crated</option><option>Drums</option><option>Cartons</option><option>Insulated Boxes</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs text-champagne/85 mb-1">Pickup Time Window</label>
                  <input value={cargoForm.pickup_window} onChange={(e) => setCargoForm({ ...cargoForm, pickup_window: e.target.value })} className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm" />
                </div>
                <div className="md:col-span-2">
                  <label className="block text-xs text-champagne/85 mb-1">Pickup Address</label>
                  <input value={cargoForm.pickup_address} onChange={(e) => setCargoForm({ ...cargoForm, pickup_address: e.target.value })} className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm" />
                  {formErrors.pickup_address && <p className="text-xs text-[#F7B2A8] mt-1">{formErrors.pickup_address}</p>}
                </div>
                <div>
                  <label className="block text-xs text-champagne/85 mb-1">Consignee Name</label>
                  <input value={cargoForm.consignee_name} onChange={(e) => setCargoForm({ ...cargoForm, consignee_name: e.target.value })} className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm" />
                  {formErrors.consignee_name && <p className="text-xs text-[#F7B2A8] mt-1">{formErrors.consignee_name}</p>}
                </div>
                <div className="md:col-span-2">
                  <label className="block text-xs text-champagne/85 mb-1">Delivery Address</label>
                  <input value={cargoForm.delivery_address} onChange={(e) => setCargoForm({ ...cargoForm, delivery_address: e.target.value })} className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm" />
                </div>
                <div>
                  <label className="block text-xs text-champagne/85 mb-1">Consignee Phone</label>
                  <input value={cargoForm.consignee_phone} onChange={(e) => setCargoForm({ ...cargoForm, consignee_phone: e.target.value })} className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm" />
                  {formErrors.consignee_phone && <p className="text-xs text-[#F7B2A8] mt-1">{formErrors.consignee_phone}</p>}
                </div>
                <div>
                  <label className="block text-xs text-champagne/85 mb-1">Consignee Email</label>
                  <input type="email" value={cargoForm.consignee_email} onChange={(e) => setCargoForm({ ...cargoForm, consignee_email: e.target.value })} className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm" />
                  {formErrors.consignee_email && <p className="text-xs text-[#F7B2A8] mt-1">{formErrors.consignee_email}</p>}
                </div>
                <div className="md:col-span-2 flex items-center">
                  <label className="flex items-center gap-2 text-xs text-cream/85">
                    <input type="checkbox" checked={cargoForm.is_hazardous || search.cargo_type.includes("Hazardous")} onChange={(e) => setCargoForm({ ...cargoForm, is_hazardous: e.target.checked })} />
                    Hazardous cargo flag (auto-blocks shared consolidation; decision-support only)
                  </label>
                </div>
                <div className="md:col-span-3 flex justify-end pt-2">
                  <Button type="submit" size="lg" disabled={busy}>
                    {busy ? "Running Safety Check..." : "Save Cargo & Run Safety Check"}
                  </Button>
                </div>
              </form>
            </Card>
          )}

          {/* STEP 4: SAFETY CHECK */}
          {step === 3 && safetyResult && (
            <Card className="space-y-4">
              <div className="flex flex-wrap justify-between items-center gap-2">
                <h2 className="text-xl font-display font-bold text-champagne">Compatibility & Cargo-Mix Safety Check</h2>
                <Badge tone={safetyResult.decision === "APPROVED" ? "sage" : safetyResult.decision === "CONDITIONAL" ? "amber" : "crimson"}>
                  {safetyResult.decision}
                </Badge>
              </div>
              <div className="space-y-2 text-sm">
                {safetyResult.reasons.map((r, i) => (
                  <div key={i} className="p-3 rounded-xl bg-espresso-deep/75 border border-champagne/20 flex items-start gap-2">
                    {safetyResult.payment_blocked ? (
                      <ShieldAlert className="w-4 h-4 text-[#F7B2A8] shrink-0 mt-0.5" />
                    ) : (
                      <CheckCircle2 className="w-4 h-4 text-[#CFE3C4] shrink-0 mt-0.5" />
                    )}
                    <span>{r}</span>
                  </div>
                ))}
              </div>
              {safetyResult.cargo_mix_risk?.conflicts?.length > 0 && (
                <div className="space-y-2">
                  <h3 className="text-sm font-semibold text-champagne">
                    Cargo-Mix Risk ({safetyResult.cargo_mix_risk.risk_level}, score {safetyResult.cargo_mix_risk.risk_score}/100)
                  </h3>
                  {safetyResult.cargo_mix_risk.conflicts.map((c, idx) => (
                    <div key={idx} className="p-3 rounded-xl bg-crimson/20 border border-crimson/50 text-xs space-y-1">
                      <div className="font-semibold text-[#FFD7D0]">
                        {c.cargo_a_type} vs {c.cargo_b_type} — {c.rule} ({c.severity})
                      </div>
                      <div>{c.why}</div>
                      <div className="text-champagne">Mitigation: {c.mitigation}</div>
                    </div>
                  ))}
                </div>
              )}
              <p className="text-[11px] text-cream/65">{safetyResult.advisory_note}</p>
              <div className="flex justify-between">
                <Button variant="ghost" onClick={() => setStep(1)}>Choose Another Container</Button>
                <Button disabled={safetyResult.payment_blocked || busy} onClick={() => goToReviewAndPrice()}>
                  {safetyResult.payment_blocked ? "Payment Blocked (REJECTED)" : "Proceed to Price Review"}
                </Button>
              </div>
            </Card>
          )}

          {/* STEP 5: REVIEW & PRICE */}
          {step === 4 && pricingData && (
            <Card className="space-y-4">
              <h2 className="text-xl font-display font-bold text-champagne">Review & Itemized Pricing</h2>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
                <div className="p-4 rounded-xl bg-espresso-deep/75 border border-champagne/25 space-y-2 text-sm">
                  <div className="flex justify-between"><span>Base Space & Freight</span><span>INR {pricingData.itemized_price.base_freight_inr}</span></div>
                  <div className="flex justify-between text-[#CFE3C4]"><span>Sharing Discount ({search.sharing_preference})</span><span>- INR {pricingData.itemized_price.sharing_discount_inr}</span></div>
                  <div className="flex justify-between"><span>Handling & Consolidation</span><span>INR {pricingData.itemized_price.handling_inr}</span></div>
                  <div className="flex justify-between items-center">
                    <label className="flex items-center gap-2 text-xs">
                      <input
                        type="checkbox"
                        checked={includeInsurance}
                        onChange={(e) => {
                          setIncludeInsurance(e.target.checked);
                          goToReviewAndPrice(e.target.checked);
                        }}
                      />
                      Include Suggested Transit Insurance (estimate)
                    </label>
                    <span>INR {pricingData.itemized_price.insurance_inr}</span>
                  </div>
                  <div className="flex justify-between"><span>GST (18%)</span><span>INR {pricingData.itemized_price.gst_inr}</span></div>
                  <div className="border-t border-champagne/25 pt-2 flex justify-between text-base font-bold text-champagne">
                    <span>Total Payable</span><span>INR {pricingData.itemized_price.total_inr}</span>
                  </div>
                </div>

                <div className="space-y-3">
                  <div className="p-4 rounded-xl bg-sage/20 border border-sage/45 text-xs space-y-1">
                    <div className="font-semibold text-[#CFE3C4] text-sm">
                      Estimated Savings vs Full Container: INR {pricingData.itemized_price.estimated_savings_inr}
                    </div>
                    <div>{pricingData.itemized_price.note}</div>
                  </div>
                  <div className="p-4 rounded-xl bg-mocha/40 border border-champagne/25 text-xs space-y-1">
                    <div className="font-semibold text-champagne text-sm">
                      Estimated CO2e Saved: {pricingData.estimated_co2e_saved_kg} kg
                    </div>
                    <div>{pricingData.co2_assumption_note}</div>
                  </div>
                  {pricingData.hints?.map((h, i) => (
                    <div key={i} className="p-3 rounded-xl bg-amber-burnt/20 border border-amber-burnt/50 text-xs">
                      <strong className="text-champagne">{h.title}:</strong> {h.detail}
                    </div>
                  ))}
                </div>
              </div>
              <div className="flex justify-between">
                <Button variant="ghost" onClick={() => setStep(3)}>Back</Button>
                <Button onClick={startPaymentStep} disabled={busy}>Proceed to Payment (TEST MODE)</Button>
              </div>
            </Card>
          )}

          {/* STEP 6: PAYMENT */}
          {step === 5 && pendingBooking && (
            <Card className="space-y-4">
              <div className="flex justify-between items-center">
                <h2 className="text-xl font-display font-bold text-champagne">Checkout — TEST MODE</h2>
                <Badge tone="amber">{pendingBooking.payment_mode} • TEST MODE ONLY</Badge>
              </div>
              <div className="text-sm text-cream/85">
                Booking <strong>{pendingBooking.booking_id}</strong> • Order <code>{pendingBooking.razorpay_order?.order_id}</code> • Amount <strong>INR {pendingBooking.amount_inr}</strong>
              </div>
              <div className="flex gap-2">
                {["UPI", "CARD", "NETBANKING"].map((m) => (
                  <Button key={m} size="sm" variant={paymentMethod === m ? "primary" : "secondary"} onClick={() => setPaymentMethod(m)}>
                    {m} (TEST)
                  </Button>
                ))}
              </div>
              <div className="p-4 rounded-xl bg-espresso-deep/80 border border-champagne/25 text-xs space-y-2">
                {paymentMethod === "UPI" && <div>UPI VPA (TEST): <code>cargolink.test@okicici</code></div>}
                {paymentMethod === "CARD" && <div>Test Card: <code>4111 •••• •••• 1111</code> • Exp <code>12/29</code> • CVV <code>123</code></div>}
                {paymentMethod === "NETBANKING" && <div>Simulated Bank: <code>HDFC Sandbox Test Bank</code></div>}
              </div>
              {payError && (
                <div className="p-3 rounded-xl bg-crimson/25 border border-crimson text-xs text-[#FFD7D0] flex items-center gap-2">
                  <AlertTriangle className="w-4 h-4 shrink-0" /> {payError}
                </div>
              )}
              <div className="flex flex-wrap gap-3">
                <Button disabled={payState === "processing"} onClick={() => executePayment(false)}>
                  {payState === "processing" ? "Processing Sandbox Payment..." : `Pay INR ${pendingBooking.amount_inr} (Success)`}
                </Button>
                <Button variant="danger" disabled={payState === "processing"} onClick={() => executePayment(true)}>
                  Simulate Failure & Test Retry
                </Button>
              </div>
            </Card>
          )}

          {/* STEP 7: CONFIRMATION */}
          {step === 6 && confirmedBooking && (
            <Card className="space-y-5">
              <div className="flex flex-wrap justify-between items-center gap-3">
                <div>
                  <Badge tone="sage">Booking Confirmed • SMS Queued</Badge>
                  <h2 className="text-2xl font-display font-bold text-champagne mt-1">
                    {confirmedBooking.booking_id} — Shipment {confirmedBooking.shipment_id}
                  </h2>
                </div>
                <div className="flex gap-2">
                  <a
                    href={`/api/bookings/${confirmedBooking.booking_id}/documents/pdf`}
                    target="_blank"
                    rel="noreferrer"
                    className="px-4 py-2 rounded-xl text-sm bg-mocha text-champagne border border-champagne/30 inline-flex items-center gap-2"
                  >
                    <FileDown className="w-4 h-4" /> Download Draft Invoice / Packing List PDF
                  </a>
                  <Button onClick={() => onTrackShipment(confirmedBooking.shipment_id)}>
                    Track Shipment Live
                  </Button>
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-6 items-center">
                <div className="p-4 rounded-xl bg-cream text-espresso-deep flex items-center gap-4 w-fit">
                  <QRCodeSVG value={confirmedBooking.qr_token || confirmedBooking.booking_id} size={112} />
                  <div className="text-xs space-y-1">
                    <div className="font-bold text-sm">QR Pickup Handover Pass</div>
                    <div>Token: <code>{confirmedBooking.qr_token}</code></div>
                    <div>6-Digit Handover OTP: <strong className="text-base">{confirmedBooking.handover_otp}</strong></div>
                    <div className="text-[11px] text-mocha">Show to carrier at pickup to log handover in Digital Twin.</div>
                  </div>
                </div>
                <div className="text-xs space-y-2 text-cream/85">
                  <div>Payment Ref: <code>{confirmedBooking.razorpay_payment_id}</code> ({confirmedBooking.payment_mode})</div>
                  <div>Container: <strong>{confirmedBooking.container_id}</strong> • Route Matched: <strong>{String(confirmedBooking.route_matched)}</strong></div>
                  <div>Initial Timeline Stage: <Badge tone="gold">{confirmedBooking.shipment_status}</Badge></div>
                  <div className="text-champagne/80">Check the SMS Outbox (demo) tab to view the confirmation SMS sent in English.</div>
                </div>
              </div>
            </Card>
          )}
        </>
      )}

      {/* 3D MODAL */}
      <Modal
        open={Boolean(modalTwin)}
        onClose={() => setModalTwin(null)}
        title={`3D Space & Inspection Twin — ${modalTwin?.container_id || ""}`}
      >
        {modalTwin && (
          <div className="space-y-3">
            <Suspense fallback={<Skeleton className="h-80" />}>
              <Container3D
                containerId={modalTwin.container_id}
                containerType={modalTwin.container_type}
                capacityM3={modalTwin.twin_state.capacity_m3}
                availableSpaceM3={modalTwin.twin_state.available_space_m3}
                utilizationPct={modalTwin.twin_state.utilization_pct}
                healthScore={modalTwin.twin_state.health_score}
                lastInspection={modalTwin.latest_inspection}
                cargoBlocks={modalTwin.cargo_blocks_3d}
                damageHotspots={modalTwin.damage_hotspots_3d}
                riskyCargoIds={modalTwin.cargo_mix_risk?.risky_cargo_ids || []}
              />
            </Suspense>
            {modalTwin.latest_inspection?.space_verification_required && (
              <div className="p-3 rounded-xl bg-crimson/25 border border-crimson text-xs text-[#FFD7D0]">
                Space verification required: AI estimated {modalTwin.latest_inspection.space_estimated_m3} m3 vs declared {modalTwin.latest_inspection.space_provider_declared_m3} m3.
              </div>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
}

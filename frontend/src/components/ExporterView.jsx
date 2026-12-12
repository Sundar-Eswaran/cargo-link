import { useEffect, useState } from "react";
import { apiFetch } from "../api";

const CITIES = [
  "Chennai", "Mumbai", "Delhi", "Bengaluru", "Coimbatore", "Tuticorin",
  "Kochi", "Hyderabad", "Pune", "Surat", "Ahmedabad", "Kolkata", "Nagpur", "Vizag", "Trivandrum",
];

const PIPELINE = [
  "BOOKED", "LOADING", "PICKED_UP", "IN_TRANSIT",
  "AT_PORT", "ON_VESSEL", "DESTINATION_PORT", "LAST_MILE", "DELIVERED",
];

export default function ExporterView({ token, user }) {
  const [form, setForm] = useState({
    exporter_name: user.exporter_name || user.full_name,
    cargo_type: "Auto Parts",
    weight_kg: 300,
    volume_m3: 4.5,
    origin_city: "Tuticorin",
    destination_city: "Surat",
    temperature_requirement: "Ambient",
    remaining_shelf_life_days: 150,
    estimated_transit_days: 6,
    is_hazardous: false,
    fragility: "Medium",
    sharing_preference: "OPEN",
  });

  const [createdCargo, setCreatedCargo] = useState(null);
  const [recs, setRecs] = useState(null);
  const [consolidation, setConsolidation] = useState(null);
  const [pendingBooking, setPendingBooking] = useState(null);
  const [confirmedBooking, setConfirmedBooking] = useState(null);
  const [trackId, setTrackId] = useState("");
  const [trackingData, setTrackingData] = useState(null);
  const [myBookings, setMyBookings] = useState([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function loadBookings() {
    try {
      const b = await apiFetch("/bookings", { token });
      setMyBookings(b);
    } catch {
      // ignore
    }
  }

  useEffect(() => {
    loadBookings();
  }, []);

  async function handleCreateAndRecommend(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    setPendingBooking(null);
    setConfirmedBooking(null);
    try {
      const cargo = await apiFetch("/cargo", {
        method: "POST",
        token,
        body: {
          ...form,
          weight_kg: Number(form.weight_kg),
          volume_m3: Number(form.volume_m3),
          remaining_shelf_life_days: Number(form.remaining_shelf_life_days),
          estimated_transit_days: Number(form.estimated_transit_days),
        },
      });
      setCreatedCargo(cargo);
      const [recRes, consRes] = await Promise.all([
        apiFetch("/ai/recommendations", {
          method: "POST",
          body: { cargo_id: cargo.cargo_id, top_k: 5, include_not_recommended: true },
        }),
        apiFetch("/ai/consolidation/propose", {
          method: "POST",
          body: { cargo_id: cargo.cargo_id, max_proposals: 3 },
        }),
      ]);
      setRecs(recRes);
      setConsolidation(consRes);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function startBooking(containerId) {
    if (!createdCargo) return;
    setError("");
    setBusy(true);
    try {
      const bkg = await apiFetch("/bookings", {
        method: "POST",
        token,
        body: { cargo_id: createdCargo.cargo_id, container_id: containerId },
      });
      setPendingBooking(bkg);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function confirmSandboxPayment() {
    if (!pendingBooking) return;
    setError("");
    setBusy(true);
    try {
      const res = await apiFetch(`/bookings/${pendingBooking.booking_id}/confirm-payment`, {
        method: "POST",
        token,
        body: { razorpay_order_id: pendingBooking.razorpay_order.order_id },
      });
      setConfirmedBooking(res);
      setPendingBooking(null);
      setTrackId(res.shipment_id);
      await fetchTracking(res.shipment_id);
      await loadBookings();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function fetchTracking(sid) {
    if (!sid) return;
    setError("");
    try {
      const data = await apiFetch(`/tracking/${sid}`);
      setTrackingData(data);
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="space-y-6">
      {error && (
        <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-sm text-red-700">{error}</div>
      )}

      {/* Step 1: Create Cargo Request */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-4">
        <h2 className="text-lg font-semibold">1. Create Cargo Request & Get AI Recommendations</h2>
        <form onSubmit={handleCreateAndRecommend} className="grid grid-cols-1 md:grid-cols-4 gap-3">
          <div>
            <label className="block text-xs text-slate-600 mb-1">Cargo Type</label>
            <input
              value={form.cargo_type}
              onChange={(e) => setForm({ ...form, cargo_type: e.target.value })}
              className="w-full px-2.5 py-1.5 border rounded-lg text-sm"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-600 mb-1">Origin City</label>
            <select
              value={form.origin_city}
              onChange={(e) => setForm({ ...form, origin_city: e.target.value })}
              className="w-full px-2.5 py-1.5 border rounded-lg text-sm"
            >
              {CITIES.map((c) => <option key={c}>{c}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs text-slate-600 mb-1">Destination City</label>
            <select
              value={form.destination_city}
              onChange={(e) => setForm({ ...form, destination_city: e.target.value })}
              className="w-full px-2.5 py-1.5 border rounded-lg text-sm"
            >
              {CITIES.map((c) => <option key={c}>{c}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs text-slate-600 mb-1">Temperature</label>
            <select
              value={form.temperature_requirement}
              onChange={(e) => setForm({ ...form, temperature_requirement: e.target.value })}
              className="w-full px-2.5 py-1.5 border rounded-lg text-sm"
            >
              <option>Ambient</option>
              <option>15 to 25C</option>
              <option>2 to 8C</option>
              <option>-18 to -10C</option>
            </select>
          </div>
          <div>
            <label className="block text-xs text-slate-600 mb-1">Weight (kg)</label>
            <input
              type="number"
              value={form.weight_kg}
              onChange={(e) => setForm({ ...form, weight_kg: e.target.value })}
              className="w-full px-2.5 py-1.5 border rounded-lg text-sm"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-600 mb-1">Volume (m3)</label>
            <input
              type="number"
              step="0.1"
              value={form.volume_m3}
              onChange={(e) => setForm({ ...form, volume_m3: e.target.value })}
              className="w-full px-2.5 py-1.5 border rounded-lg text-sm"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-600 mb-1">Shelf Life (days)</label>
            <input
              type="number"
              value={form.remaining_shelf_life_days}
              onChange={(e) => setForm({ ...form, remaining_shelf_life_days: e.target.value })}
              className="w-full px-2.5 py-1.5 border rounded-lg text-sm"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-600 mb-1">Sharing Mode</label>
            <select
              value={form.sharing_preference}
              onChange={(e) => setForm({ ...form, sharing_preference: e.target.value })}
              className="w-full px-2.5 py-1.5 border rounded-lg text-sm"
            >
              <option>OPEN</option>
              <option>CONTROLLED</option>
              <option>PRIVATE</option>
            </select>
          </div>
          <div className="md:col-span-4 flex items-center justify-between pt-2">
            <label className="flex items-center gap-2 text-xs text-slate-700">
              <input
                type="checkbox"
                checked={form.is_hazardous}
                onChange={(e) => setForm({ ...form, is_hazardous: e.target.checked })}
              />
              Hazardous cargo (never auto-consolidated; decision-support only)
            </label>
            <button
              type="submit"
              disabled={busy}
              className="px-4 py-2 bg-indigo-600 text-white rounded-lg text-sm font-medium hover:bg-indigo-700 disabled:opacity-50"
            >
              {busy ? "Evaluating..." : "Create Cargo & Recommend Containers"}
            </button>
          </div>
        </form>
      </div>

      {/* Step 2: AI Recommendations + Consolidation */}
      {recs && (
        <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-4">
          <div className="flex flex-wrap justify-between items-center gap-2">
            <h2 className="text-lg font-semibold">
              2. AI Container Recommendations for {createdCargo?.cargo_id} ({recs.route})
            </h2>
            <span className="text-xs text-slate-500">{recs.advisory_note}</span>
          </div>

          <div className="grid grid-cols-1 gap-3">
            {recs.recommendations.map((r) => (
              <div key={r.container_id} className="border border-slate-200 rounded-lg p-3.5 flex flex-col md:flex-row justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-semibold text-slate-900">{r.container_id}</span>
                    <span className="text-xs px-2 py-0.5 bg-slate-100 rounded">{r.container_type}</span>
                    <span className={`text-xs px-2 py-0.5 rounded font-medium ${
                      r.decision === "RECOMMENDED" ? "bg-emerald-100 text-emerald-800" : "bg-amber-100 text-amber-800"
                    }`}>
                      {r.decision} ({r.overall_score}/100)
                    </span>
                    <span className="text-xs text-slate-500">
                      {r.provider_name} ({r.provider_verification_status})
                    </span>
                  </div>
                  <p className="text-xs text-slate-700">{r.explanation}</p>
                  <div className="text-xs text-slate-500">
                    Space: {r.available_space_m3} / {r.capacity_m3} m3 | Temp: {r.temperature_capability} | Est. Price: INR {r.estimated_price_inr}
                  </div>
                </div>
                <div className="flex items-center">
                  <button
                    type="button"
                    disabled={busy || r.status === "FULL" || r.status === "MAINTENANCE"}
                    onClick={() => startBooking(r.container_id)}
                    className="px-3.5 py-2 bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg text-xs font-medium disabled:opacity-40 whitespace-nowrap"
                  >
                    Book Container
                  </button>
                </div>
              </div>
            ))}
          </div>

          {consolidation?.proposals?.length > 0 && (
            <div className="pt-3 border-t border-slate-200 space-y-2">
              <h3 className="text-sm font-semibold text-slate-800">Predictive Consolidation Matches</h3>
              {consolidation.proposals.map((p, i) => (
                <div key={i} className="p-3 bg-indigo-50 border border-indigo-200 rounded-lg text-xs space-y-1">
                  <div className="font-medium text-indigo-950">
                    {p.container_id} + Partner {p.partner_cargo_id} ({p.partner_cargo_type}) — Compatibility: {p.compatibility_decision} ({p.compatibility_score}/100)
                  </div>
                  <div className="text-indigo-900">{p.explanation}</div>
                  <div className="text-indigo-700">
                    Est. CO2e saved: {p.estimated_co2e_saved_kg} kg ({p.co2e_note})
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Step 3: Razorpay Sandbox Modal/Card */}
      {pendingBooking && (
        <div className="bg-amber-50 border border-amber-300 rounded-xl p-5 space-y-3">
          <h2 className="text-lg font-semibold text-amber-950">3. Razorpay TEST / Sandbox Payment</h2>
          <p className="text-sm text-amber-900">
            Booking <strong>{pendingBooking.booking_id}</strong> | Order ID:{" "}
            <code>{pendingBooking.razorpay_order.order_id}</code> | Amount: <strong>INR {pendingBooking.amount_inr}</strong>
          </p>
          <button
            type="button"
            disabled={busy}
            onClick={confirmSandboxPayment}
            className="px-4 py-2 bg-amber-600 hover:bg-amber-700 text-white rounded-lg text-sm font-medium"
          >
            {busy ? "Processing Sandbox Payment..." : "Confirm Razorpay Sandbox Payment"}
          </button>
        </div>
      )}

      {confirmedBooking && (
        <div className="bg-emerald-50 border border-emerald-300 rounded-xl p-4 text-sm text-emerald-900">
          Booking <strong>{confirmedBooking.booking_id}</strong> confirmed! Payment ID:{" "}
          <code>{confirmedBooking.razorpay_payment_id}</code> | Shipment:{" "}
          <strong>{confirmedBooking.shipment_id}</strong> ({confirmedBooking.shipment_status}).
        </div>
      )}

      {/* Step 4: Track Shipment */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
          <h2 className="text-lg font-semibold">4. Track Shipment</h2>
          <div className="flex gap-2">
            <input
              type="text"
              value={trackId}
              onChange={(e) => setTrackId(e.target.value)}
              placeholder="e.g. SHP000001"
              className="px-3 py-1.5 border rounded-lg text-sm"
            />
            <button
              type="button"
              onClick={() => fetchTracking(trackId)}
              className="px-3.5 py-1.5 bg-slate-800 text-white rounded-lg text-sm"
            >
              Track
            </button>
          </div>
        </div>

        {myBookings.length > 0 && (
          <div className="flex flex-wrap gap-2 text-xs">
            <span className="text-slate-500 py-1">Recent bookings:</span>
            {myBookings.slice(0, 5).map((b) => (
              b.shipment_id && (
                <button
                  key={b.booking_id}
                  type="button"
                  onClick={() => {
                    setTrackId(b.shipment_id);
                    fetchTracking(b.shipment_id);
                  }}
                  className="px-2.5 py-1 bg-slate-100 hover:bg-indigo-100 rounded"
                >
                  {b.shipment_id} ({b.booking_status})
                </button>
              )
            ))}
          </div>
        )}

        {trackingData && (
          <div className="space-y-3 pt-2">
            <div className="text-sm">
              <strong>{trackingData.shipment_id}</strong> — Status:{" "}
              <span className="px-2 py-0.5 bg-indigo-100 text-indigo-800 rounded font-medium">
                {trackingData.current_status}
              </span>{" "}
              (route_matched: {String(trackingData.route_matched)})
            </div>
            <div className="grid grid-cols-3 sm:grid-cols-9 gap-1.5">
              {PIPELINE.map((st, idx) => {
                const activeIdx = PIPELINE.indexOf(trackingData.current_status);
                const done = idx <= activeIdx;
                return (
                  <div
                    key={st}
                    className={`p-1.5 rounded text-center text-[10px] font-medium ${
                      done ? "bg-emerald-600 text-white" : "bg-slate-100 text-slate-500"
                    }`}
                  >
                    {st}
                  </div>
                );
              })}
            </div>
            <div className="text-xs text-slate-600 space-y-1">
              {trackingData.events.map((ev) => (
                <div key={ev.event_id} className="flex justify-between border-b border-slate-100 py-1">
                  <span>{ev.event_status} — {ev.location}</span>
                  <span>{ev.event_timestamp}</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

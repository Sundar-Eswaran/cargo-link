import { useEffect, useState } from "react";
import { apiFetch } from "../api";

const PIPELINE = [
  "BOOKED", "LOADING", "PICKED_UP", "IN_TRANSIT",
  "AT_PORT", "ON_VESSEL", "DESTINATION_PORT", "LAST_MILE", "DELIVERED",
];

export default function ProviderView({ token, user }) {
  const providerId = user.provider_id || "PRV0001";
  const [containers, setContainers] = useState([]);
  const [bookings, setBookings] = useState([]);
  const [inspections, setInspections] = useState([]);
  const [twin, setTwin] = useState(null);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const [newCtr, setNewCtr] = useState({
    container_type: "40ft Standard",
    capacity_m3: 67,
    current_utilization_pct: 15,
    origin_city: "Chennai",
    destination_city: "Mumbai",
    departure_date: "2026-12-22",
    temperature_capability: "Ambient",
  });

  const [inspForm, setInspForm] = useState({
    container_id: "CTR0001",
    space_provider_declared_m3: 30,
    inspection_mode: "Online-Sync",
    imageFile: null,
  });

  async function refreshAll() {
    try {
      const [ctrs, bkgs, insps] = await Promise.all([
        apiFetch(`/containers?provider_id=${providerId}&limit=50`),
        apiFetch(`/bookings?provider_id=${providerId}&limit=30`, { token }),
        apiFetch(`/inspections?limit=15`),
      ]);
      setContainers(ctrs);
      setBookings(bkgs);
      setInspections(insps);
      if (ctrs.length > 0 && !ctrs.find((c) => c.container_id === inspForm.container_id)) {
        setInspForm((f) => ({ ...f, container_id: ctrs[0].container_id }));
      }
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    refreshAll();
  }, []);

  async function handleRegisterContainer(e) {
    e.preventDefault();
    setError("");
    setMessage("");
    try {
      const created = await apiFetch("/containers", {
        method: "POST",
        token,
        body: {
          ...newCtr,
          provider_id: providerId,
          capacity_m3: Number(newCtr.capacity_m3),
          current_utilization_pct: Number(newCtr.current_utilization_pct),
        },
      });
      setMessage(`Registered container ${created.container_id} (${created.origin_city} -> ${created.destination_city}).`);
      await refreshAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleSubmitInspection(e) {
    e.preventDefault();
    setError("");
    setMessage("");
    try {
      const fd = new FormData();
      fd.append("container_id", inspForm.container_id);
      fd.append("space_provider_declared_m3", String(inspForm.space_provider_declared_m3));
      fd.append("inspection_mode", inspForm.inspection_mode);
      if (inspForm.imageFile) {
        fd.append("image", inspForm.imageFile);
      }
      const res = await apiFetch("/inspections", {
        method: "POST",
        token,
        body: fd,
        isForm: true,
      });
      setMessage(
        `Inspection ${res.inspection_id}: ${res.result} (damage=${res.damage_detected}, ${res.flag_message})`
      );
      await loadTwin(inspForm.container_id);
      await refreshAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function loadTwin(cid) {
    try {
      const t = await apiFetch(`/containers/${cid}/digital-twin`);
      setTwin(t);
    } catch (err) {
      setError(err.message);
    }
  }

  async function advanceShipment(shipmentId) {
    setError("");
    setMessage("");
    try {
      const trk = await apiFetch(`/tracking/${shipmentId}`);
      const idx = PIPELINE.indexOf(trk.current_status);
      if (idx === -1 || idx + 1 >= PIPELINE.length) {
        setMessage(`Shipment ${shipmentId} is already ${trk.current_status}.`);
        return;
      }
      const nextStatus = PIPELINE[idx + 1];
      const res = await apiFetch(`/shipments/${shipmentId}/status`, {
        method: "PATCH",
        token,
        body: { next_status: nextStatus },
      });
      setMessage(`Shipment ${shipmentId} moved ${res.previous_status} -> ${res.current_status}.`);
      await refreshAll();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="space-y-6">
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-sm text-red-700">{error}</div>}
      {message && <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-lg text-sm text-emerald-800">{message}</div>}

      {/* Register Container */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-4">
        <h2 className="text-lg font-semibold">1. Register Container ({providerId})</h2>
        <form onSubmit={handleRegisterContainer} className="grid grid-cols-1 md:grid-cols-4 gap-3">
          <select
            value={newCtr.container_type}
            onChange={(e) => setNewCtr({ ...newCtr, container_type: e.target.value })}
            className="px-2.5 py-1.5 border rounded-lg text-sm"
          >
            <option>20ft Standard</option>
            <option>40ft Standard</option>
            <option>40ft High Cube</option>
            <option>Reefer 20ft</option>
            <option>Reefer 40ft</option>
          </select>
          <input
            value={newCtr.origin_city}
            onChange={(e) => setNewCtr({ ...newCtr, origin_city: e.target.value })}
            placeholder="Origin City"
            className="px-2.5 py-1.5 border rounded-lg text-sm"
          />
          <input
            value={newCtr.destination_city}
            onChange={(e) => setNewCtr({ ...newCtr, destination_city: e.target.value })}
            placeholder="Destination City"
            className="px-2.5 py-1.5 border rounded-lg text-sm"
          />
          <input
            type="date"
            value={newCtr.departure_date}
            onChange={(e) => setNewCtr({ ...newCtr, departure_date: e.target.value })}
            className="px-2.5 py-1.5 border rounded-lg text-sm"
          />
          <input
            type="number"
            value={newCtr.capacity_m3}
            onChange={(e) => setNewCtr({ ...newCtr, capacity_m3: e.target.value })}
            placeholder="Capacity m3"
            className="px-2.5 py-1.5 border rounded-lg text-sm"
          />
          <input
            type="number"
            value={newCtr.current_utilization_pct}
            onChange={(e) => setNewCtr({ ...newCtr, current_utilization_pct: e.target.value })}
            placeholder="Utilization %"
            className="px-2.5 py-1.5 border rounded-lg text-sm"
          />
          <select
            value={newCtr.temperature_capability}
            onChange={(e) => setNewCtr({ ...newCtr, temperature_capability: e.target.value })}
            className="px-2.5 py-1.5 border rounded-lg text-sm"
          >
            <option>Ambient</option>
            <option>Controlled (-18 to 8C)</option>
          </select>
          <button type="submit" className="px-4 py-1.5 bg-indigo-600 text-white rounded-lg text-sm font-medium hover:bg-indigo-700">
            Register Container
          </button>
        </form>

        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="text-slate-500 border-b">
              <tr>
                <th className="py-1.5">ID</th><th>Type</th><th>Route</th><th>Free m3</th><th>Health</th><th>Status</th><th>Twin</th>
              </tr>
            </thead>
            <tbody>
              {containers.map((c) => (
                <tr key={c.container_id} className="border-b border-slate-100">
                  <td className="py-1.5 font-medium">{c.container_id}</td>
                  <td>{c.container_type}</td>
                  <td>{c.origin_city} -&gt; {c.destination_city}</td>
                  <td>{c.available_space_m3} / {c.capacity_m3}</td>
                  <td>{c.health_score}</td>
                  <td>{c.status}</td>
                  <td>
                    <button
                      type="button"
                      onClick={() => loadTwin(c.container_id)}
                      className="text-indigo-600 hover:underline"
                    >
                      Inspect Twin
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* Submit Inspection + Digital Twin */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-3">
          <h2 className="text-lg font-semibold">2. Edge AI Container Inspection</h2>
          <p className="text-xs text-slate-500">
            Stub/heuristic Edge AI inference (decision support only; not certified dimensional measurement).
          </p>
          <form onSubmit={handleSubmitInspection} className="space-y-3">
            <div className="grid grid-cols-2 gap-2">
              <input
                value={inspForm.container_id}
                onChange={(e) => setInspForm({ ...inspForm, container_id: e.target.value })}
                placeholder="Container ID (e.g. CTR0001)"
                className="px-2.5 py-1.5 border rounded-lg text-sm"
              />
              <input
                type="number"
                step="0.1"
                value={inspForm.space_provider_declared_m3}
                onChange={(e) => setInspForm({ ...inspForm, space_provider_declared_m3: e.target.value })}
                placeholder="Declared Space (m3)"
                className="px-2.5 py-1.5 border rounded-lg text-sm"
              />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <select
                value={inspForm.inspection_mode}
                onChange={(e) => setInspForm({ ...inspForm, inspection_mode: e.target.value })}
                className="px-2.5 py-1.5 border rounded-lg text-sm"
              >
                <option>Online-Sync</option>
                <option>Offline-Edge</option>
              </select>
              <input
                type="file"
                accept="image/*"
                onChange={(e) => setInspForm({ ...inspForm, imageFile: e.target.files?.[0] || null })}
                className="text-xs"
              />
            </div>
            <button type="submit" className="px-4 py-2 bg-indigo-600 text-white rounded-lg text-sm font-medium">
              Run Inspection & Sync Twin
            </button>
          </form>

          <div className="pt-2 space-y-1.5 max-h-56 overflow-y-auto">
            {inspections.slice(0, 6).map((ins) => (
              <div key={ins.inspection_id} className="text-xs p-2 bg-slate-50 rounded border border-slate-200 flex justify-between">
                <span>
                  <strong>{ins.inspection_id}</strong> ({ins.container_id}) — {ins.result}, dmg: {ins.damage_detected}
                  {ins.space_verification_required && (
                    <span className="ml-2 px-1.5 py-0.5 bg-red-100 text-red-700 rounded">Space verification required</span>
                  )}
                </span>
                <span>est {ins.space_estimated_m3} vs decl {ins.space_provider_declared_m3} m3</span>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-3">
          <div className="flex justify-between items-center">
            <h2 className="text-lg font-semibold">Live Digital Twin View</h2>
            <button
              type="button"
              onClick={() => loadTwin(inspForm.container_id)}
              className="text-xs px-3 py-1 bg-slate-100 rounded hover:bg-slate-200"
            >
              Load {inspForm.container_id}
            </button>
          </div>
          {twin ? (
            <div className="text-xs space-y-2">
              <div className="p-2.5 bg-slate-50 rounded border">
                <strong>{twin.container_id}</strong> ({twin.container_type}) —{" "}
                {twin.twin_state.location} -&gt; {twin.twin_state.destination} | Health: {twin.twin_state.health_score} | Free:{" "}
                {twin.twin_state.available_space_m3} m3 | Last Inspection: {twin.twin_state.last_inspection_result}
                {twin.twin_state.space_verification_required && (
                  <span className="ml-2 px-1.5 py-0.5 bg-red-100 text-red-700 rounded font-medium">
                    Space verification required
                  </span>
                )}
              </div>
              {twin.latest_iot_reading && (
                <div className="p-2.5 bg-blue-50 rounded border border-blue-200">
                  Latest IoT ({twin.latest_iot_reading.reading_id}): Temp {twin.latest_iot_reading.temperature_c}C,
                  Humidity {twin.latest_iot_reading.humidity_pct}%, Shock {twin.latest_iot_reading.shock_g}g,
                  Anomaly: {String(twin.latest_iot_reading.anomaly_flag)}
                </div>
              )}
              <div className="text-slate-600">
                Active route-matched shipments: {twin.active_shipments.length}
              </div>
            </div>
          ) : (
            <p className="text-xs text-slate-500">Click "Inspect Twin" or "Load" to view merged Digital Twin state.</p>
          )}
        </div>
      </div>

      {/* Bookings */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-3">
        <h2 className="text-lg font-semibold">3. Container Bookings</h2>
        {bookings.length === 0 ? (
          <p className="text-xs text-slate-500">No new bookings yet for {providerId}.</p>
        ) : (
          <div className="space-y-2">
            {bookings.map((b) => (
              <div key={b.booking_id} className="p-3 border rounded-lg text-xs flex justify-between items-center">
                <span>
                  <strong>{b.booking_id}</strong> | Container: {b.container_id} | Cargo: {b.cargo_id} | INR {b.amount_inr} |{" "}
                  Status: {b.booking_status} | Shipment: {b.shipment_id || "Pending"}
                </span>
                {b.shipment_id && (
                  <button
                    type="button"
                    onClick={() => advanceShipment(b.shipment_id)}
                    className="px-3 py-1 bg-indigo-600 text-white rounded hover:bg-indigo-700"
                  >
                    Advance Status
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

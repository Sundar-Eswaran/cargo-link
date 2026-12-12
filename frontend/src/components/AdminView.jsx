import { useEffect, useState } from "react";
import { apiFetch } from "../api";

export default function AdminView({ token }) {
  const [pendingProviders, setPendingProviders] = useState([]);
  const [flaggedInspections, setFlaggedInspections] = useState([]);
  const [unmatchedShipments, setUnmatchedShipments] = useState([]);
  const [statusMsg, setStatusMsg] = useState("");
  const [error, setError] = useState("");

  async function loadQueue() {
    setError("");
    try {
      const [provs, insps, ships] = await Promise.all([
        apiFetch("/providers?verification_status=PENDING&limit=50"),
        apiFetch("/inspections?verification_required_only=true&limit=20"),
        apiFetch("/shipments?include_unmatched=true&limit=50"),
      ]);
      setPendingProviders(provs);
      setFlaggedInspections(insps);
      setUnmatchedShipments(ships.filter((s) => s.route_matched === false).slice(0, 15));
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    loadQueue();
  }, []);

  async function handleVerify(providerId, decision) {
    setError("");
    setStatusMsg("");
    try {
      await apiFetch(`/providers/${providerId}/verify`, {
        method: "PATCH",
        token,
        body: { verification_status: decision },
      });
      setStatusMsg(`Provider ${providerId} marked as ${decision}.`);
      await loadQueue();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="space-y-6">
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-sm text-red-700">{error}</div>}
      {statusMsg && <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-lg text-sm text-emerald-800">{statusMsg}</div>}

      {/* Provider Verification Queue */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-3">
        <div className="flex justify-between items-center">
          <h2 className="text-lg font-semibold">Provider Verification Queue ({pendingProviders.length} Pending)</h2>
          <button type="button" onClick={loadQueue} className="text-xs px-3 py-1 bg-slate-100 rounded">
            Refresh
          </button>
        </div>
        {pendingProviders.length === 0 ? (
          <p className="text-sm text-slate-500">All providers reviewed.</p>
        ) : (
          <div className="space-y-2">
            {pendingProviders.map((p) => (
              <div key={p.provider_id} className="border border-slate-200 rounded-lg p-3 flex flex-col sm:flex-row justify-between gap-2">
                <div className="text-xs space-y-0.5">
                  <div className="font-semibold text-sm text-slate-900">
                    {p.company_name} ({p.provider_id})
                  </div>
                  <div className="text-slate-600">
                    HQ: {p.hq_city} | GST Verified: {String(p.gst_verified)} | Fleet: {p.fleet_size} | Trust: {p.trust_score} | Disputes: {p.past_disputes}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => handleVerify(p.provider_id, "APPROVED")}
                    className="px-3 py-1.5 bg-emerald-600 hover:bg-emerald-700 text-white rounded text-xs font-medium"
                  >
                    Approve
                  </button>
                  <button
                    type="button"
                    onClick={() => handleVerify(p.provider_id, "REJECTED")}
                    className="px-3 py-1.5 bg-red-600 hover:bg-red-700 text-white rounded text-xs font-medium"
                  >
                    Reject
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Space Verification Alerts & Route-Mismatch Monitor */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-2">
          <h3 className="text-base font-semibold">Space Verification Required Queue</h3>
          {flaggedInspections.slice(0, 8).map((i) => (
            <div key={i.inspection_id} className="text-xs p-2 bg-amber-50 border border-amber-200 rounded flex justify-between">
              <span><strong>{i.inspection_id}</strong> ({i.container_id}) — {i.result}</span>
              <span>Mismatch: {i.space_mismatch_m3} m3</span>
            </div>
          ))}
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 space-y-2">
          <h3 className="text-base font-semibold">Route-Mismatch Anomaly Samples (route_matched = false)</h3>
          <p className="text-xs text-slate-500">
            Demonstrates ~18% synthetic inconsistency detection preserved in shipments.csv.
          </p>
          {unmatchedShipments.slice(0, 8).map((s) => (
            <div key={s.shipment_id} className="text-xs p-2 bg-red-50 border border-red-200 rounded flex justify-between">
              <span><strong>{s.shipment_id}</strong> (Cargo {s.cargo_id} -&gt; {s.container_id})</span>
              <span>{s.status} | INR {s.price_inr}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

import { Suspense, lazy, useEffect, useState } from "react";
import { AlertOctagon, BellRing, Check, ShieldAlert, Siren } from "lucide-react";
import { apiFetch } from "../api";
import { Badge, Button, Card, EmptyState, Skeleton, Timeline } from "./ui";

const Container3D = lazy(() => import("./3d/Container3D"));

export default function EmergencyTwinPage({ token, user, notify }) {
  const [containerId, setContainerId] = useState("CTR0001");
  const [twin, setTwin] = useState(null);
  const [incidents, setIncidents] = useState([]);
  const [criticalActive, setCriticalActive] = useState(0);
  const [simTitle, setSimTitle] = useState("Simulated Reefer Excursion & Door Open Alert");
  const [simSeverity, setSimSeverity] = useState("CRITICAL");
  const [loading, setLoading] = useState(false);

  async function refreshAll(cid = containerId) {
    setLoading(true);
    try {
      const [t, em] = await Promise.all([
        apiFetch(`/containers/${cid}/digital-twin`),
        apiFetch(`/emergencies?limit=30`),
      ]);
      setTwin(t);
      setIncidents(em.incidents || []);
      setCriticalActive(em.critical_active || 0);
    } catch (err) {
      notify?.(err.message, "error");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    refreshAll(containerId);
  }, []);

  async function simulateEmergency() {
    if (!token || user?.role !== "admin") {
      notify("Only Admin can trigger the Emergency Simulation demo button.", "error");
      return;
    }
    try {
      const res = await apiFetch("/emergencies/simulate", {
        method: "POST",
        token,
        body: {
          container_id: containerId,
          severity: simSeverity,
          rule_triggered: "IOT_ANOMALY_SIMULATED",
          title: simTitle,
          description: `Simulated ${simSeverity} alert on ${containerId} for jury demonstration.`,
        },
      });
      notify(`Simulated incident ${res.incident_id} created! Auto-SMS dispatched to exporter & provider.`, "success");
      await refreshAll(containerId);
    } catch (err) {
      notify(err.message, "error");
    }
  }

  async function handleAction(incidentId, action) {
    if (!token) {
      notify("Sign in as Provider or Admin to acknowledge/resolve incidents.", "error");
      return;
    }
    try {
      await apiFetch(`/emergencies/${incidentId}/${action}`, {
        method: "PATCH",
        token,
        body: { note: `${action} from Emergency Center` },
      });
      notify(`Incident ${incidentId} ${action}d.`, "success");
      await refreshAll(containerId);
    } catch (err) {
      notify(err.message, "error");
    }
  }

  const isEmergencyMode = twin?.twin_state?.emergency_mode || criticalActive > 0;

  return (
    <div className="space-y-6">
      {/* CRITICAL EMERGENCY MODE BANNER */}
      {isEmergencyMode && (
        <div className="p-4 rounded-2xl bg-gradient-to-r from-crimson via-[#9B4828] to-amber-burnt text-cream border border-champagne shadow-xl flex flex-wrap justify-between items-center gap-3">
          <div className="flex items-center gap-3">
            <Siren className="w-7 h-7 animate-bounce text-champagne shrink-0" />
            <div>
              <div className="font-display text-xl font-bold">EMERGENCY MODE ACTIVE</div>
              <div className="text-xs text-cream/90">
                Critical Digital Twin alert detected ({criticalActive} active CRITICAL incident(s)). Review recommended actions and notify consignee.
              </div>
            </div>
          </div>
          <Badge tone="gold">SMS Auto-Dispatch Active</Badge>
        </div>
      )}

      <div className="flex flex-wrap justify-between items-center gap-3">
        <div>
          <h1 className="text-3xl font-display font-bold text-champagne">Emergency Digital Twin Center</h1>
          <p className="text-xs text-cream/75">
            Live container telemetry, rule-based alert evaluation, cargo-mix risk, and incident audit log.
          </p>
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            refreshAll(containerId);
          }}
          className="flex gap-2"
        >
          <input
            value={containerId}
            onChange={(e) => setContainerId(e.target.value)}
            aria-label="Inspect Container Twin ID"
            className="px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm"
          />
          <Button type="submit">Load Twin</Button>
        </form>
      </div>

      {loading && <Skeleton className="h-80" />}

      {!loading && twin && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* LIVE TWIN TELEMETRY CARD */}
          <Card className="space-y-4">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2.5">
                <span
                  className={`w-3.5 h-3.5 rounded-full animate-ping ${
                    twin.twin_state.emergency_mode ? "bg-crimson" : "bg-sage"
                  }`}
                />
                <h2 className="text-xl font-display font-bold text-champagne">{twin.container_id}</h2>
              </div>
              <Badge tone={twin.twin_state.emergency_mode ? "crimson" : "sage"}>
                {twin.twin_state.emergency_mode ? "CRITICAL TWIN" : "NOMINAL"}
              </Badge>
            </div>

            <div className="grid grid-cols-2 gap-2 text-xs">
              <div className="p-2.5 rounded-xl bg-espresso-deep/75 border border-champagne/15">
                <div className="text-cream/60">Route</div>
                <div className="font-semibold text-champagne">{twin.twin_state.location} -&gt; {twin.twin_state.destination}</div>
              </div>
              <div className="p-2.5 rounded-xl bg-espresso-deep/75 border border-champagne/15">
                <div className="text-cream/60">Health / Util</div>
                <div className="font-semibold text-champagne">{twin.twin_state.health_score} / {twin.twin_state.utilization_pct}%</div>
              </div>
              {twin.latest_iot_reading && (
                <>
                  <div className="p-2.5 rounded-xl bg-espresso-deep/75 border border-champagne/15">
                    <div className="text-cream/60">Temp / Humidity</div>
                    <div className="font-semibold text-champagne">{twin.latest_iot_reading.temperature_c}°C / {twin.latest_iot_reading.humidity_pct}%</div>
                  </div>
                  <div className="p-2.5 rounded-xl bg-espresso-deep/75 border border-champagne/15">
                    <div className="text-cream/60">Shock / Door</div>
                    <div className="font-semibold text-champagne">{twin.latest_iot_reading.shock_g}g • {twin.latest_iot_reading.door_open ? "OPEN" : "CLOSED"}</div>
                  </div>
                </>
              )}
            </div>

            {/* Live Rule Alerts */}
            <div className="space-y-1.5">
              <div className="text-xs font-semibold text-champagne">Live Rule Alerts ({twin.live_alerts?.length || 0})</div>
              {twin.live_alerts?.length ? (
                twin.live_alerts.map((a, i) => (
                  <div key={i} className="p-2 rounded-lg bg-crimson/20 border border-crimson/40 text-xs text-[#FFD7D0]">
                    <strong>[{a.severity}] {a.rule}:</strong> {a.msg}
                  </div>
                ))
              ) : (
                <div className="text-xs text-cream/60">No live rule violations on latest telemetry.</div>
              )}
            </div>

            {/* Admin-only Simulation Control */}
            <div className="pt-3 border-t border-champagne/20 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold text-champagne">Jury Demo Simulator (Admin)</span>
                <Badge tone="amber">SIMULATION</Badge>
              </div>
              <input
                value={simTitle}
                onChange={(e) => setSimTitle(e.target.value)}
                className="w-full px-2.5 py-1.5 rounded-lg bg-espresso-deep border border-champagne/25 text-xs"
              />
              <div className="flex gap-2">
                <select
                  value={simSeverity}
                  onChange={(e) => setSimSeverity(e.target.value)}
                  className="px-2.5 py-1.5 rounded-lg bg-espresso-deep border border-champagne/25 text-xs"
                >
                  <option value="CRITICAL">CRITICAL</option>
                  <option value="WARNING">WARNING</option>
                  <option value="INFO">INFO</option>
                </select>
                <Button size="sm" variant="danger" className="flex-1" onClick={simulateEmergency} disabled={user?.role !== "admin"}>
                  <AlertOctagon className="w-3.5 h-3.5" /> Simulate Emergency (SIMULATION)
                </Button>
              </div>
              {user?.role !== "admin" && (
                <div className="text-[11px] text-cream/55">Sign in as Admin (`admin@cargolink.ai`) to trigger simulation.</div>
              )}
            </div>
          </Card>

          <div className="lg:col-span-2 space-y-4">
            <Suspense fallback={<Skeleton className="h-80" />}>
              <Container3D
                containerId={twin.container_id}
                containerType={twin.container_type}
                capacityM3={twin.twin_state.capacity_m3}
                availableSpaceM3={twin.twin_state.available_space_m3}
                utilizationPct={twin.twin_state.utilization_pct}
                healthScore={twin.twin_state.health_score}
                lastInspection={twin.latest_inspection}
                cargoBlocks={twin.cargo_blocks_3d}
                damageHotspots={twin.damage_hotspots_3d}
                riskyCargoIds={twin.cargo_mix_risk?.risky_cargo_ids || []}
              />
            </Suspense>
          </div>
        </div>
      )}

      {/* INCIDENTS & AUDIT LOG */}
      <Card className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-xl font-display font-bold text-champagne inline-flex items-center gap-2">
            <ShieldAlert className="w-5 h-5" /> Emergency Incidents & Recommended Actions ({incidents.length})
          </h2>
          <Button size="sm" variant="ghost" onClick={() => refreshAll(containerId)}>Refresh</Button>
        </div>

        {incidents.length === 0 ? (
          <EmptyState
            title="No emergency incidents logged"
            description="Trigger an Admin 'Simulate Emergency' above to test Emergency Mode, auto-SMS alerts, and ETA impact."
          />
        ) : (
          <div className="space-y-3">
            {incidents.map((inc) => (
              <div key={inc.incident_id} className="p-4 rounded-xl bg-espresso-deep/80 border border-champagne/25 space-y-3">
                <div className="flex flex-wrap justify-between items-center gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <strong className="text-champagne">{inc.incident_id}</strong>
                    <Badge tone={inc.severity === "CRITICAL" ? "crimson" : inc.severity === "WARNING" ? "amber" : "gold"}>
                      {inc.severity}
                    </Badge>
                    <Badge tone={inc.status === "RESOLVED" ? "sage" : "amber"}>{inc.status}</Badge>
                    <Badge tone="neutral">{inc.label}</Badge>
                    <span className="text-xs text-cream/75">Container: {inc.container_id}</span>
                  </div>
                  <div className="flex gap-2">
                    {inc.status === "ACTIVE" && (
                      <Button size="sm" variant="secondary" onClick={() => handleAction(inc.incident_id, "acknowledge")}>
                        <BellRing className="w-3.5 h-3.5" /> Acknowledge
                      </Button>
                    )}
                    {inc.status !== "RESOLVED" && (
                      <Button size="sm" variant="sage" onClick={() => handleAction(inc.incident_id, "resolve")}>
                        <Check className="w-3.5 h-3.5" /> Resolve
                      </Button>
                    )}
                  </div>
                </div>

                <div className="text-sm font-semibold text-cream">{inc.title}</div>
                <div className="text-xs text-cream/75">{inc.description}</div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                  <div className="p-2.5 rounded-lg bg-mocha/25 border border-champagne/15 space-y-1">
                    <div className="font-semibold text-champagne">Recommended Actions</div>
                    <ul className="list-disc pl-4 space-y-0.5 text-cream/80">
                      {inc.recommended_actions.map((a, i) => <li key={i}>{a}</li>)}
                    </ul>
                  </div>
                  <div className="p-2.5 rounded-lg bg-mocha/25 border border-champagne/15 space-y-1">
                    <div className="font-semibold text-champagne">Audit Log</div>
                    <Timeline
                      items={(inc.audit_log || []).map((l, i) => ({
                        id: i,
                        timestamp: l.timestamp,
                        title: `${l.action} by ${l.actor}`,
                        detail: l.note,
                      }))}
                    />
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}

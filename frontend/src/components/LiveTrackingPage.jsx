import { useEffect, useRef, useState } from "react";
import { MapContainer, Marker, Polyline, Popup, TileLayer } from "react-leaflet";
import L from "leaflet";
import { Activity, Clock, FileDown, MapPin, Navigation, Radio } from "lucide-react";
import { apiFetch } from "../api";
import { Badge, Button, Card, EmptyState, Skeleton, Timeline } from "./ui";

// Custom div icons avoid broken Leaflet default PNG paths in bundled Vite apps
const makeDotIcon = (color, label) =>
  L.divIcon({
    className: "",
    html: `<div style="background:${color};width:14px;height:14px;border-radius:9999px;border:2px solid #FBF3E2;box-shadow:0 0 8px rgba(0,0,0,0.6);" title="${label}"></div>`,
    iconSize: [14, 14],
    iconAnchor: [7, 7],
  });

const PIPELINE = [
  "BOOKED", "LOADING", "PICKED_UP", "IN_TRANSIT",
  "AT_PORT", "ON_VESSEL", "DESTINATION_PORT", "LAST_MILE", "DELIVERED",
];

const LEG_STYLE = {
  Road: { color: "#C8792C", weight: 4, dashArray: undefined },
  Rail: { color: "#F4D9A0", weight: 4, dashArray: "8, 6" },
  Ocean: { color: "#7A9A6B", weight: 4, dashArray: "3, 7" },
};

export default function LiveTrackingPage({ initialQuery = "SHP000001", notify }) {
  const [queryId, setQueryId] = useState(initialQuery);
  const [tracking, setTracking] = useState(null);
  const [liveSim, setLiveSim] = useState(null);
  const [speed, setSpeed] = useState(60);
  const [tileError, setTileError] = useState(false);
  const [ports, setPorts] = useState([]);
  const [loading, setLoading] = useState(false);
  const [streamStatus, setStreamStatus] = useState("IDLE");
  const esRef = useRef(null);

  async function loadShipment(idToLoad) {
    if (!idToLoad?.trim()) return;
    setLoading(true);
    try {
      const data = await apiFetch(`/tracking/${idToLoad.trim()}`);
      setTracking(data);
      setLiveSim(data.live_simulation);
      startSSE(data.shipment_id, speed);
    } catch (err) {
      notify?.(err.message, "error");
      setTracking(null);
    } finally {
      setLoading(false);
    }
  }

  function startSSE(shipmentId, spd) {
    if (esRef.current) {
      esRef.current.close();
      esRef.current = null;
    }
    try {
      const apiBase = import.meta.env.VITE_API_URL || "/api";
      const es = new EventSource(`${apiBase}/tracking/${shipmentId}/stream?speed=${spd}`);
      setStreamStatus("LIVE_SSE");
      es.onmessage = (evt) => {
        try {
          const payload = JSON.parse(evt.data);
          setLiveSim(payload);
        } catch {
          // ignore
        }
      };
      es.onerror = () => {
        setStreamStatus("POLLING_FALLBACK");
        es.close();
      };
      esRef.current = es;
    } catch {
      setStreamStatus("OFFLINE");
    }
  }

  useEffect(() => {
    apiFetch("/ai/port-conditions").then((d) => setPorts(d.ports || [])).catch(() => {});
    loadShipment(initialQuery);
    return () => {
      if (esRef.current) esRef.current.close();
    };
  }, []);

  useEffect(() => {
    if (tracking?.shipment_id) {
      startSSE(tracking.shipment_id, speed);
    }
  }, [speed]);

  const route = liveSim?.route;
  const pos = liveSim?.position;
  const eta = liveSim?.eta;
  const center = pos ? [pos.lat, pos.lon] : [16.5, 78.5];

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-3">
        <div>
          <h1 className="text-3xl font-display font-bold text-champagne">Live Multimodal Tracking & ETA</h1>
          <p className="text-xs text-cream/75">
            Search by Shipment ID (e.g. <code>SHP000001</code>) or Container ID (e.g. <code>CTR0001</code>). Live positions are SIMULATED GPS along real coordinates.
          </p>
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            loadShipment(queryId);
          }}
          className="flex flex-wrap gap-2"
        >
          <input
            type="text"
            value={queryId}
            onChange={(e) => setQueryId(e.target.value)}
            aria-label="Search shipment or container ID"
            className="px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm text-cream"
            placeholder="SHP000001 or CTR0001"
          />
          <Button type="submit">Track</Button>
          <div className="flex rounded-xl overflow-hidden border border-champagne/25">
            {[1, 60, 600].map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => setSpeed(s)}
                className={`px-2.5 py-2 text-xs font-medium ${
                  speed === s ? "bg-amber-burnt text-espresso-deep" : "bg-espresso-deep text-champagne"
                }`}
              >
                {s}x
              </button>
            ))}
          </div>
        </form>
      </div>

      {loading && <Skeleton className="h-96" />}

      {!loading && !tracking && (
        <EmptyState title="No shipment selected" description="Enter a Shipment ID or Container ID to view live route and ETA." />
      )}

      {!loading && tracking && (
        <>
          {/* Pipeline Status Strip */}
          <Card className="space-y-4">
            <div className="flex flex-wrap justify-between items-center gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <strong className="text-lg text-champagne">{tracking.shipment_id}</strong>
                <Badge tone="gold">{tracking.current_status}</Badge>
                <Badge tone="amber">{pos?.gps_source || "SIMULATED GPS"} ({speed}x)</Badge>
                <Badge tone={streamStatus === "LIVE_SSE" ? "sage" : "neutral"}>
                  <Radio className="w-3 h-3" /> {streamStatus}
                </Badge>
                {tracking.route_matched === false && (
                  <Badge tone="crimson">Synthetic Edge Case: route_matched=false</Badge>
                )}
              </div>
              <div className="flex gap-2">
                <a
                  href={`/api/shipments/${tracking.shipment_id}/dispute-pack?format=pdf`}
                  target="_blank"
                  rel="noreferrer"
                  className="px-3 py-1.5 rounded-lg text-xs border border-champagne/30 text-champagne hover:bg-mocha/40 inline-flex items-center gap-1"
                >
                  <FileDown className="w-3.5 h-3.5" /> Dispute Evidence Pack (PDF)
                </a>
              </div>
            </div>

            <div className="grid grid-cols-3 sm:grid-cols-9 gap-1.5">
              {PIPELINE.map((st, idx) => {
                const activeIdx = PIPELINE.indexOf(tracking.current_status);
                const done = idx <= activeIdx;
                return (
                  <div
                    key={st}
                    className={`p-2 rounded-lg text-center text-[10px] font-semibold border ${
                      done ? "bg-sage/30 text-champagne border-sage/60" : "bg-espresso-deep/60 text-cream/45 border-champagne/10"
                    }`}
                  >
                    {st}
                  </div>
                );
              })}
            </div>
          </Card>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            {/* MAP VIEW */}
            <Card className="lg:col-span-2 space-y-3">
              <div className="flex flex-wrap justify-between items-center gap-2 text-xs">
                <div className="font-semibold text-champagne inline-flex items-center gap-1.5">
                  <Navigation className="w-4 h-4" />
                  {route?.origin} -&gt; {route?.destination} ({route?.modes_available}, {route?.distance_km} km)
                </div>
                <div className="flex gap-3 text-[11px]">
                  <span className="text-amber-burnt">━━ Road</span>
                  <span className="text-champagne">- - Rail</span>
                  <span className="text-sage">··· Ocean</span>
                </div>
              </div>

              <div className="h-80 rounded-xl overflow-hidden border border-champagne/25 relative bg-espresso-deep">
                {tileError ? (
                  <div className="h-full w-full flex flex-col items-center justify-center p-6 text-center space-y-2">
                    <MapPin className="w-8 h-8 text-champagne" />
                    <div className="text-sm font-semibold text-champagne">Offline Map Placeholder (OSM Tiles Unavailable)</div>
                    <div className="text-xs text-cream/75">
                      Simulated GPS: {pos?.lat}, {pos?.lon} • Leg: {pos?.leg} ({pos?.active_mode}) • Progress: {pos?.progress_pct}%
                    </div>
                  </div>
                ) : (
                  <MapContainer center={center} zoom={5} style={{ height: "100%", width: "100%" }}>
                    <TileLayer
                      attribution="&copy; OpenStreetMap"
                      url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
                      eventHandlers={{ tileerror: () => setTileError(true) }}
                    />
                    {route?.legs?.map((leg, i) => (
                      <Polyline
                        key={i}
                        positions={leg.coords}
                        pathOptions={LEG_STYLE[leg.mode] || LEG_STYLE.Road}
                      />
                    ))}
                    {route?.waypoints?.map((wp) => (
                      <Marker key={wp.name} position={[wp.lat, wp.lon]} icon={makeDotIcon(wp.kind === "port" ? "#7A9A6B" : "#F4D9A0", wp.name)}>
                        <Popup>{wp.name} ({wp.kind})</Popup>
                      </Marker>
                    ))}
                    {pos && (
                      <Marker position={[pos.lat, pos.lon]} icon={makeDotIcon("#C8792C", "SIMULATED GPS")}>
                        <Popup>
                          <strong>{tracking.shipment_id}</strong> ({pos.gps_source})<br />
                          Mode: {pos.active_mode} | Progress: {pos.progress_pct}%
                        </Popup>
                      </Marker>
                    )}
                  </MapContainer>
                )}
              </div>

              {pos && (
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
                  <div className="p-2.5 rounded-lg bg-espresso-deep/70 border border-champagne/15">
                    <div className="text-cream/60">Position (SIMULATED)</div>
                    <div className="font-semibold text-champagne">{pos.lat}, {pos.lon}</div>
                  </div>
                  <div className="p-2.5 rounded-lg bg-espresso-deep/70 border border-champagne/15">
                    <div className="text-cream/60">Active Leg</div>
                    <div className="font-semibold text-champagne">{pos.leg}</div>
                  </div>
                  <div className="p-2.5 rounded-lg bg-espresso-deep/70 border border-champagne/15">
                    <div className="text-cream/60">Active Mode</div>
                    <div className="font-semibold text-champagne">{pos.active_mode}</div>
                  </div>
                  <div className="p-2.5 rounded-lg bg-espresso-deep/70 border border-champagne/15">
                    <div className="text-cream/60">Route Progress</div>
                    <div className="font-semibold text-champagne">{pos.progress_pct}%</div>
                  </div>
                </div>
              )}
            </Card>

            {/* ETA PREDICTION CARD */}
            <div className="space-y-4">
              {eta && (
                <Card className="space-y-3">
                  <div className="flex items-center justify-between">
                    <h2 className="text-xl font-display font-bold text-champagne inline-flex items-center gap-2">
                      <Clock className="w-5 h-5" /> ETA Prediction
                    </h2>
                    <Badge tone="amber">{eta.estimate_tag}</Badge>
                  </div>
                  <div className="text-3xl font-display font-bold text-cream">{eta.eta_label}</div>
                  <div className="text-xs text-champagne/80">
                    Range: {eta.eta_days_min}–{eta.eta_days_max} days • Confidence: {eta.confidence_label}
                  </div>
                  <div className="text-xs space-y-1.5 pt-2 border-t border-champagne/15">
                    <div className="flex justify-between"><span>Remaining Distance</span><span>{eta.breakdown?.remaining_distance_km} km</span></div>
                    <div className="flex justify-between"><span>Mode Speed</span><span>{eta.breakdown?.mode_speed_kmph} km/h</span></div>
                    <div className="flex justify-between"><span>Travel Time</span><span>{eta.breakdown?.travel_days} d</span></div>
                    <div className="flex justify-between"><span>Port Dwell Time</span><span>{eta.breakdown?.port_dwell_days} d</span></div>
                    <div className="flex justify-between"><span>Delay Adjustment</span><span>{eta.breakdown?.delay_adjustment_days} d</span></div>
                    <div className="flex justify-between"><span>Emergency Adjustment</span><span>{eta.breakdown?.emergency_adjustment_days} d</span></div>
                  </div>
                  <div className="text-[11px] text-cream/60">Model: {eta.model_used}</div>
                </Card>
              )}

              {/* Port Weather / Congestion (P2 Simulated) */}
              <Card className="space-y-2.5">
                <div className="flex justify-between items-center">
                  <h3 className="text-base font-display font-bold text-champagne inline-flex items-center gap-1.5">
                    <Activity className="w-4 h-4" /> Port Conditions
                  </h3>
                  <Badge tone="neutral">SIMULATED</Badge>
                </div>
                <div className="space-y-1.5 text-xs">
                  {ports.slice(0, 4).map((p) => (
                    <div key={p.port} className="flex justify-between items-center py-1 border-b border-champagne/10">
                      <span>{p.port} ({p.weather})</span>
                      <Badge tone={p.congestion === "HIGH" ? "crimson" : p.congestion === "MODERATE" ? "amber" : "sage"}>
                        {p.congestion} ({p.avg_dwell_hrs}h)
                      </Badge>
                    </div>
                  ))}
                </div>
              </Card>
            </div>
          </div>

          {/* TRACKING EVENTS TIMELINE */}
          <Card className="space-y-3">
            <h2 className="text-xl font-display font-bold text-champagne">Tracking Events Timeline</h2>
            <Timeline
              items={(tracking.events || []).map((ev) => ({
                id: ev.event_id,
                timestamp: ev.event_timestamp,
                title: ev.event_status,
                detail: `Location: ${ev.location}`,
              }))}
            />
          </Card>
        </>
      )}
    </div>
  );
}

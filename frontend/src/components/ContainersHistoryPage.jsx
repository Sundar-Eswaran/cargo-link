import { Suspense, lazy, useEffect, useState } from "react";
import { ArrowUpDown, Download, History, Search } from "lucide-react";
import { apiFetch } from "../api";
import { Badge, Button, Card, EmptyState, Skeleton, Timeline } from "./ui";

const Container3D = lazy(() => import("./3d/Container3D"));

function MiniTrendChart({ title, data, valueKey, color }) {
  if (!data || data.length === 0) return null;
  const w = 360;
  const h = 110;
  const pad = 16;
  const pts = data.map((d, i) => {
    const x = data.length === 1 ? w / 2 : pad + (i / (data.length - 1)) * (w - pad * 2);
    const val = Math.min(100, Math.max(0, Number(d[valueKey] || 0)));
    const y = h - pad - (val / 100) * (h - pad * 2);
    return { x, y, val, date: d.date };
  });
  const poly = pts.map((p) => `${p.x},${p.y}`).join(" ");
  return (
    <div className="p-3.5 rounded-xl bg-espresso-deep/75 border border-champagne/20 space-y-1.5">
      <div className="flex justify-between text-xs">
        <span className="font-semibold text-champagne">{title}</span>
        <span className="text-cream/70">Latest: {pts[pts.length - 1].val}</span>
      </div>
      <svg viewBox={`0 0 ${w} ${h}`} className="w-full h-24">
        <polyline fill="none" stroke={color} strokeWidth="2.5" points={poly} />
        {pts.map((p, i) => (
          <circle key={i} cx={p.x} cy={p.y} r="3.5" fill={color}>
            <title>{`${p.date}: ${p.val}`}</title>
          </circle>
        ))}
      </svg>
    </div>
  );
}

export default function ContainersHistoryPage({ notify }) {
  const [pageData, setPageData] = useState(null);
  const [page, setPage] = useState(1);
  const [sortBy, setSortBy] = useState("container_id");
  const [sortDir, setSortDir] = useState("asc");
  const [statusFilter, setStatusFilter] = useState("");
  const [originFilter, setOriginFilter] = useState("");
  const [selectedId, setSelectedId] = useState("CTR0341");
  const [historyData, setHistoryData] = useState(null);
  const [twinData, setTwinData] = useState(null);
  const [eventTypeFilter, setEventTypeFilter] = useState("");
  const [loading, setLoading] = useState(false);

  async function loadContainers(p = page) {
    try {
      const qs = new URLSearchParams({
        page: String(p),
        page_size: "12",
        sort_by: sortBy,
        sort_dir: sortDir,
      });
      if (statusFilter) qs.set("status", statusFilter);
      if (originFilter) qs.set("origin_city", originFilter);
      const res = await apiFetch(`/containers/search?${qs.toString()}`);
      setPageData(res);
    } catch (err) {
      notify?.(err.message, "error");
    }
  }

  async function loadContainerDetail(cid) {
    if (!cid?.trim()) return;
    setLoading(true);
    try {
      const qs = eventTypeFilter ? `?event_type=${eventTypeFilter}` : "";
      const [hist, twin] = await Promise.all([
        apiFetch(`/containers/${cid.trim()}/history${qs}`),
        apiFetch(`/containers/${cid.trim()}/digital-twin`),
      ]);
      setHistoryData(hist);
      setTwinData(twin);
    } catch (err) {
      notify?.(err.message, "error");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadContainers(page);
  }, [page, sortBy, sortDir, statusFilter]);

  useEffect(() => {
    loadContainerDetail(selectedId);
  }, [eventTypeFilter]);

  function toggleSort(col) {
    if (sortBy === col) setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    else {
      setSortBy(col);
      setSortDir("asc");
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap justify-between items-center gap-3">
        <div>
          <h1 className="text-3xl font-display font-bold text-champagne">Containers Directory & History</h1>
          <p className="text-xs text-cream/75">
            Browse all 500+ containers with sorting, pagination, per-container timeline, and CSV history export.
          </p>
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            loadContainerDetail(selectedId);
          }}
          className="flex gap-2"
        >
          <input
            value={selectedId}
            onChange={(e) => setSelectedId(e.target.value)}
            aria-label="Search history by Container ID"
            placeholder="e.g. CTR0341"
            className="px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm"
          />
          <Button type="submit">
            <Search className="w-4 h-4" /> Load History
          </Button>
        </form>
      </div>

      {/* GLOBAL CONTAINERS TABLE */}
      <Card className="space-y-4">
        <div className="flex flex-wrap justify-between items-center gap-2">
          <h2 className="text-xl font-display font-bold text-champagne">
            Global Containers ({pageData?.total ?? "..."})
          </h2>
          <div className="flex flex-wrap gap-2">
            <input
              value={originFilter}
              onChange={(e) => setOriginFilter(e.target.value)}
              placeholder="Origin city..."
              className="px-2.5 py-1.5 rounded-lg bg-espresso-deep border border-champagne/25 text-xs"
            />
            <select
              value={statusFilter}
              onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }}
              className="px-2.5 py-1.5 rounded-lg bg-espresso-deep border border-champagne/25 text-xs"
            >
              <option value="">All Statuses</option>
              <option value="EMPTY">EMPTY</option>
              <option value="PARTIALLY_FILLED">PARTIALLY_FILLED</option>
              <option value="FULL">FULL</option>
              <option value="MAINTENANCE">MAINTENANCE</option>
            </select>
            <Button size="sm" variant="secondary" onClick={() => { setPage(1); loadContainers(1); }}>Apply</Button>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="text-champagne/80 border-b border-champagne/20">
              <tr>
                {[
                  ["container_id", "ID"],
                  ["container_type", "Type"],
                  ["origin_city", "Route"],
                  ["available_space_m3", "Free m3"],
                  ["current_utilization_pct", "Util %"],
                  ["health_score", "Health"],
                  ["status", "Status"],
                ].map(([col, lbl]) => (
                  <th key={col} className="py-2 pr-3">
                    <button type="button" onClick={() => toggleSort(col)} className="inline-flex items-center gap-1 hover:text-champagne">
                      {lbl} <ArrowUpDown className="w-3 h-3" />
                    </button>
                  </th>
                ))}
                <th className="py-2">Action</th>
              </tr>
            </thead>
            <tbody>
              {(pageData?.items || []).map((c) => (
                <tr key={c.container_id} className="border-b border-champagne/10 hover:bg-mocha/20">
                  <td className="py-2 font-semibold text-champagne">{c.container_id}</td>
                  <td>{c.container_type}</td>
                  <td>{c.origin_city} -&gt; {c.destination_city}</td>
                  <td>{c.available_space_m3} / {c.capacity_m3}</td>
                  <td>{c.current_utilization_pct}%</td>
                  <td>{c.health_score}</td>
                  <td>
                    <Badge tone={c.status === "MAINTENANCE" ? "crimson" : c.status === "FULL" ? "amber" : "sage"}>
                      {c.status}
                    </Badge>
                  </td>
                  <td>
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => {
                        setSelectedId(c.container_id);
                        loadContainerDetail(c.container_id);
                      }}
                    >
                      <History className="w-3.5 h-3.5" /> History & 3D
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {pageData && (
          <div className="flex justify-between items-center text-xs text-cream/75">
            <span>Page {pageData.page} of {pageData.total_pages}</span>
            <div className="flex gap-2">
              <Button size="sm" variant="ghost" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>Prev</Button>
              <Button size="sm" variant="ghost" disabled={page >= pageData.total_pages} onClick={() => setPage((p) => p + 1)}>Next</Button>
            </div>
          </div>
        )}
      </Card>

      {/* PER-CONTAINER HISTORY & 3D */}
      {loading && <Skeleton className="h-80" />}
      {!loading && historyData && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {twinData && (
              <Suspense fallback={<Skeleton className="h-80" />}>
                <Container3D
                  containerId={twinData.container_id}
                  containerType={twinData.container_type}
                  capacityM3={twinData.twin_state.capacity_m3}
                  availableSpaceM3={twinData.twin_state.available_space_m3}
                  utilizationPct={twinData.twin_state.utilization_pct}
                  healthScore={twinData.twin_state.health_score}
                  lastInspection={twinData.latest_inspection}
                  cargoBlocks={twinData.cargo_blocks_3d}
                  damageHotspots={twinData.damage_hotspots_3d}
                  riskyCargoIds={twinData.cargo_mix_risk?.risky_cargo_ids || []}
                />
              </Suspense>
            )}

            <div className="space-y-3">
              <MiniTrendChart title="Health Score Trend" data={historyData.trends} valueKey="health_score" color="#7A9A6B" />
              <MiniTrendChart title="Utilization % Trend" data={historyData.trends} valueKey="utilization_pct" color="#C8792C" />
            </div>
          </div>

          <Card className="space-y-4">
            <div className="flex flex-wrap justify-between items-center gap-2">
              <div className="flex items-center gap-2">
                <h2 className="text-xl font-display font-bold text-champagne">
                  Audit Timeline — {historyData.container.container_id} ({historyData.total_events} events)
                </h2>
                {historyData.damage_events_count > 0 && (
                  <Badge tone="crimson">{historyData.damage_events_count} Damage Events</Badge>
                )}
              </div>
              <div className="flex flex-wrap gap-2">
                <select
                  value={eventTypeFilter}
                  onChange={(e) => setEventTypeFilter(e.target.value)}
                  className="px-2.5 py-1.5 rounded-lg bg-espresso-deep border border-champagne/25 text-xs"
                >
                  <option value="">All Event Types</option>
                  <option value="INSPECTION">INSPECTION</option>
                  <option value="SHIPMENT">SHIPMENT</option>
                  <option value="TRACKING">TRACKING</option>
                  <option value="TWIN_STATE">TWIN_STATE</option>
                  <option value="IOT_ANOMALY">IOT_ANOMALY</option>
                  <option value="BOOKING">BOOKING</option>
                  <option value="EMERGENCY">EMERGENCY</option>
                </select>
                <a
                  href={`/api/containers/${historyData.container.container_id}/history?format=csv`}
                  className="px-3 py-1.5 rounded-lg text-xs border border-champagne/30 text-champagne hover:bg-mocha/40 inline-flex items-center gap-1"
                >
                  <Download className="w-3.5 h-3.5" /> Export CSV
                </a>
              </div>
            </div>

            {historyData.timeline.length === 0 ? (
              <EmptyState title="No events match filter" />
            ) : (
              <Timeline
                items={historyData.timeline.slice(0, 40).map((t) => ({
                  id: t.event_id + t.timestamp,
                  timestamp: `${t.event_type} • ${t.timestamp}`,
                  title: t.title,
                  detail: t.detail,
                  severity: t.is_damage ? "CRITICAL" : t.severity,
                }))}
              />
            )}
          </Card>
        </div>
      )}
    </div>
  );
}

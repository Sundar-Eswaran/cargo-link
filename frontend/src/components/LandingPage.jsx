import { Suspense, lazy, useEffect, useState } from "react";
import { ArrowRight, Box, Compass, ShieldCheck, Sparkles, Truck } from "lucide-react";
import { apiFetch } from "../api";
import { Badge, Button, Card, Skeleton, Stat } from "./ui";

const HeroPort3D = lazy(() => import("./3d/HeroPort3D"));
const Container3D = lazy(() => import("./3d/Container3D"));

export default function LandingPage({ onNavigate, onQuickTrack }) {
  const [stats, setStats] = useState(null);
  const [demoTwin, setDemoTwin] = useState(null);
  const [quickId, setQuickId] = useState("SHP000001");

  useEffect(() => {
    apiFetch("/stats/overview").then(setStats).catch(() => {});
    apiFetch("/containers/CTR0001/digital-twin").then(setDemoTwin).catch(() => {});
  }, []);

  return (
    <div className="space-y-14 pb-12">
      {/* HERO SECTION */}
      <section className="relative rounded-3xl overflow-hidden border border-champagne/25 bg-espresso-deep min-h-[460px] flex items-center p-6 md:p-12">
        <Suspense fallback={null}>
          <HeroPort3D />
        </Suspense>
        <div className="relative z-10 max-w-2xl space-y-5">
          <Badge tone="gold">
            <Sparkles className="w-3.5 h-3.5" /> Synthetic Prototype • Decision Support Only
          </Badge>
          <h1 className="text-4xl md:text-6xl font-display font-bold text-champagne leading-[1.06]">
            Shared Container Space,{" "}
            <span className="text-cream">Engineered for Precision Logistics.</span>
          </h1>
          <p className="text-sm md:text-base text-cream/85 max-w-xl leading-relaxed">
            CargoLink AI matches exporters with verified container capacity using interpretable
            compatibility rules, cargo-mix risk checks, Edge AI inspections, and live Digital Twins.
          </p>
          <div className="flex flex-wrap gap-3 pt-1">
            <Button size="lg" onClick={() => onNavigate("exporter")}>
              Ship Cargo Now <ArrowRight className="w-4 h-4" />
            </Button>
            <Button size="lg" variant="secondary" onClick={() => onNavigate("provider")}>
              List Empty Container Space
            </Button>
            <Button size="lg" variant="ghost" onClick={() => onNavigate("copilot")}>
              Ask AI Copilot (EN / தமிழ்)
            </Button>
          </div>
        </div>
      </section>

      {/* LIVE PLATFORM STATS (FROM DB) */}
      <section className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-2xl font-display font-bold text-champagne">Live Platform Snapshot</h2>
          <Badge tone="neutral">Counts queried directly from database (Synthetic demo dataset 03–08)</Badge>
        </div>
        {stats ? (
          <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
            <Stat label="Verified Providers" value={`${stats.approved_providers} / ${stats.providers_count}`} hint="providers.csv" />
            <Stat label="Open Containers" value={`${stats.available_containers} / ${stats.containers_count}`} hint="EMPTY or PARTIALLY_FILLED" />
            <Stat label="Cargo Profiles" value={stats.cargos_count} hint="Synthetic operational catalog" />
            <Stat label="Tracked Shipments" value={stats.shipments_count} hint="9-state multimodal pipeline" />
            <Stat label="Active Alerts" value={stats.active_emergencies} tone={stats.active_emergencies > 0 ? "crimson" : "sage"} hint="Emergency Digital Twin" />
          </div>
        ) : (
          <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
            {[1, 2, 3, 4, 5].map((i) => <Skeleton key={i} className="h-24" />)}
          </div>
        )}
      </section>

      {/* HOW IT WORKS: EXPORTERS & PROVIDERS */}
      <section className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-2xl font-display font-bold text-champagne">For Exporters</h2>
            <Badge tone="amber">7-Step Guided Flow</Badge>
          </div>
          <ol className="space-y-2.5 text-sm text-cream/85">
            <li><strong className="text-champagne">1. Search & Voice Copilot:</strong> Query routes in English or Tamil-English.</li>
            <li><strong className="text-champagne">2. Availability & 3D Check:</strong> Inspect free space, health score, and space mismatch flags.</li>
            <li><strong className="text-champagne">3. Safety Check:</strong> Run interpretable compatibility & cargo-mix damage rules before paying.</li>
            <li><strong className="text-champagne">4. Book, QR/OTP & Track:</strong> Pay in TEST mode, get draft PDF docs, and watch live route tracking.</li>
          </ol>
        </Card>

        <Card className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-2xl font-display font-bold text-champagne">For Container Providers</h2>
            <Badge tone="sage">Monetize Unused Capacity</Badge>
          </div>
          <p className="text-xs text-cream/80">
            Sell your empty container space and earn from capacity that would otherwise travel unused.
          </p>
          <ol className="space-y-2.5 text-sm text-cream/85">
            <li><strong className="text-champagne">1. List Container:</strong> Publish route, departure date, capacity, and thermal capability.</li>
            <li><strong className="text-champagne">2. Inspect (Online / Offline-Edge):</strong> Log damage hotspots & verify space in 3D.</li>
            <li><strong className="text-champagne">3. Receive Matched Bookings:</strong> AI pairs compatible cargos automatically.</li>
            <li><strong className="text-champagne">4. QR + OTP Handover & Payout:</strong> Verify pickup in seconds and update Digital Twin.</li>
          </ol>
        </Card>
      </section>

      {/* INTERACTIVE 3D CONTAINER DEMO + QUICK TRACKING WIDGET */}
      <section className="grid grid-cols-1 lg:grid-cols-3 gap-6 items-start">
        <div className="lg:col-span-2 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-2xl font-display font-bold text-champagne">Interactive 3D Container Twin</h2>
            <Button size="sm" variant="ghost" onClick={() => onNavigate("history")}>
              Open Full Directory & History
            </Button>
          </div>
          <Suspense fallback={<Skeleton className="h-80" />}>
            <Container3D
              containerId={demoTwin?.container_id || "CTR0001"}
              containerType={demoTwin?.container_type || "Reefer 40ft"}
              capacityM3={demoTwin?.twin_state?.capacity_m3 ?? 59}
              availableSpaceM3={demoTwin?.twin_state?.available_space_m3 ?? 6.9}
              utilizationPct={demoTwin?.twin_state?.utilization_pct ?? 88.3}
              healthScore={demoTwin?.twin_state?.health_score ?? 84.1}
              lastInspection={demoTwin?.latest_inspection}
              cargoBlocks={demoTwin?.cargo_blocks_3d || []}
              damageHotspots={demoTwin?.damage_hotspots_3d || []}
              riskyCargoIds={demoTwin?.cargo_mix_risk?.risky_cargo_ids || []}
            />
          </Suspense>
        </div>

        <Card className="space-y-4">
          <div className="flex items-center gap-2 text-champagne">
            <Compass className="w-5 h-5" />
            <h2 className="text-xl font-display font-bold">Quick Shipment Tracker</h2>
          </div>
          <p className="text-xs text-cream/75">
            Enter a synthetic shipment ID (e.g., <code>SHP000001</code>) or container ID (e.g., <code>CTR0001</code>) to open live simulated GPS & ETA.
          </p>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              onQuickTrack(quickId);
            }}
            className="space-y-3"
          >
            <input
              type="text"
              value={quickId}
              onChange={(e) => setQuickId(e.target.value)}
              aria-label="Shipment or Container ID"
              className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm text-cream"
              placeholder="SHP000001 or CTR0001"
            />
            <Button type="submit" className="w-full">Track Live Route & ETA</Button>
          </form>

          <div className="pt-3 border-t border-champagne/15 space-y-2 text-xs text-cream/75">
            <div className="flex items-center gap-2"><ShieldCheck className="w-4 h-4 text-sage" /> Rule-based Compatibility Engine (100% interpretable)</div>
            <div className="flex items-center gap-2"><Box className="w-4 h-4 text-champagne" /> Cargo-Mix Damage Risk across 18 cargo types</div>
            <div className="flex items-center gap-2"><Truck className="w-4 h-4 text-amber-burnt" /> Multimodal Road / Rail / Ocean ETA Simulator</div>
          </div>
        </Card>
      </section>

      {/* FOOTER */}
      <footer className="border-t border-champagne/20 pt-6 text-xs text-cream/65 flex flex-col md:flex-row justify-between gap-2">
        <div>CargoLink AI Prototype • Synthetic operational & AI datasets (03–08) for academic/jury demonstration.</div>
        <div>AI outputs are decision support only — not certified dimensional or dangerous-goods approvals.</div>
      </footer>
    </div>
  );
}

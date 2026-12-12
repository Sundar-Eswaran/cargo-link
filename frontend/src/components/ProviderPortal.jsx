import { Suspense, lazy, useEffect, useState } from "react";
import { Calculator, CheckCircle2, HelpCircle, QrCode, Upload, WifiOff } from "lucide-react";
import { apiFetch } from "../api";
import { Badge, Button, Card, EmptyState, Modal, Skeleton, Stat } from "./ui";

const Container3D = lazy(() => import("./3d/Container3D"));

const PIPELINE = [
  "BOOKED", "LOADING", "PICKED_UP", "IN_TRANSIT",
  "AT_PORT", "ON_VESSEL", "DESTINATION_PORT", "LAST_MILE", "DELIVERED",
];

export default function ProviderPortal({ token, user, notify, onNavigate }) {
  const providerId = user?.provider_id || "PRV0001";
  const [provider, setProvider] = useState(null);
  const [containers, setContainers] = useState([]);
  const [bookings, setBookings] = useState([]);
  const [trust, setTrust] = useState(null);
  const [inspResult, setInspResult] = useState(null);
  const [twin, setTwin] = useState(null);
  const [helpOpen, setHelpOpen] = useState(false);

  // Earnings calculator
  const [calcSpace, setCalcSpace] = useState(30);
  const [calcRate, setCalcRate] = useState(650);
  const [calcUtil, setCalcUtil] = useState(75);

  // Container Registration Wizard
  const [newCtr, setNewCtr] = useState({
    container_type: "40ft Standard",
    capacity_m3: 67,
    current_utilization_pct: 20,
    origin_city: "Chennai",
    destination_city: "Mumbai",
    departure_date: "2026-12-24",
    temperature_capability: "Ambient",
  });

  // Inspection Form
  const [inspForm, setInspForm] = useState({
    container_id: "CTR0001",
    space_provider_declared_m3: 30,
    inspection_mode: "Offline-Edge",
    imageFile: null,
  });

  // Handover OTP modal
  const [handoverInputs, setHandoverInputs] = useState({});

  async function refreshAll() {
    try {
      const [prov, ctrs, tr] = await Promise.all([
        apiFetch(`/providers/${providerId}`),
        apiFetch(`/containers?provider_id=${providerId}&limit=50`),
        apiFetch(`/ai/trust/provider/${providerId}`),
      ]);
      setProvider(prov);
      setContainers(ctrs);
      setTrust(tr);
      if (ctrs.length > 0 && !ctrs.find((c) => c.container_id === inspForm.container_id)) {
        setInspForm((f) => ({ ...f, container_id: ctrs[0].container_id }));
      }
      if (token) {
        const bkgs = await apiFetch(`/bookings?provider_id=${providerId}&limit=30`, { token });
        setBookings(bkgs);
      }
    } catch (err) {
      notify?.(err.message, "error");
    }
  }

  useEffect(() => {
    refreshAll();
  }, [token]);

  async function registerContainer(e) {
    e.preventDefault();
    if (!token) {
      notify("Sign in as Provider or Admin to register a container.", "error");
      return;
    }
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
      notify(`Container ${created.container_id} listed!`, "success");
      await refreshAll();
    } catch (err) {
      notify(err.message, "error");
    }
  }

  async function submitInspection(e) {
    e.preventDefault();
    if (!token) {
      notify("Sign in as Provider or Admin to run an inspection.", "error");
      return;
    }
    try {
      const fd = new FormData();
      fd.append("container_id", inspForm.container_id);
      fd.append("space_provider_declared_m3", String(inspForm.space_provider_declared_m3));
      fd.append("inspection_mode", inspForm.inspection_mode);
      if (inspForm.imageFile) fd.append("image", inspForm.imageFile);
      const res = await apiFetch("/inspections", { method: "POST", token, body: fd, isForm: true });
      setInspResult(res);
      const t = await apiFetch(`/containers/${inspForm.container_id}/digital-twin`);
      setTwin(t);
      notify(`Inspection ${res.inspection_id} saved (${res.result}) and synced to Digital Twin.`, "success");
      await refreshAll();
    } catch (err) {
      notify(err.message, "error");
    }
  }

  async function verifyHandover(booking) {
    const otp = handoverInputs[booking.booking_id] || "";
    try {
      await apiFetch(`/bookings/${booking.booking_id}/handover`, {
        method: "POST",
        token,
        body: { qr_token: booking.qr_token, otp },
      });
      notify(`QR + OTP handover verified for ${booking.booking_id}!`, "success");
      await refreshAll();
    } catch (err) {
      notify(err.message, "error");
    }
  }

  async function advanceShipment(shipmentId) {
    try {
      const trk = await apiFetch(`/tracking/${shipmentId}`);
      const idx = PIPELINE.indexOf(trk.current_status);
      if (idx === -1 || idx + 1 >= PIPELINE.length) {
        notify(`Shipment ${shipmentId} is already ${trk.current_status}.`, "info");
        return;
      }
      const nextStatus = PIPELINE[idx + 1];
      await apiFetch(`/shipments/${shipmentId}/status`, {
        method: "PATCH",
        token,
        body: { next_status: nextStatus },
      });
      notify(`Shipment ${shipmentId} advanced to ${nextStatus} (SMS dispatched).`, "success");
      await refreshAll();
    } catch (err) {
      notify(err.message, "error");
    }
  }

  const avgUtil = containers.length
    ? (containers.reduce((s, c) => s + (c.current_utilization_pct || 0), 0) / containers.length).toFixed(1)
    : "0.0";
  const avgHealth = containers.length
    ? (containers.reduce((s, c) => s + (c.health_score || 0), 0) / containers.length).toFixed(1)
    : "0.0";
  const monthlyEstEarnings = Math.round(calcSpace * calcRate * (calcUtil / 100) * 4);

  const checklist = [
    { label: "Verify Company (GST / Admin Approved)", done: provider?.verification_status === "APPROVED" },
    { label: "Add at least 1 Container", done: containers.length > 0 },
    { label: "Run an Edge AI Inspection", done: Boolean(inspResult) || containers.some((c) => c.health_score) },
  ];

  return (
    <div className="space-y-6">
      {/* Value Proposition Banner */}
      <Card className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <h1 className="text-3xl font-display font-bold text-champagne">Provider Fleet & Revenue Hub</h1>
            {trust && <Badge tone="gold">{trust.tier} ({trust.trust_score})</Badge>}
          </div>
          <p className="text-sm text-cream/85">
            Sell your empty container space and earn from capacity that would otherwise travel unused.
          </p>
          <div className="text-xs text-champagne/80">
            How it works: <strong>1. List Container</strong> -&gt; <strong>2. Inspect (Online / Offline-Edge)</strong> -&gt; <strong>3. Get Matched Bookings</strong> -&gt; <strong>4. QR/OTP Handover & Payout</strong>
          </div>
        </div>
        <Button variant="secondary" size="sm" onClick={() => setHelpOpen(true)}>
          <HelpCircle className="w-4 h-4" /> Why am I using this?
        </Button>
      </Card>

      {/* Guided Onboarding Checklist + Earnings Calculator */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <Card className="space-y-3">
          <h2 className="text-xl font-display font-bold text-champagne">Onboarding Checklist</h2>
          <div className="space-y-2">
            {checklist.map((item) => (
              <div key={item.label} className="flex items-center gap-2 text-xs p-2.5 rounded-xl bg-espresso-deep/70 border border-champagne/15">
                <CheckCircle2 className={`w-4 h-4 shrink-0 ${item.done ? "text-sage" : "text-cream/35"}`} />
                <span className={item.done ? "text-cream" : "text-cream/65"}>{item.label}</span>
              </div>
            ))}
          </div>
        </Card>

        <Card className="lg:col-span-2 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-xl font-display font-bold text-champagne inline-flex items-center gap-2">
              <Calculator className="w-5 h-5" /> Unused-Space Earnings Calculator
            </h2>
            <Badge tone="neutral">ESTIMATE (4 trips/month)</Badge>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-4 gap-3 items-end">
            <div>
              <label className="block text-xs text-champagne/80 mb-1">Free Space (m3)</label>
              <input type="number" value={calcSpace} onChange={(e) => setCalcSpace(Number(e.target.value))} className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm" />
            </div>
            <div>
              <label className="block text-xs text-champagne/80 mb-1">Rate (INR / m3)</label>
              <input type="number" value={calcRate} onChange={(e) => setCalcRate(Number(e.target.value))} className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm" />
            </div>
            <div>
              <label className="block text-xs text-champagne/80 mb-1">Expected Fill (%)</label>
              <input type="number" value={calcUtil} onChange={(e) => setCalcUtil(Number(e.target.value))} className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm" />
            </div>
            <div className="p-3 rounded-xl bg-amber-burnt/25 border border-champagne/40 text-center">
              <div className="text-[11px] text-champagne">Est. Monthly Extra</div>
              <div className="text-xl font-display font-bold text-cream">INR {monthlyEstEarnings.toLocaleString()}</div>
            </div>
          </div>
        </Card>
      </div>

      {/* KPI Row with Tooltips */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
        <Stat label="Fleet Listed" value={containers.length} hint="Active containers for this provider" />
        <Stat label="Avg Utilization" value={`${avgUtil}%`} hint="Higher utilization lowers wasted empty volume" />
        <Stat label="Avg Health Score" value={avgHealth} tone="sage" hint="Updated on every Edge AI inspection" />
        <Stat label="Trust Score" value={provider?.trust_score ?? "--"} hint="Derived from GST verification, on-time %, and past disputes" />
        <Stat label="Active Bookings" value={bookings.filter((b) => b.booking_status === "CONFIRMED").length} hint="Confirmed shared-space bookings" />
      </div>

      {/* Container Registration Wizard */}
      <Card className="space-y-4">
        <h2 className="text-xl font-display font-bold text-champagne">Register Empty / Partial Container</h2>
        <form onSubmit={registerContainer} className="grid grid-cols-1 md:grid-cols-4 gap-3">
          <div>
            <label className="block text-xs text-champagne/80 mb-1">Container Type (sets base m3)</label>
            <select value={newCtr.container_type} onChange={(e) => setNewCtr({ ...newCtr, container_type: e.target.value })} className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm">
              <option>20ft Standard</option><option>40ft Standard</option><option>40ft High Cube</option><option>Reefer 20ft</option><option>Reefer 40ft</option>
            </select>
          </div>
          <div>
            <label className="block text-xs text-champagne/80 mb-1">Origin City</label>
            <input value={newCtr.origin_city} onChange={(e) => setNewCtr({ ...newCtr, origin_city: e.target.value })} className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm" />
          </div>
          <div>
            <label className="block text-xs text-champagne/80 mb-1">Destination City</label>
            <input value={newCtr.destination_city} onChange={(e) => setNewCtr({ ...newCtr, destination_city: e.target.value })} className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm" />
          </div>
          <div>
            <label className="block text-xs text-champagne/80 mb-1">Departure Date</label>
            <input type="date" value={newCtr.departure_date} onChange={(e) => setNewCtr({ ...newCtr, departure_date: e.target.value })} className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm" />
          </div>
          <div>
            <label className="block text-xs text-champagne/80 mb-1">Total Capacity (m3)</label>
            <input type="number" value={newCtr.capacity_m3} onChange={(e) => setNewCtr({ ...newCtr, capacity_m3: e.target.value })} className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm" />
          </div>
          <div>
            <label className="block text-xs text-champagne/80 mb-1">Already Used (%)</label>
            <input type="number" value={newCtr.current_utilization_pct} onChange={(e) => setNewCtr({ ...newCtr, current_utilization_pct: e.target.value })} className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm" />
          </div>
          <div>
            <label className="block text-xs text-champagne/80 mb-1">Temperature Capability</label>
            <select value={newCtr.temperature_capability} onChange={(e) => setNewCtr({ ...newCtr, temperature_capability: e.target.value })} className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm">
              <option>Ambient</option><option>Controlled (-18 to 8C)</option>
            </select>
          </div>
          <div className="flex items-end">
            <Button type="submit" className="w-full">List Container</Button>
          </div>
        </form>
      </Card>

      {/* Edge AI Inspection + 3D Hotspots */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-xl font-display font-bold text-champagne">Edge AI Container Inspection</h2>
            <Badge tone="amber"><WifiOff className="w-3 h-3" /> Offline-Edge Ready</Badge>
          </div>
          <p className="text-xs text-cream/75">
            Offline-Edge mode works at yards without internet—results queue locally and sync to the Digital Twin once reconnected. Prototype stub model (decision support only).
          </p>
          <form onSubmit={submitInspection} className="space-y-3">
            <div className="grid grid-cols-2 gap-2.5">
              <div>
                <label className="block text-xs text-champagne/80 mb-1">Container ID</label>
                <input value={inspForm.container_id} onChange={(e) => setInspForm({ ...inspForm, container_id: e.target.value })} className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm" />
              </div>
              <div>
                <label className="block text-xs text-champagne/80 mb-1">Declared Free Space (m3)</label>
                <input type="number" step="0.1" value={inspForm.space_provider_declared_m3} onChange={(e) => setInspForm({ ...inspForm, space_provider_declared_m3: e.target.value })} className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm" />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-2.5 items-center">
              <select value={inspForm.inspection_mode} onChange={(e) => setInspForm({ ...inspForm, inspection_mode: e.target.value })} className="px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm">
                <option>Offline-Edge</option>
                <option>Online-Sync</option>
              </select>
              <label className="px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-xs cursor-pointer flex items-center gap-2">
                <Upload className="w-4 h-4 text-champagne" />
                <span className="truncate">{inspForm.imageFile ? inspForm.imageFile.name : "Upload Yard Photo"}</span>
                <input type="file" accept="image/*" className="hidden" onChange={(e) => setInspForm({ ...inspForm, imageFile: e.target.files?.[0] || null })} />
              </label>
            </div>
            <Button type="submit">Run Edge Inspection & Update 3D Twin</Button>
          </form>

          {inspResult && (
            <div className="p-3 rounded-xl bg-espresso-deep/80 border border-champagne/25 text-xs space-y-1">
              <div className="flex justify-between font-semibold">
                <span className="text-champagne">{inspResult.inspection_id} — {inspResult.result}</span>
                <span>Damage: {inspResult.damage_detected} (conf {inspResult.confidence_score})</span>
              </div>
              <div className={inspResult.space_verification_required ? "text-[#F7B2A8]" : "text-[#CFE3C4]"}>
                {inspResult.flag_message}
              </div>
              <div className="text-cream/60">{inspResult.advisory_note}</div>
            </div>
          )}
        </Card>

        <div className="space-y-3">
          {twin ? (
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
          ) : (
            <EmptyState
              title="3D Inspection Hotspots"
              description="Run an inspection on the left to inspect damage markers and free-space volume in 3D."
            />
          )}
        </div>
      </div>

      {/* Matched Bookings & QR/OTP Handover */}
      <Card className="space-y-3">
        <h2 className="text-xl font-display font-bold text-champagne inline-flex items-center gap-2">
          <QrCode className="w-5 h-5" /> Matched Bookings, QR/OTP Handover & Pipeline
        </h2>
        {bookings.length === 0 ? (
          <EmptyState
            title="No bookings for this provider yet"
            description="Tip: Book a container for PRV0001 from the Exporter Hub to test QR/OTP pickup handover here."
            action={<Button size="sm" onClick={() => onNavigate?.("exporter")}>Go to Exporter Hub</Button>}
          />
        ) : (
          <div className="space-y-2.5">
            {bookings.map((b) => (
              <div key={b.booking_id} className="p-3.5 rounded-xl bg-espresso-deep/75 border border-champagne/20 flex flex-col md:flex-row justify-between gap-3 text-xs">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <strong className="text-sm text-champagne">{b.booking_id}</strong>
                    <Badge tone={b.handover_verified ? "sage" : "amber"}>
                      {b.handover_verified ? "Handover Verified" : "Awaiting Pickup Handover"}
                    </Badge>
                  </div>
                  <div>Container: {b.container_id} • Shipment: {b.shipment_id || "Pending"} • INR {b.amount_inr}</div>
                  {b.qr_token && <div className="text-champagne/75">QR: <code>{b.qr_token}</code> (Demo OTP: <code>{b.handover_otp}</code>)</div>}
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  {!b.handover_verified && b.booking_status === "CONFIRMED" && (
                    <>
                      <input
                        type="text"
                        placeholder="6-digit OTP"
                        value={handoverInputs[b.booking_id] || ""}
                        onChange={(e) => setHandoverInputs({ ...handoverInputs, [b.booking_id]: e.target.value })}
                        className="w-28 px-2.5 py-1.5 rounded-lg bg-espresso border border-champagne/30 text-xs"
                      />
                      <Button size="sm" variant="sage" onClick={() => verifyHandover(b)}>Verify Handover</Button>
                    </>
                  )}
                  {b.shipment_id && (
                    <Button size="sm" onClick={() => advanceShipment(b.shipment_id)}>Advance Status</Button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>

      <Modal open={helpOpen} onClose={() => setHelpOpen(false)} title="Why Use CargoLink AI as a Provider?">
        <div className="space-y-3 text-sm text-cream/85">
          <p>Empty container slots on regular coastal or inland lanes lose revenue on every sailing. CargoLink AI lets you monetize unused cubic meters without risking cargo damage.</p>
          <ul className="list-disc pl-5 space-y-1.5 text-xs">
            <li><strong className="text-champagne">Automated Safety Filtering:</strong> Hazardous or incompatible cargo is flagged or blocked before booking.</li>
            <li><strong className="text-champagne">Dispute Protection:</strong> Every Edge AI inspection, QR/OTP handover, and IoT anomaly is timestamped in the container history.</li>
            <li><strong className="text-champagne">Offline-Edge Support:</strong> Yard staff can log inspections without internet and sync later.</li>
          </ul>
        </div>
      </Modal>
    </div>
  );
}

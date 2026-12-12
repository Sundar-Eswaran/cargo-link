import { useEffect, useState } from "react";
import { Leaf, MessageSquare, ShieldCheck, Smartphone } from "lucide-react";
import { apiFetch } from "../api";
import { Badge, Button, Card, EmptyState, Stat } from "./ui";

export function SMSOutboxPage({ notify }) {
  const [data, setData] = useState(null);
  const [phone, setPhone] = useState("+919840011111");
  const [lang, setLang] = useState("ta");

  async function loadOutbox() {
    try {
      const res = await apiFetch("/sms/outbox");
      setData(res);
    } catch (err) {
      notify?.(err.message, "error");
    }
  }

  useEffect(() => {
    loadOutbox();
  }, []);

  async function sendTestOtp() {
    try {
      const res = await apiFetch(`/sms/otp?phone=${encodeURIComponent(phone)}&language=${lang}`, { method: "POST" });
      notify?.(`Demo OTP ${res.demo_otp} queued (${res.status}).`, "success");
      await loadOutbox();
    } catch (err) {
      notify?.(err.message, "error");
    }
  }

  async function toggleOptOut(opted) {
    try {
      await apiFetch("/sms/opt-out", { method: "POST", body: { phone, opted_out: opted } });
      notify?.(`Phone ${phone} opt-out set to ${opted}.`, "info");
    } catch (err) {
      notify?.(err.message, "error");
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap justify-between items-center gap-3">
        <div>
          <h1 className="text-3xl font-display font-bold text-champagne">SMS Outbox (Demo)</h1>
          <p className="text-xs text-cream/75">{data?.note}</p>
        </div>
        <Button size="sm" variant="secondary" onClick={loadOutbox}>Refresh Outbox</Button>
      </div>

      <Card className="grid grid-cols-1 md:grid-cols-4 gap-3 items-end">
        <div>
          <label className="block text-xs text-champagne/80 mb-1">Test Phone</label>
          <input value={phone} onChange={(e) => setPhone(e.target.value)} className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm" />
        </div>
        <div>
          <label className="block text-xs text-champagne/80 mb-1">Template Language</label>
          <select value={lang} onChange={(e) => setLang(e.target.value)} className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm">
            <option value="en">English (en)</option>
            <option value="ta">Tamil (ta)</option>
          </select>
        </div>
        <Button onClick={sendTestOtp}><Smartphone className="w-4 h-4" /> Send Demo OTP SMS</Button>
        <div className="flex gap-2">
          <Button size="sm" variant="ghost" onClick={() => toggleOptOut(true)}>Opt-Out</Button>
          <Button size="sm" variant="ghost" onClick={() => toggleOptOut(false)}>Opt-In</Button>
        </div>
      </Card>

      <Card className="space-y-3">
        <h2 className="text-xl font-display font-bold text-champagne">
          Dispatched Messages ({data?.count ?? 0})
        </h2>
        {!data?.messages?.length ? (
          <EmptyState title="SMS Outbox empty" description="Complete a booking, trigger a status transition, or send a demo OTP above." />
        ) : (
          <div className="space-y-2">
            {data.messages.map((m) => (
              <div key={m.sms_id} className="p-3 rounded-xl bg-espresso-deep/75 border border-champagne/20 text-xs space-y-1">
                <div className="flex flex-wrap justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <strong className="text-champagne">{m.sms_id}</strong>
                    <Badge tone="amber">{m.event_type}</Badge>
                    <Badge tone={m.status === "OPTED_OUT" ? "crimson" : "sage"}>{m.status} ({m.adapter})</Badge>
                    <Badge tone="neutral">{m.language.toUpperCase()}</Badge>
                  </div>
                  <span className="text-cream/65">{m.recipient_phone} • {m.created_at}</span>
                </div>
                <div className="text-sm text-cream">{m.message_body}</div>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}

export function CopilotAndAdminPage({ token, user, notify }) {
  const [query, setQuery] = useState("");
  const [history, setHistory] = useState([]);
  const [pendingProviders, setPendingProviders] = useState([]);
  const [esg, setEsg] = useState(null);

  const SAMPLES = [
    "Find me a container from Delhi to Chennai.",
    "How much space is left in container CTR0228?",
    "Can Electronics and Machinery Parts travel together in the same container?",
    "Chennai-ல இருந்து Mumbai-க்கு 300 kg auto parts அனுப்பணும்.",
    "En shipment எங்க இருக்கு இப்போ?",
    "What happens if cargo is hazardous?",
  ];

  async function loadExtras() {
    try {
      const [provs, esgRes] = await Promise.all([
        apiFetch("/providers?verification_status=PENDING&limit=25"),
        apiFetch("/ai/esg-report"),
      ]);
      setPendingProviders(provs);
      setEsg(esgRes);
    } catch {
      // ignore
    }
  }

  useEffect(() => {
    loadExtras();
  }, []);

  async function ask(text) {
    if (!text.trim()) return;
    try {
      const res = await apiFetch("/copilot/query", { method: "POST", body: { message: text } });
      setHistory((prev) => [{ query: text, res }, ...prev]);
      setQuery("");
    } catch (err) {
      notify?.(err.message, "error");
    }
  }

  async function verifyProvider(pid, decision) {
    try {
      await apiFetch(`/providers/${pid}/verify`, {
        method: "PATCH",
        token,
        body: { verification_status: decision },
      });
      notify?.(`Provider ${pid} marked ${decision}.`, "success");
      await loadExtras();
    } catch (err) {
      notify?.(err.message, "error");
    }
  }

  return (
    <div className="space-y-6">
      {/* AI COPILOT */}
      <Card className="space-y-4">
        <div className="flex flex-wrap justify-between items-center gap-2">
          <div>
            <h1 className="text-3xl font-display font-bold text-champagne inline-flex items-center gap-2">
              <MessageSquare className="w-6 h-6" /> CargoLink AI Tool-Calling Copilot
            </h1>
            <p className="text-xs text-cream/75">
              Never fabricates data: extracts intent (EN / தமிழ்), calls live backend DB endpoints, and cites RAG docs.
            </p>
          </div>
          <Badge tone="gold">Offline Rule + TF-IDF RAG</Badge>
        </div>

        <div className="flex flex-wrap gap-1.5">
          {SAMPLES.map((s) => (
            <button key={s} type="button" onClick={() => ask(s)} className="text-xs px-3 py-1 rounded-full bg-espresso-deep border border-champagne/25 text-champagne hover:bg-mocha/50">
              {s}
            </button>
          ))}
        </div>

        <form onSubmit={(e) => { e.preventDefault(); ask(query); }} className="flex gap-2">
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Ask in English or Tamil-English..."
            className="flex-1 px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm"
          />
          <Button type="submit">Ask Copilot</Button>
        </form>

        <div className="space-y-3 max-h-80 overflow-y-auto">
          {history.map((h, i) => (
            <div key={i} className="p-3.5 rounded-xl bg-espresso-deep/80 border border-champagne/20 space-y-2">
              <div className="text-xs text-champagne/80">You: {h.query}</div>
              <div className="text-sm text-cream">{h.res.response_text}</div>
              <div className="flex flex-wrap gap-2">
                <Badge tone="gold">Intent: {h.res.intent}</Badge>
                <Badge tone="sage">Tool: {h.res.tool_called}</Badge>
                <Badge tone="neutral">Lang: {h.res.language_detected}</Badge>
              </div>
            </div>
          ))}
        </div>
      </Card>

      {/* MONTHLY ESG / CO2e REPORT (P2) + ADMIN VERIFICATION QUEUE */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card className="space-y-3">
          <div className="flex justify-between items-center">
            <h2 className="text-xl font-display font-bold text-champagne inline-flex items-center gap-2">
              <Leaf className="w-5 h-5 text-sage" /> Monthly ESG / CO2e Report
            </h2>
            <Badge tone="amber">{esg?.label || "ESTIMATE"}</Badge>
          </div>
          {esg && (
            <>
              <div className="grid grid-cols-2 gap-3">
                <Stat label="Estimated CO2e Saved" value={`${esg.estimated_co2e_saved_kg} kg`} tone="sage" />
                <Stat label="Avg Saving Ratio" value={`${Math.round(esg.avg_saving_ratio * 100)}%`} />
              </div>
              <p className="text-xs text-cream/70">{esg.assumptions}</p>
            </>
          )}
        </Card>

        <Card className="space-y-3">
          <div className="flex justify-between items-center">
            <h2 className="text-xl font-display font-bold text-champagne inline-flex items-center gap-2">
              <ShieldCheck className="w-5 h-5" /> Admin Provider Verification Queue ({pendingProviders.length})
            </h2>
            <Badge tone="neutral">{user?.role === "admin" ? "Admin Unlocked" : "Admin Role Required"}</Badge>
          </div>
          <div className="space-y-2 max-h-60 overflow-y-auto">
            {pendingProviders.slice(0, 6).map((p) => (
              <div key={p.provider_id} className="p-2.5 rounded-xl bg-espresso-deep/75 border border-champagne/20 flex justify-between items-center gap-2 text-xs">
                <div>
                  <strong className="text-champagne">{p.company_name}</strong> ({p.provider_id}) • Trust {p.trust_score} • Fleet {p.fleet_size}
                </div>
                <div className="flex gap-1.5">
                  <Button size="sm" variant="sage" disabled={user?.role !== "admin"} onClick={() => verifyProvider(p.provider_id, "APPROVED")}>Approve</Button>
                  <Button size="sm" variant="danger" disabled={user?.role !== "admin"} onClick={() => verifyProvider(p.provider_id, "REJECTED")}>Reject</Button>
                </div>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}

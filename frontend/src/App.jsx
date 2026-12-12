import { useState } from "react";
import { MotionConfig } from "framer-motion";
import {
  AlertTriangle,
  Compass,
  Container as ContainerIcon,
  Home,
  LogIn,
  Menu,
  MessageSquare,
  PackageCheck,
  ShieldAlert,
  Smartphone,
  Truck,
  X,
} from "lucide-react";
import { apiFetch } from "./api";
import ContainersHistoryPage from "./components/ContainersHistoryPage";
import EmergencyTwinPage from "./components/EmergencyTwinPage";
import ExporterFlow from "./components/ExporterFlow";
import LandingPage from "./components/LandingPage";
import LiveTrackingPage from "./components/LiveTrackingPage";
import ProviderPortal from "./components/ProviderPortal";
import { CopilotAndAdminPage, SMSOutboxPage } from "./components/SMSAndCopilotPages";
import { Badge, Button, Modal, Toast } from "./components/ui";

const NAV_ITEMS = [
  { id: "home", label: "Home", icon: Home },
  { id: "exporter", label: "Exporter Hub", icon: PackageCheck },
  { id: "tracking", label: "Live Tracking", icon: Compass },
  { id: "provider", label: "Provider Portal", icon: Truck },
  { id: "history", label: "Containers", icon: ContainerIcon },
  { id: "emergency", label: "Emergency Twin", icon: ShieldAlert },
  { id: "sms", label: "SMS Outbox", icon: Smartphone },
  { id: "copilot", label: "Copilot & Admin", icon: MessageSquare },
];

const DEMO_ACCOUNTS = [
  { label: "Exporter Demo", email: "exporter@cargolink.ai", password: "exporter123" },
  { label: "Provider Demo (PRV0001)", email: "provider@cargolink.ai", password: "provider123" },
  { label: "Admin Demo", email: "admin@cargolink.ai", password: "admin123" },
];

export default function App() {
  const [page, setPage] = useState("home");
  const [trackTarget, setTrackTarget] = useState("SHP000001");
  const [session, setSession] = useState(null);
  const [loginOpen, setLoginOpen] = useState(false);
  const [mobileMenu, setMobileMenu] = useState(false);
  const [email, setEmail] = useState("exporter@cargolink.ai");
  const [password, setPassword] = useState("exporter123");
  const [toast, setToast] = useState(null);

  function notify(message, type = "info") {
    setToast({ message, type });
    setTimeout(() => setToast(null), 5000);
  }

  async function doLogin(eEmail, ePass) {
    try {
      const res = await apiFetch("/auth/login", {
        method: "POST",
        body: { email: eEmail, password: ePass },
      });
      setSession(res);
      setLoginOpen(false);
      notify(`Signed in as ${res.user.full_name} (${res.user.role})`, "success");
    } catch (err) {
      notify(err.message, "error");
    }
  }

  function handleQuickTrack(id) {
    setTrackTarget(id || "SHP000001");
    setPage("tracking");
  }

  return (
    <MotionConfig reducedMotion="user">
      <div className="min-h-screen bg-espresso studio-rays text-cream flex flex-col">
        {/* DATA HONESTY BANNER (Mandatory on all pages) */}
        <div className="bg-espresso-deep border-b border-champagne/25 px-4 py-1.5 text-[11px] text-champagne flex flex-wrap items-center justify-center gap-2 text-center">
          <AlertTriangle className="w-3.5 h-3.5 text-amber-burnt shrink-0" />
          <span>
            <strong>Synthetic demo data (03–08)</strong> • AI compatibility, space estimates, GPS, SMS &amp; payments are{" "}
            <strong>decision-support / TEST MODE simulations</strong> — not regulatory or dimensional certification.
          </span>
        </div>

        {/* TOP NAVIGATION */}
        <header className="sticky top-0 z-40 bg-espresso/90 backdrop-blur-md border-b border-champagne/20 px-4 md:px-6 py-3">
          <div className="max-w-7xl mx-auto flex items-center justify-between gap-3">
            <button
              type="button"
              onClick={() => setPage("home")}
              className="flex items-center gap-2.5 text-left focus:outline-none"
            >
              <span className="w-9 h-9 rounded-xl bg-gradient-to-br from-amber-burnt to-mocha border border-champagne/40 flex items-center justify-center font-display font-bold text-champagne text-lg">
                C
              </span>
              <div>
                <div className="font-display font-bold text-xl text-champagne leading-none">CargoLink AI</div>
                <div className="text-[10px] tracking-widest uppercase text-cream/60">Luxury Logistics MVP</div>
              </div>
            </button>

            <nav aria-label="Main navigation" className="hidden xl:flex items-center gap-1">
              {NAV_ITEMS.map((item) => {
                const Icon = item.icon;
                const active = page === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => setPage(item.id)}
                    className={`px-3 py-1.5 rounded-xl text-xs font-medium inline-flex items-center gap-1.5 transition ${
                      active
                        ? "bg-amber-burnt text-espresso-deep font-semibold"
                        : "text-champagne/85 hover:bg-mocha/45"
                    }`}
                  >
                    <Icon className="w-3.5 h-3.5" />
                    {item.label}
                  </button>
                );
              })}
            </nav>

            <div className="flex items-center gap-2">
              {session ? (
                <div className="flex items-center gap-2">
                  <Badge tone="gold" className="hidden sm:inline-flex">
                    {session.user.role.toUpperCase()} • {session.user.full_name}
                  </Badge>
                  <Button size="sm" variant="secondary" onClick={() => setLoginOpen(true)}>Switch Role</Button>
                  <Button size="sm" variant="ghost" onClick={() => setSession(null)}>Logout</Button>
                </div>
              ) : (
                <Button size="sm" onClick={() => setLoginOpen(true)}>
                  <LogIn className="w-3.5 h-3.5" /> Sign In (Demo)
                </Button>
              )}
              <button
                type="button"
                aria-label="Toggle mobile menu"
                onClick={() => setMobileMenu((v) => !v)}
                className="xl:hidden p-2 rounded-xl border border-champagne/25 text-champagne"
              >
                {mobileMenu ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
              </button>
            </div>
          </div>

          {mobileMenu && (
            <nav aria-label="Mobile navigation" className="xl:hidden pt-3 mt-3 border-t border-champagne/15 grid grid-cols-2 sm:grid-cols-4 gap-2">
              {NAV_ITEMS.map((item) => {
                const Icon = item.icon;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => {
                      setPage(item.id);
                      setMobileMenu(false);
                    }}
                    className={`px-3 py-2 rounded-xl text-xs flex items-center gap-1.5 ${
                      page === item.id ? "bg-amber-burnt text-espresso-deep font-semibold" : "bg-espresso-deep text-champagne"
                    }`}
                  >
                    <Icon className="w-3.5 h-3.5" /> {item.label}
                  </button>
                );
              })}
            </nav>
          )}
        </header>

        {/* MAIN CONTENT */}
        <main className="flex-1 max-w-7xl w-full mx-auto px-4 md:px-6 py-6">
          {page === "home" && <LandingPage onNavigate={setPage} onQuickTrack={handleQuickTrack} />}
          {page === "exporter" && (
            <ExporterFlow
              token={session?.access_token}
              user={session?.user}
              onTrackShipment={handleQuickTrack}
              notify={notify}
            />
          )}
          {page === "tracking" && <LiveTrackingPage initialQuery={trackTarget} notify={notify} />}
          {page === "provider" && (
            <ProviderPortal token={session?.access_token} user={session?.user} notify={notify} onNavigate={setPage} />
          )}
          {page === "history" && <ContainersHistoryPage notify={notify} />}
          {page === "emergency" && <EmergencyTwinPage token={session?.access_token} user={session?.user} notify={notify} />}
          {page === "sms" && <SMSOutboxPage notify={notify} />}
          {page === "copilot" && <CopilotAndAdminPage token={session?.access_token} user={session?.user} notify={notify} />}
        </main>

        {/* LOGIN / ROLE SWITCH MODAL */}
        <Modal open={loginOpen} onClose={() => setLoginOpen(false)} title="Sign In or Switch Demo Role" maxWidth="max-w-md">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              doLogin(email, password);
            }}
            className="space-y-3"
          >
            <div>
              <label className="block text-xs text-champagne/80 mb-1">Email</label>
              <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm" required />
            </div>
            <div>
              <label className="block text-xs text-champagne/80 mb-1">Password</label>
              <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} className="w-full px-3 py-2 rounded-xl bg-espresso-deep border border-champagne/30 text-sm" required />
            </div>
            <Button type="submit" className="w-full">Sign In</Button>
          </form>
          <div className="pt-3 border-t border-champagne/20 space-y-2">
            <div className="text-xs text-champagne/75">Quick Demo Accounts:</div>
            {DEMO_ACCOUNTS.map((acc) => (
              <button
                key={acc.email}
                type="button"
                onClick={() => {
                  setEmail(acc.email);
                  setPassword(acc.password);
                  doLogin(acc.email, acc.password);
                }}
                className="w-full text-left px-3 py-2 rounded-xl bg-espresso-deep/80 border border-champagne/25 hover:border-amber-burnt text-xs flex justify-between"
              >
                <span className="font-semibold text-champagne">{acc.label}</span>
                <span className="text-cream/65">{acc.email}</span>
              </button>
            ))}
          </div>
        </Modal>

        <Toast message={toast?.message} type={toast?.type} onClose={() => setToast(null)} />
      </div>
    </MotionConfig>
  );
}

import { useState } from "react";
import { apiFetch } from "../api";

const DEMO_ACCOUNTS = [
  { label: "Exporter Demo", email: "exporter@cargolink.ai", password: "exporter123", role: "Exporter" },
  { label: "Provider Demo (PRV0001)", email: "provider@cargolink.ai", password: "provider123", role: "Provider" },
  { label: "Admin Demo", email: "admin@cargolink.ai", password: "admin123", role: "Admin" },
];

export default function LoginView({ onLogin }) {
  const [email, setEmail] = useState("exporter@cargolink.ai");
  const [password, setPassword] = useState("exporter123");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function submitLogin(eEmail, ePass) {
    setError("");
    setLoading(true);
    try {
      const data = await apiFetch("/auth/login", {
        method: "POST",
        body: { email: eEmail, password: ePass },
      });
      onLogin(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center p-4 bg-slate-100">
      <div className="max-w-md w-full bg-white rounded-xl shadow-md border border-slate-200 p-6 space-y-5">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">CargoLink AI</h1>
          <p className="text-sm text-slate-600 mt-1">
            Intelligent Cargo-Space Sharing & Consolidation Platform (MVP)
          </p>
        </div>

        <div className="bg-amber-50 border border-amber-200 rounded-lg p-3 text-xs text-amber-900">
          Prototype Notice: Operational data is synthetic (03-08). AI recommendations, compatibility,
          and space estimates are decision-support only.
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            submitLogin(email, password);
          }}
          className="space-y-3"
        >
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Email</label>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
              required
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Password</label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
              required
            />
          </div>
          {error && <p className="text-xs text-red-600">{error}</p>}
          <button
            type="submit"
            disabled={loading}
            className="w-full py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg text-sm font-medium disabled:opacity-50"
          >
            {loading ? "Signing in..." : "Sign In"}
          </button>
        </form>

        <div className="pt-3 border-t border-slate-200">
          <p className="text-xs font-medium text-slate-500 mb-2">Quick Demo Accounts</p>
          <div className="grid grid-cols-1 gap-2">
            {DEMO_ACCOUNTS.map((acc) => (
              <button
                key={acc.email}
                type="button"
                onClick={() => {
                  setEmail(acc.email);
                  setPassword(acc.password);
                  submitLogin(acc.email, acc.password);
                }}
                className="text-left px-3 py-2 border border-slate-200 hover:border-indigo-400 hover:bg-indigo-50 rounded-lg text-xs flex justify-between items-center"
              >
                <span className="font-medium text-slate-800">{acc.label}</span>
                <span className="text-slate-500">{acc.email}</span>
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

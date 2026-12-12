import { useState } from "react";
import { apiFetch } from "../api";

const SAMPLE_PROMPTS = [
  "Find me a container from Delhi to Chennai.",
  "How much space is left in container CTR0228?",
  "Can Electronics and Machinery Parts travel together in the same container?",
  "Show me the cheapest route from Chennai to Tuticorin.",
  "Chennai-ல இருந்து Mumbai-க்கு 300 kg auto parts அனுப்பணும்.",
  "En shipment எங்க இருக்கு இப்போ?",
  "What happens if cargo is hazardous?",
];

export default function CopilotPanel() {
  const [query, setQuery] = useState("");
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(false);

  async function askCopilot(text) {
    if (!text.trim()) return;
    setLoading(true);
    try {
      const res = await apiFetch("/copilot/query", {
        method: "POST",
        body: { message: text },
      });
      setHistory((prev) => [{ query: text, result: res }, ...prev]);
      setQuery("");
    } catch (err) {
      setHistory((prev) => [{ query: text, error: err.message }, ...prev]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="bg-white rounded-xl border border-slate-200 p-4 space-y-4">
      <div>
        <h2 className="text-lg font-semibold text-slate-900">CargoLink AI Copilot (Tool-Calling + RAG)</h2>
        <p className="text-xs text-slate-500">
          All answers are grounded in real PostgreSQL backend tool calls (supports English & Tamil-English).
        </p>
      </div>

      <div className="flex flex-wrap gap-1.5">
        {SAMPLE_PROMPTS.map((p) => (
          <button
            key={p}
            type="button"
            onClick={() => askCopilot(p)}
            className="text-xs px-2.5 py-1 rounded-full bg-slate-100 hover:bg-indigo-100 text-slate-700"
          >
            {p}
          </button>
        ))}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          askCopilot(query);
        }}
        className="flex gap-2"
      >
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Ask about containers, compatibility, routes, space, or tracking..."
          className="flex-1 px-3 py-2 border border-slate-300 rounded-lg text-sm"
        />
        <button
          type="submit"
          disabled={loading}
          className="px-4 py-2 bg-indigo-600 text-white rounded-lg text-sm font-medium hover:bg-indigo-700 disabled:opacity-50"
        >
          {loading ? "Calling..." : "Ask"}
        </button>
      </form>

      <div className="space-y-3 max-h-96 overflow-y-auto">
        {history.map((item, idx) => (
          <div key={idx} className="border border-slate-200 rounded-lg p-3 bg-slate-50 space-y-2">
            <div className="text-xs font-medium text-slate-700">You: {item.query}</div>
            {item.error ? (
              <div className="text-xs text-red-600">{item.error}</div>
            ) : (
              <>
                <div className="text-sm text-slate-900">{item.result.response_text}</div>
                <div className="flex flex-wrap gap-2 text-[11px]">
                  <span className="px-2 py-0.5 bg-indigo-100 text-indigo-800 rounded">
                    Intent: {item.result.intent} ({Math.round(item.result.confidence * 100)}%)
                  </span>
                  <span className="px-2 py-0.5 bg-emerald-100 text-emerald-800 rounded">
                    Tool: {item.result.tool_called}
                  </span>
                  <span className="px-2 py-0.5 bg-slate-200 text-slate-700 rounded">
                    Lang: {item.result.language_detected}
                  </span>
                </div>
              </>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}

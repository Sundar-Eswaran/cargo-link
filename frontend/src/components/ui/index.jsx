import { motion } from "framer-motion";
import { AlertCircle, CheckCircle2, Info, X } from "lucide-react";

export function Button({
  children,
  variant = "primary",
  size = "md",
  className = "",
  ...props
}) {
  const variants = {
    primary:
      "bg-amber-burnt hover:bg-[#b56a22] text-espresso-deep font-semibold shadow-sm border border-champagne/30",
    secondary:
      "bg-mocha hover:bg-mocha-dark text-champagne border border-champagne/30",
    ghost:
      "bg-transparent hover:bg-mocha/40 text-champagne border border-champagne/20",
    danger:
      "bg-crimson hover:bg-[#8d3327] text-cream font-semibold border border-red-300/20",
    sage:
      "bg-sage hover:bg-[#6a885c] text-espresso-deep font-semibold",
  };
  const sizes = {
    sm: "px-3 py-1.5 text-xs rounded-lg",
    md: "px-4 py-2 text-sm rounded-xl",
    lg: "px-6 py-3 text-base rounded-xl",
  };
  return (
    <button
      className={`inline-flex items-center justify-center gap-2 transition-all focus:outline-none focus:ring-2 focus:ring-champagne/70 disabled:opacity-45 disabled:cursor-not-allowed ${variants[variant]} ${sizes[size]} ${className}`}
      {...props}
    >
      {children}
    </button>
  );
}

export function Card({ children, className = "", light = false }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25 }}
      className={`rounded-2xl p-5 ${light ? "luxury-card-light" : "luxury-glass text-cream"} ${className}`}
    >
      {children}
    </motion.div>
  );
}

export function Badge({ children, tone = "gold", className = "" }) {
  const tones = {
    gold: "bg-champagne/20 text-champagne border-champagne/40",
    amber: "bg-amber-burnt/25 text-champagne border-amber-burnt/50",
    sage: "bg-sage/25 text-[#CFE3C4] border-sage/50",
    crimson: "bg-crimson/35 text-[#FFD7D0] border-crimson/60",
    neutral: "bg-mocha/60 text-cream/90 border-champagne/20",
  };
  return (
    <span
      className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-medium border ${tones[tone] || tones.gold} ${className}`}
    >
      {children}
    </span>
  );
}

export function Stat({ label, value, hint, tone = "gold" }) {
  return (
    <div className="luxury-glass rounded-xl p-4 space-y-1" title={hint || ""}>
      <div className="text-xs uppercase tracking-wider text-champagne/80 flex items-center justify-between gap-1">
        <span>{label}</span>
        {hint && (
          <span className="text-champagne/60 cursor-help" aria-label={hint}>
            <Info className="w-3.5 h-3.5" />
          </span>
        )}
      </div>
      <div
        className={`text-2xl font-display font-bold ${
          tone === "sage" ? "text-[#B8D8A8]" : tone === "crimson" ? "text-[#F7B2A8]" : "text-champagne"
        }`}
      >
        {value}
      </div>
      {hint && <div className="text-[11px] text-cream/65 leading-tight">{hint}</div>}
    </div>
  );
}

export function Stepper({ steps, currentStep, onStepClick }) {
  return (
    <nav aria-label="Workflow steps" className="w-full overflow-x-auto pb-2">
      <ol className="flex items-center min-w-[640px] gap-2">
        {steps.map((label, idx) => {
          const done = idx < currentStep;
          const active = idx === currentStep;
          return (
            <li key={label} className="flex-1 flex items-center gap-2">
              <button
                type="button"
                onClick={() => onStepClick && idx <= currentStep && onStepClick(idx)}
                disabled={!onStepClick || idx > currentStep}
                className={`flex items-center gap-2 w-full px-3 py-2 rounded-xl border text-left transition ${
                  active
                    ? "bg-amber-burnt text-espresso-deep border-champagne font-semibold"
                    : done
                    ? "bg-sage/25 text-champagne border-sage/50 hover:bg-sage/35"
                    : "bg-espresso-deep/60 text-cream/55 border-champagne/15"
                }`}
              >
                <span className="w-5 h-5 rounded-full flex items-center justify-center text-[11px] font-bold bg-espresso-deep/30 shrink-0">
                  {done ? "✓" : idx + 1}
                </span>
                <span className="text-xs truncate">{label}</span>
              </button>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}

export function Timeline({ items }) {
  if (!items || items.length === 0) {
    return <EmptyState title="No timeline events" description="Events will appear here as activity occurs." />;
  }
  return (
    <div className="relative pl-5 border-l border-champagne/30 space-y-4">
      {items.map((item, idx) => (
        <div key={item.id || idx} className="relative">
          <span
            className={`absolute -left-[25px] top-1 w-3 h-3 rounded-full border-2 border-espresso ${
              item.severity === "CRITICAL"
                ? "bg-crimson"
                : item.severity === "WARNING"
                ? "bg-amber-burnt"
                : "bg-champagne"
            }`}
          />
          <div className="text-xs text-champagne/75">{item.timestamp}</div>
          <div className="text-sm font-semibold text-cream">{item.title}</div>
          {item.detail && <div className="text-xs text-cream/75 mt-0.5">{item.detail}</div>}
        </div>
      ))}
    </div>
  );
}

export function Modal({ open, onClose, title, children, maxWidth = "max-w-4xl" }) {
  if (!open) return null;
  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={title}
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/75 backdrop-blur-sm"
    >
      <div className={`w-full ${maxWidth} luxury-glass rounded-2xl p-5 max-h-[90vh] overflow-y-auto space-y-4`}>
        <div className="flex items-center justify-between border-b border-champagne/20 pb-3">
          <h3 className="text-xl font-display font-bold text-champagne">{title}</h3>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="p-1.5 rounded-lg hover:bg-mocha text-champagne"
          >
            <X className="w-5 h-5" />
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}

export function Toast({ message, type = "info", onClose }) {
  if (!message) return null;
  const styles =
    type === "error"
      ? "bg-crimson text-cream border-red-300/40"
      : type === "success"
      ? "bg-sage text-espresso-deep border-champagne/40"
      : "bg-mocha text-champagne border-champagne/40";
  const Icon = type === "error" ? AlertCircle : type === "success" ? CheckCircle2 : Info;
  return (
    <div className={`fixed bottom-5 right-5 z-50 flex items-center gap-3 px-4 py-3 rounded-xl border shadow-xl max-w-md ${styles}`}>
      <Icon className="w-4 h-4 shrink-0" />
      <span className="text-xs font-medium">{message}</span>
      {onClose && (
        <button type="button" onClick={onClose} aria-label="Dismiss notification" className="ml-2 opacity-80 hover:opacity-100">
          <X className="w-4 h-4" />
        </button>
      )}
    </div>
  );
}

export function Skeleton({ className = "h-20 w-full" }) {
  return <div className={`animate-pulse rounded-xl bg-mocha/40 ${className}`} />;
}

export function EmptyState({ title, description, action }) {
  return (
    <div className="text-center py-8 px-4 border border-dashed border-champagne/25 rounded-2xl bg-espresso-deep/40 space-y-2">
      <div className="text-base font-display font-semibold text-champagne">{title}</div>
      {description && <p className="text-xs text-cream/70 max-w-md mx-auto">{description}</p>}
      {action && <div className="pt-2">{action}</div>}
    </div>
  );
}

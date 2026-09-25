"use client";

/**
 * Renders a single labelled progress bar. Used for Mastery, Confidence,
 * and Uncertainty -- kept as separate visual rows per concept (section 25:
 * "Do not collapse these into one score").
 */
export default function MetricBar({
  label,
  value,
  colorClass,
}: {
  label: string;
  value: number; // 0..1
  colorClass: string;
}) {
  const pct = Math.round(Math.max(0, Math.min(1, value)) * 100);
  return (
    <div className="mb-2">
      <div className="flex justify-between text-xs text-muted-foreground mb-1">
        <span>{label}</span>
        <span className="font-medium text-foreground">{pct}%</span>
      </div>
      <div className="progress-track">
        <div className={`progress-fill ${colorClass}`} style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

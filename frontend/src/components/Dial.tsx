import { scoreTone } from "../lib/format";

interface Props { value: number; size?: number; label?: string; name?: string; max?: number; tone?: "ok" | "signal" | "bad" | "brand" }

/** Compass-style gauge: 60 tick marks, a filled arc and an amber heading marker at the arc end. */
export function Dial({ value, size = 96, label, name, max = 100, tone }: Props) {
  const pct = Math.max(0, Math.min(1, value / max));
  const t = tone ?? scoreTone(pct * 100);
  const color = t === "brand" ? "var(--brand)" : `var(--${t})`;
  const r = size / 2 - 8, c = size / 2;
  const ticks = Array.from({ length: 60 }, (_, i) => {
    const a = (i / 60) * Math.PI * 2 - Math.PI / 2;
    const major = i % 5 === 0;
    const r1 = size / 2 - 2, r2 = r1 - (major ? 5 : 2.5);
    return { x1: c + r1 * Math.cos(a), y1: c + r1 * Math.sin(a), x2: c + r2 * Math.cos(a), y2: c + r2 * Math.sin(a), on: i / 60 <= pct && pct > 0, major };
  });
  const ang = pct * Math.PI * 2 - Math.PI / 2;
  const circ = 2 * Math.PI * (r - 6);
  return (
    <div className="dial" style={{ width: size, height: size }} role="img" aria-label={`${name ?? "Score"} ${Math.round(value)} out of ${max}`}>
      <svg width={size} height={size}>
        {ticks.map((t2, i) => (
          <line key={i} x1={t2.x1} y1={t2.y1} x2={t2.x2} y2={t2.y2} strokeWidth={t2.major ? 1.6 : 1} strokeLinecap="round" stroke={t2.on ? color : "var(--line-strong)"} opacity={t2.on ? 1 : 0.7} />
        ))}
        <circle cx={c} cy={c} r={r - 6} fill="none" stroke="var(--line)" strokeWidth={size > 80 ? 6 : 4} />
        <circle cx={c} cy={c} r={r - 6} fill="none" stroke={color} strokeWidth={size > 80 ? 6 : 4} strokeLinecap="round"
          strokeDasharray={`${circ * pct} ${circ}`} transform={`rotate(-90 ${c} ${c})`} style={{ transition: "stroke-dasharray .7s cubic-bezier(.2,.7,.2,1)" }} />
        {pct > 0 && <circle cx={c + (r - 6) * Math.cos(ang)} cy={c + (r - 6) * Math.sin(ang)} r={size > 80 ? 4.5 : 3.2} fill="var(--signal)" stroke="var(--surface)" strokeWidth="1.5" />}
      </svg>
      <div className="num" style={{ fontSize: size * 0.28 }}>
        <span>{Math.round(value)}{label && size >= 90 ? <small>{label}</small> : null}</span>
      </div>
    </div>
  );
}

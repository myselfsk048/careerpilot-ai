export function money(n: number | null | undefined, cur = "USD"): string {
  if (n == null) return "";
  try {
    return new Intl.NumberFormat("en", { style: "currency", currency: cur, notation: n >= 100000 ? "compact" : "standard", minimumFractionDigits: 0, maximumFractionDigits: 1 }).format(n);
  } catch { return `${cur} ${n}`; }
}
export function salaryRange(min: number | null, max: number | null, cur = "USD"): string {
  if (!min && !max) return "";
  if (min && max) return `${money(min, cur)} – ${money(max, cur)}`;
  return money(min ?? max, cur);
}
export function pct(x: number | null | undefined): string { return x == null ? "–" : `${Math.round(x * 100)}%`; }
export function timeAgo(iso: string, now = Date.now()): string {
  const s = Math.max(0, (now - new Date(iso).getTime()) / 1000);
  if (s < 60) return "just now";
  if (s < 3600) return `${Math.floor(s / 60)}m ago`;
  if (s < 86400) return `${Math.floor(s / 3600)}h ago`;
  if (s < 86400 * 30) return `${Math.floor(s / 86400)}d ago`;
  return new Date(iso).toLocaleDateString();
}
export function initials(name: string, email: string): string {
  const src = (name || email).trim();
  const parts = src.split(/[\s@.]+/).filter(Boolean);
  return ((parts[0]?.[0] ?? "?") + (parts[1]?.[0] ?? "")).toUpperCase();
}
export function scoreTone(score: number): "ok" | "signal" | "bad" { return score >= 70 ? "ok" : score >= 45 ? "signal" : "bad"; }
export const STATUS_LABEL: Record<string, string> = {
  saved: "Saved", applied: "Applied", screening: "Screening", interview: "Interview", offer: "Offer", rejected: "Rejected", withdrawn: "Withdrawn",
};
export function cap(s: string): string { return s.charAt(0).toUpperCase() + s.slice(1); }

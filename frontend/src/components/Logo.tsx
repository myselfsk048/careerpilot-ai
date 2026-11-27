export function LogoMark({ size = 36 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" aria-hidden="true">
      <rect width="64" height="64" rx="16" fill="#14203a" />
      <path d="M44 21a16 16 0 1 0 0 22" fill="none" stroke="#F4F2EC" strokeWidth="6" strokeLinecap="round" />
      <path d="M40 25l12 7-12 7 3-7z" fill="#FF9F1C" />
    </svg>
  );
}
export function Brand() {
  return (
    <div className="brand">
      <LogoMark />
      <div><b>CareerPilot</b><small>AI · Flight deck</small></div>
    </div>
  );
}

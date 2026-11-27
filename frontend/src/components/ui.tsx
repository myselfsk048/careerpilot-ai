import { useEffect, type ReactNode } from "react";
import { Icon } from "./Icon";

export function Chip({ children, tone = "" }: { children: ReactNode; tone?: "" | "ok" | "warn" | "bad" | "brand" }) {
  return <span className={`chip ${tone}`}>{children}</span>;
}
export function Bar({ value, tone = "" }: { value: number; tone?: "" | "ok" | "signal" | "bad" }) {
  return <div className={`bar ${tone}`} role="progressbar" aria-valuenow={Math.round(value * 100)} aria-valuemin={0} aria-valuemax={100}><i style={{ width: `${Math.max(0, Math.min(1, value)) * 100}%` }} /></div>;
}
export function Spinner({ label = "Loading" }: { label?: string }) {
  return <span className="row muted small" role="status"><span className="spin" /> {label}…</span>;
}
export function Empty({ icon = "spark", title, children, action }: { icon?: string; title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="empty">
      <Icon name={icon} size={30} />
      <h3>{title}</h3>
      {children && <p style={{ maxWidth: "46ch", margin: "0 auto" }}>{children}</p>}
      {action && <div style={{ marginTop: 16 }}>{action}</div>}
    </div>
  );
}
export function ErrorBox({ message }: { message: string }) { return <div className="error" role="alert">{message}</div>; }
export function Skeletons({ n = 3, h = 84 }: { n?: number; h?: number }) {
  return <div className="stack" aria-busy="true">{Array.from({ length: n }, (_, i) => <div key={i} className="skeleton" style={{ height: h }} />)}</div>;
}
export function PageHead({ eyebrow, title, children, actions }: { eyebrow?: string; title: string; children?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="page-head">
      <div>{eyebrow && <div className="eyebrow">{eyebrow}</div>}<h1>{title}</h1>{children && <p>{children}</p>}</div>
      {actions && <div className="row wrap">{actions}</div>}
    </div>
  );
}
export function Drawer({ onClose, children, label }: { onClose: () => void; children: ReactNode; label: string }) {
  useEffect(() => {
    const k = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [onClose]);
  return (
    <>
      <div className="drawer-bg" onClick={onClose} />
      <aside className="drawer" role="dialog" aria-modal="true" aria-label={label}>
        <div className="row between" style={{ marginBottom: 14 }}>
          <span className="eyebrow" style={{ margin: 0 }}>{label}</span>
          <button className="btn ghost sm" onClick={onClose} aria-label="Close"><Icon name="x" size={18} /></button>
        </div>
        {children}
      </aside>
    </>
  );
}
export function Modal({ onClose, children, label }: { onClose: () => void; children: ReactNode; label: string }) {
  useEffect(() => {
    const k = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [onClose]);
  return (
    <>
      <div className="drawer-bg" onClick={onClose} />
      <div className="modal" role="dialog" aria-modal="true" aria-label={label}>
        <div className="row between" style={{ marginBottom: 14 }}>
          <h2>{label}</h2>
          <button className="btn ghost sm" onClick={onClose} aria-label="Close"><Icon name="x" size={18} /></button>
        </div>
        {children}
      </div>
    </>
  );
}
export function SkillChips({ skills, tone = "", limit = 99 }: { skills: string[]; tone?: "" | "ok" | "warn" | "bad" | "brand"; limit?: number }) {
  return (
    <div className="chips">
      {skills.slice(0, limit).map((s) => <Chip key={s} tone={tone}>{s}</Chip>)}
      {skills.length > limit && <Chip>+{skills.length - limit}</Chip>}
    </div>
  );
}

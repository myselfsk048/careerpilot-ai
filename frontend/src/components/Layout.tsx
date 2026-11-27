import { NavLink, Outlet } from "react-router-dom";
import { useAuth, useTheme } from "../lib/hooks";
import { initials } from "../lib/format";
import { Icon } from "./Icon";
import { Brand, LogoMark } from "./Logo";

const NAV = [
  { to: "/", label: "Flight deck", short: "Home", icon: "home", end: true },
  { to: "/resume", label: "Resume lab", short: "Resume", icon: "file" },
  { to: "/jobs", label: "Explore jobs", short: "Jobs", icon: "search" },
  { to: "/tracker", label: "Flight plan", short: "Plan", icon: "route" },
  { to: "/skills", label: "Skill radar", short: "Skills", icon: "radar" },
  { to: "/insights", label: "Market pulse", short: "Market", icon: "chart" },
  { to: "/copilot", label: "Copilot", short: "Copilot", icon: "spark" },
];

export function Layout() {
  const { user, logout } = useAuth();
  const { theme, toggle } = useTheme();
  if (!user) return null;
  return (
    <div className="shell">
      <aside className="rail">
        <Brand />
        <nav className="nav" aria-label="Main">
          {NAV.map((n) => <NavLink key={n.to} to={n.to} end={n.end}><Icon name={n.icon} /> {n.label}</NavLink>)}
        </nav>
        <div className="rail-foot">
          <NavLink to="/settings" className="rail-btn" style={{ textDecoration: "none" }}><Icon name="gear" /> Settings</NavLink>
          <button className="rail-btn" onClick={toggle}><Icon name={theme === "dark" ? "sun" : "moon"} /> {theme === "dark" ? "Light" : "Dark"} mode</button>
          <div className="me">
            <div className="avatar">{initials(user.full_name, user.email)}</div>
            <div className="grow"><div className="nm">{user.full_name || "Pilot"}</div><div className="em">{user.email}</div></div>
            <button className="rail-btn" style={{ padding: 8 }} onClick={() => void logout()} aria-label="Sign out"><Icon name="out" size={18} /></button>
          </div>
        </div>
      </aside>
      <main className="main">
        <div className="mobile-top">
          <div className="row"><LogoMark size={32} /><b style={{ fontFamily: "var(--font-display)" }}>CareerPilot</b></div>
          <div className="row">
            <NavLink to="/settings" className="btn ghost sm" aria-label="Settings"><Icon name="gear" size={18} /></NavLink>
            <button className="btn ghost sm" onClick={toggle} aria-label="Toggle theme"><Icon name={theme === "dark" ? "sun" : "moon"} size={18} /></button>
            <button className="btn ghost sm" onClick={() => void logout()} aria-label="Sign out"><Icon name="out" size={18} /></button>
          </div>
        </div>
        <Outlet />
      </main>
      <nav className="tabbar" aria-label="Main mobile">
        {NAV.map((n) => <NavLink key={n.to} to={n.to} end={n.end}><Icon name={n.icon} size={20} />{n.short}</NavLink>)}
      </nav>
    </div>
  );
}

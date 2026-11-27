import { useState, type FormEvent } from "react";
import { Link, Navigate, useLocation } from "react-router-dom";
import { ApiError } from "../lib/api";
import { useAuth } from "../lib/hooks";
import { Icon } from "../components/Icon";
import { LogoMark } from "../components/Logo";
import { ErrorBox } from "../components/ui";

export function AuthPage({ mode }: { mode: "login" | "register" }) {
  const { user, login, register } = useAuth();
  const loc = useLocation();
  const [email, setEmail] = useState(""); const [password, setPassword] = useState(""); const [name, setName] = useState("");
  const [err, setErr] = useState(""); const [busy, setBusy] = useState(false);
  if (user) return <Navigate to={(loc.state as { from?: string } | null)?.from ?? "/"} replace />;
  const isReg = mode === "register";
  const submit = async (e: FormEvent) => {
    e.preventDefault(); setErr(""); setBusy(true);
    try { isReg ? await register(email, password, name) : await login(email, password); }
    catch (x) { setErr((x as ApiError).message); } finally { setBusy(false); }
  };
  return (
    <div className="auth">
      <section className="auth-art">
        <div className="row" style={{ gap: 12 }}><LogoMark size={42} /><b style={{ fontFamily: "var(--font-display)", fontSize: "1.3rem" }}>CareerPilot AI</b></div>
        <div>
          <h1>Fly your job search with instruments.</h1>
          <ul>
            {["Resume analysis that tells you exactly what to fix", "Semantic job search that understands roles, not just keywords", "Explainable match scores and a sequenced skill-gap plan", "A flight plan for every application, plus a grounded career copilot"].map((t) => (
              <li key={t}><Icon name="check" size={18} /> {t}</li>))}
          </ul>
        </div>
        <div className="xs" style={{ color: "#8d9bb5" }}>Your data stays in your own database.</div>
      </section>
      <section className="auth-form">
        <form onSubmit={(e) => void submit(e)}>
          <div><h2 style={{ fontSize: "1.6rem" }}>{isReg ? "Create your account" : "Welcome back"}</h2>
            <p className="muted" style={{ marginTop: 6 }}>{isReg ? "Start tracking, matching and improving." : "Sign in to continue to your flight deck."}</p></div>
          {err && <ErrorBox message={err} />}
          {isReg && <div className="field"><label htmlFor="name">Full name</label><input id="name" className="input" value={name} onChange={(e) => setName(e.target.value)} autoComplete="name" /></div>}
          <div className="field"><label htmlFor="email">Email</label><input id="email" type="email" required className="input" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" /></div>
          <div className="field"><label htmlFor="pw">Password</label><input id="pw" type="password" required minLength={isReg ? 8 : 1} className="input" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete={isReg ? "new-password" : "current-password"} />
            {isReg && <span className="hint">At least 8 characters.</span>}</div>
          <button className="btn primary" disabled={busy}>{busy ? "Please wait…" : isReg ? "Create account" : "Sign in"}</button>
          <p className="small muted" style={{ textAlign: "center" }}>
            {isReg ? <>Already have an account? <Link to="/login">Sign in</Link></> : <>New here? <Link to="/register">Create an account</Link></>}
          </p>
        </form>
      </section>
    </div>
  );
}

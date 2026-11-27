import { useState } from "react";
import { Link } from "react-router-dom";
import { Dial } from "../components/Dial";
import { Bar, Chip, Empty, ErrorBox, PageHead, Skeletons, SkillChips } from "../components/ui";
import { api } from "../lib/api";
import { pct } from "../lib/format";
import { useAsync, useAuth } from "../lib/hooks";
import type { Gap } from "../lib/types";

export function SkillRadar() {
  const { user } = useAuth();
  const roles = useAsync(() => api.get<{ name: string; core: string[]; nice: string[] }[]>("/skills/roles"), []);
  const [role, setRole] = useState(user?.preferences?.desired_roles?.[0] ?? "Backend Engineer");
  const gap = useAsync(() => api.get<Gap>(`/skills/gap?role=${encodeURIComponent(role)}`), [role]);
  const g = gap.data;
  return (
    <>
      <PageHead eyebrow="Skill radar" title="See the distance to your target role">Pick a target role. Priority combines the role's standard skill profile with live demand from similar jobs in your pool, then sequences what to learn first.</PageHead>
      <div className="row wrap" style={{ marginBottom: 16 }}>
        <label htmlFor="role" className="small" style={{ fontWeight: 600 }}>Target role</label>
        <select id="role" className="select" style={{ width: 280 }} value={role} onChange={(e) => setRole(e.target.value)}>
          {(roles.data ?? [{ name: role, core: [], nice: [] }]).map((r) => <option key={r.name}>{r.name}</option>)}</select>
      </div>
      {gap.error && (gap.error.status === 409 ? <Empty icon="file" title="Upload a resume first" action={<Link className="btn primary" to="/resume">Go to Resume lab</Link>}>The radar compares your detected skills to the role.</Empty> : <ErrorBox message={gap.error.message} />)}
      {gap.loading && !g && <Skeletons n={3} h={120} />}
      {g && (
        <div className="split">
          <div className="stack" style={{ gap: 16 }}>
            <section className="card row" style={{ gap: 20, flexWrap: "wrap" }}>
              <Dial value={(g.coverage ?? 0) * 100} size={112} label="coverage" name="Skill coverage" />
              <div className="grow"><h2>{g.target.title}</h2>
                <p className="muted small" style={{ margin: "4px 0 10px" }}>You cover {pct(g.coverage)} of the skills tracked for this role. Estimated {g.total_weeks} weeks of focused learning to close the highlighted gaps.</p>
                {g.data_note && <p className="hint">{g.data_note}</p>}</div>
            </section>
            <section className="card">
              <h2 style={{ marginBottom: 12 }}>Learning plan</h2>
              {g.plan.length === 0 ? <p className="muted small">No gaps found. Time to apply.</p> :
                <div className="plan">{g.plan.map((p) => (
                  <div key={p.skill} className="step">
                    <div className="n">{p.order}</div>
                    <div><div className="row wrap" style={{ gap: 8 }}><b>{p.skill}</b><Chip>{p.phase}</Chip></div>
                      <p className="small muted" style={{ marginTop: 3 }}>{p.practice_project}</p>
                      {p.prerequisites.length > 0 && <p className="xs faint" style={{ marginTop: 3 }}>Prerequisites: {p.prerequisites.join(", ")}</p>}</div>
                    <div className="mono small" style={{ textAlign: "right" }}>{p.est_weeks}w<div className="xs faint">from wk {p.starts_week}</div></div>
                  </div>))}</div>}
            </section>
          </div>
          <div className="stack" style={{ gap: 16 }}>
            <section className="card stack"><h2>You already have</h2>{g.strengths.length ? <SkillChips tone="ok" skills={g.strengths} /> : <p className="muted small">Nothing matched yet.</p>}</section>
            <section className="card stack"><h2>Priority gaps</h2>
              {g.missing.map((m) => (
                <div key={m.skill}><div className="row between small"><span className="row" style={{ gap: 6 }}><b>{m.skill}</b>{m.required && <Chip tone="bad">core</Chip>}{m.adjacent_strength && <Chip tone="warn">close to {m.adjacent_strength}</Chip>}</span>
                  <span className="mono xs muted">{m.market_share != null ? `${Math.round(m.market_share * 100)}% of jobs` : ""}</span></div>
                  <Bar value={Math.min(1, m.priority)} tone={m.required ? "bad" : "signal"} /></div>))}
            </section>
          </div>
        </div>
      )}
    </>
  );
}

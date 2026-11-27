import { Link } from "react-router-dom";
import { Empty, ErrorBox, PageHead, Skeletons, Chip } from "../components/ui";
import { api } from "../lib/api";
import { cap, money, pct, STATUS_LABEL } from "../lib/format";
import { useAsync } from "../lib/hooks";
import type { Insights as I } from "../lib/types";

export function Insights() {
  const ins = useAsync(() => api.get<I>("/insights"), []);
  const d = ins.data;
  const maxSal = Math.max(1, ...(d?.market.salary_by_seniority.map((s) => s.median_max) ?? [1]));
  const maxF = Math.max(1, ...(d?.personal.funnel.map((f) => f.count) ?? [1]));
  return (
    <>
      <PageHead eyebrow="Market pulse" title="What your job pool says about the market">Insights are computed from the jobs in your pool, so the more relevant postings you add, the sharper they get.</PageHead>
      {ins.error && <ErrorBox message={ins.error.message} />}
      {ins.loading && !d && <Skeletons n={3} h={160} />}
      {d && (
        <div className="grid" style={{ gap: 16 }}>
          {d.market.highlights.length > 0 && <section className="card"><ul style={{ margin: 0, paddingLeft: 18, display: "grid", gap: 6 }}>{d.market.highlights.map((h) => <li key={h}>{h}</li>)}</ul></section>}
          {d.market.jobs === 0 ? <Empty icon="chart" title="No market data yet" action={<Link className="btn primary" to="/jobs">Add jobs</Link>}>Add or import job postings to see skill demand and salary ranges.</Empty> : (
            <div className="grid g2">
              <section className="card stack">
                <div className="card-head" style={{ marginBottom: 0 }}><h2>Most in-demand skills</h2><div className="legend"><span><i className="dot" style={{ background: "var(--ok)" }} />you have it</span><span><i className="dot" style={{ background: "var(--signal)" }} />gap</span></div></div>
                {d.market.top_skills.map((s) => (
                  <div key={s.skill} className="row" style={{ gap: 10 }}>
                    <span className="small" style={{ width: 118, flex: "none" }}>{s.skill}</span>
                    <div className="grow bar"><i style={{ width: `${s.share * 100}%`, background: s.have ? "var(--ok)" : "var(--signal)" }} /></div>
                    <span className="mono xs muted" style={{ width: 40, textAlign: "right" }}>{pct(s.share)}</span></div>))}
              </section>
              <section className="card stack">
                <h2>Salary by level <span className="xs faint">(USD postings, median range)</span></h2>
                {d.market.salary_by_seniority.length === 0 ? <p className="muted small">No USD salary data in your pool.</p> : d.market.salary_by_seniority.map((s) => (
                  <div key={s.seniority}><div className="row between small"><span>{cap(s.seniority)} <span className="xs faint">({s.count})</span></span><span className="mono">{money(s.median_min)} – {money(s.median_max)}</span></div>
                    <div className="range"><i style={{ left: `${(s.median_min / maxSal) * 100}%`, right: `${100 - (s.median_max / maxSal) * 100}%` }} /></div></div>))}
                <hr className="divider" />
                <div className="row between small"><span>Remote-friendly share</span><b className="mono">{pct(d.market.remote_share)}</b></div>
                <div className="chips">{d.market.by_category.slice(0, 6).map((c) => <Chip key={c.category}>{c.category}: {c.mentions}</Chip>)}</div>
              </section>
            </div>)}
          <section className="card stack">
            <h2>Your application funnel</h2>
            {d.personal.total === 0 ? <p className="muted small">Track applications to see conversion rates.</p> : (
              <>
                {d.personal.funnel.map((f) => (
                  <div key={f.status} className="row" style={{ gap: 10 }}><span className="small row" style={{ width: 110, flex: "none" }}><span className={`wp ${f.status}`} style={{ marginRight: 8 }} />{STATUS_LABEL[f.status]}</span>
                    <div className="grow bar"><i style={{ width: `${(f.count / maxF) * 100}%` }} /></div><span className="mono small" style={{ width: 28, textAlign: "right" }}>{f.count}</span></div>))}
                <div className="row wrap small"><Chip>Interview rate {pct(d.personal.interview_rate)}</Chip><Chip>Offer rate {pct(d.personal.offer_rate)}</Chip></div>
                {d.personal.notes.map((n) => <p className="notice small" key={n}>{n}</p>)}
                {d.personal.stale.length > 0 && <div><h3 style={{ margin: "6px 0" }}>Needs a follow-up</h3>{d.personal.stale.map((s) => <div key={s.id} className="small muted">{s.company} · {s.title} · {s.days} days quiet ({s.status})</div>)}</div>}
              </>)}
          </section>
        </div>)}
    </>
  );
}

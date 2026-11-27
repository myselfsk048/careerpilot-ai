import { Link, useNavigate } from "react-router-dom";
import { Dial } from "../components/Dial";
import { Icon } from "../components/Icon";
import { Chip, Empty, PageHead, Skeletons } from "../components/ui";
import { api } from "../lib/api";
import { pct, timeAgo } from "../lib/format";
import { useAsync, useAuth } from "../lib/hooks";
import type { Insights, Job, Match, Resume } from "../lib/types";

type Rec = { job: Job; match: Match };

export function Dashboard() {
  const { user } = useAuth();
  const nav = useNavigate();
  const resume = useAsync(() => api.get<Resume>("/resumes/active").catch(() => null), []);
  const recs = useAsync(() => (resume.data ? api.get<Rec[]>("/recommendations?limit=5") : Promise.resolve([] as Rec[])), [resume.data?.id]);
  const ins = useAsync(() => api.get<Insights>("/insights"), []);
  const first = (user?.full_name || "").split(" ")[0];
  const hour = new Date().getHours();
  const greet = hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";
  const p = ins.data?.personal, mk = ins.data?.market;

  return (
    <>
      <PageHead eyebrow="Flight deck" title={`${greet}${first ? `, ${first}` : ""}`}>Your resume, the market and your pipeline at a glance.</PageHead>

      {!resume.loading && !resume.data && (
        <section className="card" style={{ marginBottom: 16, borderColor: "var(--brand)" }}>
          <div className="row between wrap">
            <div><h2>Start with your resume</h2><p className="muted small" style={{ marginTop: 4, maxWidth: "60ch" }}>Upload a PDF, DOCX or paste text. CareerPilot analyses it, extracts your skills and uses it to score every job.</p></div>
            <Link to="/resume" className="btn primary"><Icon name="upload" size={18} /> Upload resume</Link>
          </div>
        </section>
      )}

      <div className="grid g4" style={{ marginBottom: 16 }}>
        <div className="card kpi row" style={{ gap: 16 }}>
          {resume.data ? <Dial value={resume.data.analysis.score} size={84} name="Resume score" /> : <Dial value={0} size={84} name="Resume score" />}
          <div><div className="l" style={{ marginTop: 0 }}>Resume score</div><Link className="small" to="/resume">{resume.data ? "See feedback →" : "Upload →"}</Link></div>
        </div>
        <div className="card kpi"><div className="v mono">{p?.total ?? "–"}</div><div className="l">Applications tracked</div></div>
        <div className="card kpi"><div className="v mono">{pct(p?.interview_rate)}</div><div className="l">Interview rate ({p?.applied ?? 0} applied)</div></div>
        <div className="card kpi"><div className="v mono">{mk?.jobs ?? "–"}</div><div className="l">Jobs in your pool</div></div>
      </div>

      <div className="split">
        <section className="card">
          <div className="card-head"><div><h2>Best matches for you</h2><p className="small muted">Ranked by skills, profile similarity, experience and preferences.</p></div>
            <Link to="/jobs" className="btn sm">Explore all</Link></div>
          {recs.loading || resume.loading ? <Skeletons n={3} h={70} /> :
            !resume.data ? <Empty icon="file" title="No matches yet">Upload your resume to get personalised recommendations.</Empty> :
            (recs.data?.length ?? 0) === 0 ? <Empty icon="search" title="No jobs to match yet" action={<Link to="/jobs" className="btn primary">Add or import jobs</Link>}>Add job postings you are interested in, or load the sample dataset (see README).</Empty> :
            <div className="joblist">{recs.data!.map(({ job, match }) => (
              <button key={job.id} className="job" onClick={() => nav(`/jobs?open=${job.id}`)}>
                <Dial value={match.score} size={58} name="Match score" />
                <div className="grow"><h3>{job.title}</h3><div className="meta"><span>{job.company}</span>{job.location && <span>{job.location}</span>}{job.remote && <Chip tone="brand">Remote</Chip>}</div></div>
                <Chip tone={match.score >= 70 ? "ok" : match.score >= 45 ? "warn" : "bad"}>{match.label}</Chip>
              </button>))}</div>}
        </section>

        <div className="stack" style={{ gap: 16 }}>
          <section className="card">
            <h2 style={{ marginBottom: 10 }}>Pipeline</h2>
            {p && p.total > 0 ? (
              <div className="stack" style={{ gap: 8 }}>
                {p.funnel.filter((f) => f.count > 0).map((f) => (
                  <div key={f.status} className="row between small"><span className="row"><span className={`wp ${f.status}`} /> {f.status[0].toUpperCase() + f.status.slice(1)}</span><b className="mono">{f.count}</b></div>))}
                {p.notes.map((n) => <p key={n} className="notice small">{n}</p>)}
                {p.upcoming[0] && <p className="small muted">Next: <b>{p.upcoming[0].next_action || "follow up"}</b> · {p.upcoming[0].company} · {timeAgo(p.upcoming[0].when) === "just now" ? "now" : new Date(p.upcoming[0].when).toLocaleDateString()}</p>}
              </div>) : <p className="muted small">Nothing tracked yet. Add a job to your <Link to="/tracker">flight plan</Link>.</p>}
          </section>
          <section className="card">
            <h2 style={{ marginBottom: 10 }}>Market highlights</h2>
            {mk && mk.highlights.length > 0 ? <ul className="small" style={{ margin: 0, paddingLeft: 18, display: "grid", gap: 6 }}>{mk.highlights.map((h) => <li key={h}>{h}</li>)}</ul>
              : <p className="muted small">Highlights appear once you have jobs in your pool.</p>}
            <Link to="/insights" className="small" style={{ display: "inline-block", marginTop: 10 }}>Open market pulse →</Link>
          </section>
        </div>
      </div>
    </>
  );
}

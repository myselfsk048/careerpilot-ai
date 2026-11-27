import { useState } from "react";
import { api, ApiError } from "../lib/api";
import { cap, salaryRange } from "../lib/format";
import { useAsync, useToast } from "../lib/hooks";
import type { Gap, Job, Match, Tailor } from "../lib/types";
import { Dial } from "./Dial";
import { Icon } from "./Icon";
import { Bar, Chip, ErrorBox, Skeletons, SkillChips } from "./ui";

const COMP_LABEL: Record<string, string> = {
  skills: "Skills coverage", semantic: "Profile similarity (embeddings)", experience: "Experience fit", preferences: "Your preferences",
};

export function JobPanel({ job, onTracked, onDeleted }: { job: Job; onTracked?: () => void; onDeleted?: () => void }) {
  const toast = useToast();
  const m = useAsync(() => api.get<{ match: Match; gap: Gap }>(`/jobs/${job.id}/match`), [job.id]);
  const [tailor, setTailor] = useState<Tailor | null>(null);
  const [busy, setBusy] = useState("");

  const track = async () => {
    setBusy("track");
    try { await api.post("/applications", { job_id: job.id }); toast("Added to your flight plan", "ok"); onTracked?.(); }
    catch (e) { toast((e as ApiError).message, "bad"); }
    finally { setBusy(""); }
  };
  const runTailor = async () => {
    setBusy("tailor");
    try { setTailor(await api.post<Tailor>(`/jobs/${job.id}/tailor`)); }
    catch (e) { toast((e as ApiError).message, "bad"); }
    finally { setBusy(""); }
  };
  const remove = async () => {
    if (!confirm("Delete this job from your list?")) return;
    try { await api.del(`/jobs/${job.id}`); toast("Job deleted"); onDeleted?.(); } catch (e) { toast((e as ApiError).message, "bad"); }
  };

  const match = m.data?.match, gap = m.data?.gap;
  return (
    <div className="stack" style={{ gap: 18 }}>
      <div>
        <h2 style={{ fontSize: "1.4rem" }}>{job.title}</h2>
        <div className="row wrap muted small" style={{ marginTop: 6, gap: "4px 14px" }}>
          <b style={{ color: "var(--ink)" }}>{job.company}</b>
          {job.location && <span className="row" style={{ gap: 4 }}><Icon name="pin" size={14} />{job.location}</span>}
          {job.remote && <Chip tone="brand">Remote</Chip>}
          <Chip>{cap(job.seniority)}</Chip>
          {salaryRange(job.salary_min, job.salary_max, job.currency) && <span className="mono">{salaryRange(job.salary_min, job.salary_max, job.currency)}</span>}
        </div>
      </div>
      <div className="row wrap">
        <button className="btn primary" onClick={() => void track()} disabled={busy === "track"}><Icon name="plus" size={18} /> Add to flight plan</button>
        <button className="btn" onClick={() => void runTailor()} disabled={busy === "tailor" || !match}><Icon name="spark" size={18} /> {busy === "tailor" ? "Drafting…" : "Tailor application"}</button>
        {job.url && <a className="btn ghost" href={job.url} target="_blank" rel="noopener noreferrer">Open posting ↗</a>}
        {job.owner_id !== null && <button className="btn ghost danger" onClick={() => void remove()} aria-label="Delete job"><Icon name="trash" size={16} /></button>}
      </div>

      {m.loading && <Skeletons n={2} h={110} />}
      {m.error && (m.error.status === 409
        ? <div className="notice">Upload your resume in <a href="/resume">Resume lab</a> to see how well you match this role.</div>
        : <ErrorBox message={m.error.message} />)}

      {match && gap && (
        <>
          <section className="card">
            <div className="row" style={{ gap: 18, alignItems: "flex-start" }}>
              <Dial value={match.score} size={104} label="match" name="Match score" />
              <div className="grow stack" style={{ gap: 10 }}>
                <div><b style={{ fontSize: "1.1rem" }}>{match.label}</b></div>
                {(Object.keys(match.components) as (keyof Match["components"])[]).map((k) => (
                  <div key={k}>
                    <div className="row between xs muted"><span>{COMP_LABEL[k]}</span><span className="mono">{Math.round(match.components[k].score * 100)}% · weight {Math.round(match.components[k].weight * 100)}</span></div>
                    <Bar value={match.components[k].score} tone={match.components[k].score >= 0.7 ? "ok" : match.components[k].score >= 0.4 ? "signal" : "bad"} />
                  </div>
                ))}
              </div>
            </div>
            {match.notes.length > 0 && <ul className="small muted" style={{ margin: "14px 0 0", paddingLeft: 18 }}>{match.notes.map((n) => <li key={n}>{n}</li>)}</ul>}
          </section>

          <section className="card stack">
            <h3>Skills</h3>
            {match.matched_skills.length > 0 && <div><div className="xs faint" style={{ marginBottom: 6 }}>YOU HAVE</div><SkillChips tone="ok" skills={match.matched_skills.map((s) => s.skill)} /></div>}
            {match.related_skills.length > 0 && <div><div className="xs faint" style={{ marginBottom: 6 }}>RELATED EXPERIENCE (50% credit)</div>
              <div className="chips">{match.related_skills.map((s) => <Chip key={s.skill} tone="warn">{s.skill} ← {s.via}</Chip>)}</div></div>}
            {match.missing_required.length > 0 && <div><div className="xs faint" style={{ marginBottom: 6 }}>MISSING · REQUIRED</div><SkillChips tone="bad" skills={match.missing_required} /></div>}
            {match.missing_preferred.length > 0 && <div><div className="xs faint" style={{ marginBottom: 6 }}>MISSING · NICE TO HAVE</div><SkillChips skills={match.missing_preferred} /></div>}
          </section>

          {gap.plan.length > 0 && (
            <section className="card stack">
              <div className="row between"><h3>Closing the gap</h3><Chip tone="brand">≈ {gap.total_weeks} weeks</Chip></div>
              <div className="plan">
                {gap.plan.slice(0, 5).map((p) => (
                  <div className="step" key={p.skill}>
                    <div className="n">{p.order}</div>
                    <div><b>{p.skill}</b><div className="small muted">{p.practice_project}</div>
                      {p.prerequisites.length > 0 && <div className="xs faint">First: {p.prerequisites.join(", ")}</div>}</div>
                    <span className="chip mono">{p.est_weeks}w</span>
                  </div>
                ))}
              </div>
            </section>
          )}
        </>
      )}

      {tailor && (
        <section className="card stack">
          <div className="row between"><h3>Tailored application</h3><Chip tone={tailor.cover_letter_mode === "llm" ? "brand" : ""}>{tailor.cover_letter_mode === "llm" ? "AI-polished draft" : "Template draft"}</Chip></div>
          <div className="small">
            <b>Keywords to evidence (only if true for you):</b>
            <div style={{ margin: "6px 0" }}><SkillChips tone="warn" skills={[...tailor.keyword_alignment.add_if_true, ...tailor.keyword_alignment.nice_to_add_if_true]} /></div>
            <span className="muted">{tailor.keyword_alignment.advice}</span>
          </div>
          <textarea className="textarea" style={{ minHeight: 260 }} defaultValue={tailor.cover_letter} aria-label="Cover letter draft" />
          <div className="row"><button className="btn sm" onClick={() => { void navigator.clipboard?.writeText(tailor.cover_letter); toast("Copied", "ok"); }}><Icon name="copy" size={16} /> Copy</button>
            <span className="hint">Built only from sentences in your own resume. Review and personalise before sending.</span></div>
        </section>
      )}

      <section className="card">
        <h3 style={{ marginBottom: 8 }}>Description</h3>
        <p className="small" style={{ whiteSpace: "pre-wrap" }}>{job.description}</p>
      </section>
    </div>
  );
}

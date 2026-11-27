import { useRef, useState } from "react";
import { Dial } from "../components/Dial";
import { Icon } from "../components/Icon";
import { Bar, Chip, ErrorBox, PageHead, Skeletons, SkillChips, Spinner } from "../components/ui";
import { api, ApiError } from "../lib/api";
import { cap } from "../lib/format";
import { useAsync, useToast } from "../lib/hooks";
import type { Resume, ResumeSummary } from "../lib/types";

const COMP_LABEL: Record<string, string> = { contact: "Contact details", structure: "Structure & sections", skills: "Skills visibility", impact: "Measurable impact", action_language: "Action language", length: "Length" };

export function ResumeLab() {
  const toast = useToast();
  const active = useAsync(() => api.get<Resume>("/resumes/active").catch((e: ApiError) => { if (e.status === 404) return null; throw e; }), []);
  const list = useAsync(() => api.get<ResumeSummary[]>("/resumes"), []);
  const [busy, setBusy] = useState(false); const [err, setErr] = useState("");
  const [paste, setPaste] = useState(""); const [over, setOver] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  const done = (r: Resume) => { active.setData(r); list.reload(); toast("Resume analysed", "ok"); setPaste(""); };
  const upload = async (f: File) => {
    setErr(""); setBusy(true);
    try { const fd = new FormData(); fd.append("file", f); done(await api.upload<Resume>("/resumes", fd)); }
    catch (e) { setErr((e as ApiError).message); } finally { setBusy(false); }
  };
  const submitText = async () => {
    setErr(""); setBusy(true);
    try { done(await api.post<Resume>("/resumes/text", { text: paste })); }
    catch (e) { setErr((e as ApiError).message); } finally { setBusy(false); }
  };
  const activate = async (id: number) => { try { active.setData(await api.post<Resume>(`/resumes/${id}/activate`)); list.reload(); } catch (e) { toast((e as ApiError).message, "bad"); } };
  const remove = async (id: number) => {
    if (!confirm("Delete this resume version?")) return;
    await api.del(`/resumes/${id}`); active.reload(); list.reload();
  };
  const a = active.data?.analysis;

  return (
    <>
      <PageHead eyebrow="Resume lab" title="Know exactly how your resume reads">Upload a PDF, DOCX or text file. Analysis runs on your server; nothing is sent to a third party unless you enable an external AI provider.</PageHead>
      <div className="split">
        <div className="stack" style={{ gap: 16 }}>
          <section className="card stack">
            <div className={`dropzone ${over ? "over" : ""}`} role="button" tabIndex={0}
              onClick={() => fileRef.current?.click()} onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && fileRef.current?.click()}
              onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)}
              onDrop={(e) => { e.preventDefault(); setOver(false); const f = e.dataTransfer.files[0]; if (f) void upload(f); }}>
              <Icon name="upload" size={28} />
              <p style={{ fontWeight: 600, marginTop: 8 }}>{busy ? "Analysing…" : "Drop your resume here or click to browse"}</p>
              <p className="hint">PDF, DOCX, TXT or MD · up to 5 MB</p>
              <input ref={fileRef} type="file" accept=".pdf,.docx,.txt,.md" hidden onChange={(e) => { const f = e.target.files?.[0]; if (f) void upload(f); e.target.value = ""; }} />
            </div>
            <details><summary style={{ cursor: "pointer", fontWeight: 600 }}>Or paste resume text</summary>
              <div className="stack" style={{ marginTop: 10 }}>
                <textarea className="textarea" style={{ minHeight: 180 }} value={paste} onChange={(e) => setPaste(e.target.value)} placeholder="Paste your resume text (at least a few lines)…" aria-label="Resume text" />
                <button className="btn" disabled={busy || paste.trim().length < 80} onClick={() => void submitText()}>Analyse text</button>
              </div></details>
            {busy && <Spinner label="Reading and embedding your resume" />}
            {err && <ErrorBox message={err} />}
          </section>

          {active.loading ? <Skeletons n={2} h={160} /> : a && active.data ? (
            <>
              <section className="card">
                <div className="row" style={{ gap: 20, alignItems: "flex-start", flexWrap: "wrap" }}>
                  <Dial value={a.score} size={120} label="of 100" name="Resume score" />
                  <div className="grow stack" style={{ gap: 9, minWidth: 220 }}>
                    <div><h2>{active.data.filename}</h2><div className="row wrap small muted" style={{ gap: 6 }}>
                      <Chip>{cap(a.seniority)}</Chip><Chip>≈ {a.years_experience} yrs experience</Chip><Chip>{a.stats.words} words</Chip></div></div>
                    {Object.entries(a.components).map(([k, c]) => (
                      <div key={k}><div className="row between xs muted"><span>{COMP_LABEL[k] ?? k}</span><span className="mono">{c.score}/{c.max}</span></div>
                        <Bar value={c.score / c.max} tone={c.score / c.max >= 0.7 ? "ok" : c.score / c.max >= 0.4 ? "signal" : "bad"} /></div>))}
                  </div>
                </div>
              </section>
              <section className="card">
                <h2 style={{ marginBottom: 6 }}>What to improve</h2>
                {a.suggestions.length === 0 ? <p className="muted small">No major issues detected. Nicely done.</p> :
                  a.suggestions.map((s, i) => (
                    <div className="sug" key={i}><Chip tone={s.priority === "high" ? "bad" : s.priority === "medium" ? "warn" : ""}>{s.priority}</Chip><span className="small">{s.text}</span></div>))}
              </section>
            </>
          ) : null}
        </div>

        <div className="stack" style={{ gap: 16 }}>
          {a && (
            <>
              <section className="card stack">
                <h2>Skills detected ({a.skills.length})</h2>
                {Object.entries(a.skills_by_category).map(([cat, sk]) => (
                  <div key={cat}><div className="xs faint" style={{ marginBottom: 6, textTransform: "uppercase", letterSpacing: ".08em" }}>{cat.replace("_", " ")}</div><SkillChips skills={sk} tone="brand" /></div>))}
              </section>
              {a.likely_roles.length > 0 && (
                <section className="card stack">
                  <h2>Roles you fit today</h2>
                  {a.likely_roles.map((r) => (<div key={r.role}><div className="row between small"><span>{r.role}</span><span className="mono">{Math.round(r.fit * 100)}%</span></div><Bar value={r.fit} /></div>))}
                </section>)}
            </>
          )}
          <section className="card">
            <h2 style={{ marginBottom: 10 }}>Versions</h2>
            {(list.data ?? []).length === 0 ? <p className="muted small">No resumes yet.</p> : (
              <div className="stack" style={{ gap: 8 }}>{list.data!.map((r) => (
                <div key={r.id} className="row between small" style={{ gap: 8 }}>
                  <div className="grow" style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{r.filename}<div className="xs faint">{new Date(r.created_at).toLocaleDateString()} · score {r.score ?? "–"}</div></div>
                  {r.is_active ? <Chip tone="ok">Active</Chip> : <button className="btn sm" onClick={() => void activate(r.id)}>Use</button>}
                  <button className="btn ghost sm" aria-label={`Delete ${r.filename}`} onClick={() => void remove(r.id)}><Icon name="trash" size={16} /></button>
                </div>))}</div>)}
          </section>
        </div>
      </div>
    </>
  );
}

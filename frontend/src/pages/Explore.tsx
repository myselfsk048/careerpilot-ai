import { useEffect, useRef, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import { Dial } from "../components/Dial";
import { Icon } from "../components/Icon";
import { JobPanel } from "../components/JobPanel";
import { Chip, Drawer, Empty, ErrorBox, Modal, PageHead, Skeletons, SkillChips } from "../components/ui";
import { api, ApiError, qs } from "../lib/api";
import { cap, salaryRange } from "../lib/format";
import { useAsync, useToast } from "../lib/hooks";
import type { Job, SearchResult } from "../lib/types";

export function Explore() {
  const toast = useToast();
  const [params, setParams] = useSearchParams();
  const [q, setQ] = useState(""); const [applied, setApplied] = useState("");
  const [remote, setRemote] = useState(false); const [seniority, setSeniority] = useState(""); const [location, setLocation] = useState(""); const [minSalary, setMinSalary] = useState("");
  const [page, setPage] = useState(0);
  const [selected, setSelected] = useState<Job | null>(null);
  const [adding, setAdding] = useState(false); const [importing, setImporting] = useState(false);
  const PAGE = 12;

  const res = useAsync(() => api.get<SearchResult>("/jobs" + qs({ q: applied, remote: remote || undefined, seniority, location, min_salary: minSalary || undefined, limit: PAGE, offset: page * PAGE })),
    [applied, remote, seniority, location, minSalary, page]);

  const openId = params.get("open");
  useEffect(() => {
    if (!openId) return;
    api.get<Job>(`/jobs/${openId}`).then(setSelected).catch(() => toast("That job could not be found", "bad"));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [openId]);
  const close = () => { setSelected(null); if (openId) { params.delete("open"); setParams(params, { replace: true }); } };
  const submit = (e: FormEvent) => { e.preventDefault(); setPage(0); setApplied(q.trim()); };
  const total = res.data?.total ?? 0;

  return (
    <>
      <PageHead eyebrow="Explore jobs" title="Search by meaning, not just keywords"
        actions={<><button className="btn" onClick={() => setImporting(true)}><Icon name="upload" size={18} /> Import</button><button className="btn primary" onClick={() => setAdding(true)}><Icon name="plus" size={18} /> Add job</button></>}>
        Try “backend developer who knows k8s” or “people who work with LLMs and vector search”. Queries are expanded with the skills typical for the role.
      </PageHead>

      <form className="card stack" onSubmit={submit} role="search" style={{ marginBottom: 16 }}>
        <div className="row"><div className="grow" style={{ position: "relative" }}>
          <input className="input" style={{ paddingLeft: 38 }} value={q} onChange={(e) => setQ(e.target.value)} placeholder="Describe the role you want…" aria-label="Search jobs" />
          <span style={{ position: "absolute", left: 11, top: 10, color: "var(--ink-3)" }}><Icon name="search" size={19} /></span></div>
          <button className="btn primary">Search</button></div>
        <div className="row wrap" style={{ gap: 12 }}>
          <label className="toggle small"><input type="checkbox" checked={remote} onChange={(e) => { setRemote(e.target.checked); setPage(0); }} /> Remote only</label>
          <select className="select" style={{ width: 150 }} value={seniority} onChange={(e) => { setSeniority(e.target.value); setPage(0); }} aria-label="Seniority">
            <option value="">Any level</option>{["junior", "mid", "senior", "lead", "staff"].map((s) => <option key={s} value={s}>{cap(s)}</option>)}</select>
          <input className="input" style={{ width: 160 }} value={location} onChange={(e) => { setLocation(e.target.value); setPage(0); }} placeholder="Location" aria-label="Location" />
          <input className="input" style={{ width: 150 }} type="number" min={0} value={minSalary} onChange={(e) => { setMinSalary(e.target.value); setPage(0); }} placeholder="Min salary" aria-label="Minimum salary" />
        </div>
        {res.data && res.data.expanded_with.length > 0 && <div className="hint">Role-aware expansion added: {res.data.expanded_with.map((s) => <Chip key={s} tone="brand">{s}</Chip>)}</div>}
      </form>

      {res.error && <ErrorBox message={res.error.message} />}
      {res.loading && !res.data ? <Skeletons n={4} /> : res.data && total === 0 ? (
        <Empty icon="search" title={applied ? "No jobs matched" : "Your job pool is empty"} action={<button className="btn primary" onClick={() => setAdding(true)}>Add your first job</button>}>
          {applied ? "Try a broader description or remove filters." : "Paste a job description, import a CSV/JSON file, or load the sample dataset described in the README."}</Empty>
      ) : res.data && (
        <>
          <div className="row between small muted" style={{ marginBottom: 10 }}><span>{total} result{total === 1 ? "" : "s"}{res.data.has_resume ? " · match score from your active resume" : " · upload a resume to see match scores"}</span></div>
          <div className="joblist" style={{ opacity: res.loading ? 0.6 : 1 }}>
            {res.data.items.map(({ job, match }) => (
              <button key={job.id} className="job" onClick={() => setSelected(job)}>
                {match ? <Dial value={match.score} size={58} name="Match score" /> : <div className="avatar" style={{ width: 58, height: 58, borderRadius: 16 }}>{job.company[0]}</div>}
                <div className="grow">
                  <h3>{job.title}</h3>
                  <div className="meta"><span>{job.company}</span>{job.location && <span>{job.location}</span>}<span>{cap(job.seniority)}</span>
                    {salaryRange(job.salary_min, job.salary_max, job.currency) && <span className="mono">{salaryRange(job.salary_min, job.salary_max, job.currency)}</span>}{job.remote && <Chip tone="brand">Remote</Chip>}</div>
                  <div className="skills"><SkillChips skills={job.required_skills} limit={6} /></div>
                </div>
                {match && <div className="job-end"><Chip tone={match.score >= 70 ? "ok" : match.score >= 45 ? "warn" : "bad"}>{match.label}</Chip></div>}
              </button>))}
          </div>
          {total > PAGE && <div className="row" style={{ justifyContent: "center", marginTop: 16 }}>
            <button className="btn sm" disabled={page === 0} onClick={() => setPage(page - 1)}>Previous</button>
            <span className="small muted">Page {page + 1} of {Math.ceil(total / PAGE)}</span>
            <button className="btn sm" disabled={(page + 1) * PAGE >= total} onClick={() => setPage(page + 1)}>Next</button></div>}
        </>
      )}

      {selected && <Drawer label="Job details" onClose={close}><JobPanel job={selected} onDeleted={() => { close(); res.reload(); }} /></Drawer>}
      {adding && <AddJob onClose={() => setAdding(false)} onSaved={(j) => { setAdding(false); res.reload(); setSelected(j); }} />}
      {importing && <ImportJobs onClose={() => setImporting(false)} onDone={() => { setImporting(false); res.reload(); }} />}
    </>
  );
}

function AddJob({ onClose, onSaved }: { onClose: () => void; onSaved: (j: Job) => void }) {
  const [f, setF] = useState({ title: "", company: "", location: "", url: "", description: "" });
  const [err, setErr] = useState(""); const [busy, setBusy] = useState(false);
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });
  const submit = async (e: FormEvent) => {
    e.preventDefault(); setErr(""); setBusy(true);
    try { onSaved(await api.post<Job>("/jobs", { ...f, url: f.url.trim() })); } catch (x) { setErr((x as ApiError).message); } finally { setBusy(false); }
  };
  return (
    <Modal label="Add a job" onClose={onClose}>
      <form className="stack" onSubmit={(e) => void submit(e)}>
        <p className="small muted">Paste the posting. Skills, salary, years of experience, seniority and remote status are detected automatically.</p>
        {err && <ErrorBox message={err} />}
        <div className="grid g2"><div className="field"><label htmlFor="jt">Title</label><input id="jt" required className="input" value={f.title} onChange={set("title")} /></div>
          <div className="field"><label htmlFor="jc">Company</label><input id="jc" required className="input" value={f.company} onChange={set("company")} /></div></div>
        <div className="grid g2"><div className="field"><label htmlFor="jl">Location</label><input id="jl" className="input" value={f.location} onChange={set("location")} placeholder="City or Remote" /></div>
          <div className="field"><label htmlFor="ju">Posting URL (optional)</label><input id="ju" className="input" value={f.url} onChange={set("url")} placeholder="https://…" /></div></div>
        <div className="field"><label htmlFor="jd">Description</label><textarea id="jd" required minLength={20} className="textarea" style={{ minHeight: 200 }} value={f.description} onChange={set("description")} /></div>
        <div className="row" style={{ justifyContent: "flex-end" }}><button type="button" className="btn" onClick={onClose}>Cancel</button><button className="btn primary" disabled={busy}>{busy ? "Saving…" : "Save job"}</button></div>
      </form>
    </Modal>
  );
}

function ImportJobs({ onClose, onDone }: { onClose: () => void; onDone: () => void }) {
  const toast = useToast(); const ref = useRef<HTMLInputElement>(null);
  const [out, setOut] = useState<{ created: number; duplicates: number; errors: { row: number; error: string }[] } | null>(null);
  const [err, setErr] = useState("");
  const go = async (file: File) => {
    setErr("");
    try { const fd = new FormData(); fd.append("file", file); const r = await api.upload<NonNullable<typeof out>>("/jobs/import", fd); setOut(r); if (r.created) toast(`Imported ${r.created} job(s)`, "ok"); }
    catch (e) { setErr((e as ApiError).message); }
  };
  return (
    <Modal label="Import jobs" onClose={out ? onDone : onClose}>
      <div className="stack">
        <p className="small muted">CSV or JSON with columns/keys: <code>title, company, description</code> and optionally <code>location, remote, salary_min, salary_max, url, seniority</code>. Max 500 rows.</p>
        {err && <ErrorBox message={err} />}
        <input ref={ref} type="file" accept=".csv,.json" hidden onChange={(e) => { const f = e.target.files?.[0]; if (f) void go(f); e.target.value = ""; }} />
        <button className="btn primary" onClick={() => ref.current?.click()}><Icon name="upload" size={18} /> Choose file</button>
        {out && <div className="card flat"><b>{out.created} created</b> · {out.duplicates} duplicates skipped · {out.errors.length} row error(s)
          {out.errors.map((e) => <div key={e.row} className="small muted">Row {e.row}: {e.error}</div>)}
          <div style={{ marginTop: 10 }}><button className="btn sm" onClick={onDone}>Done</button></div></div>}
      </div>
    </Modal>
  );
}

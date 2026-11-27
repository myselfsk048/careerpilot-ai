import { useState } from "react";
import { Link } from "react-router-dom";
import { Icon } from "../components/Icon";
import { Chip, Drawer, Empty, ErrorBox, Modal, PageHead, Skeletons } from "../components/ui";
import { api, ApiError } from "../lib/api";
import { STATUS_LABEL, timeAgo } from "../lib/format";
import { useAsync, useToast } from "../lib/hooks";
import { STATUSES, type AppEvent, type Application, type Status } from "../lib/types";

export function Tracker() {
  const toast = useToast();
  const apps = useAsync(() => api.get<Application[]>("/applications"), []);
  const [sel, setSel] = useState<Application | null>(null);
  const [adding, setAdding] = useState(false);
  const [drag, setDrag] = useState<number | null>(null); const [over, setOver] = useState<Status | null>(null);

  const move = async (id: number, status: Status) => {
    const cur = apps.data?.find((a) => a.id === id);
    if (!cur || cur.status === status) return;
    apps.setData((apps.data ?? []).map((a) => (a.id === id ? { ...a, status } : a))); // optimistic
    try { await api.patch(`/applications/${id}`, { status }); apps.reload(); }
    catch (e) { toast((e as ApiError).message, "bad"); apps.reload(); }
  };
  const by = (s: Status) => (apps.data ?? []).filter((a) => a.status === s);

  return (
    <>
      <PageHead eyebrow="Flight plan" title="Every application, one route"
        actions={<button className="btn primary" onClick={() => setAdding(true)}><Icon name="plus" size={18} /> Add manually</button>}>
        Drag cards between waypoints or open one to add notes, next actions and see its timeline.
      </PageHead>
      {apps.error && <ErrorBox message={apps.error.message} />}
      {apps.loading && !apps.data ? <Skeletons n={3} h={140} /> : (apps.data ?? []).length === 0 ? (
        <Empty icon="route" title="Your flight plan is empty" action={<Link className="btn primary" to="/jobs">Find jobs to track</Link>}>Save jobs from Explore or add an application manually.</Empty>
      ) : (
        <div className="board">
          {STATUSES.map((s) => (
            <section key={s} className={`col ${over === s ? "over" : ""}`} aria-label={STATUS_LABEL[s]}
              onDragOver={(e) => { e.preventDefault(); setOver(s); }} onDragLeave={() => setOver(null)}
              onDrop={(e) => { e.preventDefault(); setOver(null); if (drag !== null) void move(drag, s); setDrag(null); }}>
              <div className="col-head"><span className={`wp ${s}`} />{STATUS_LABEL[s]}<span className="count">{by(s).length}</span></div>
              {by(s).map((a) => (
                <button key={a.id} className={`tcard ${drag === a.id ? "dragging" : ""}`} draggable onDragStart={() => setDrag(a.id)} onDragEnd={() => { setDrag(null); setOver(null); }} onClick={() => setSel(a)}>
                  <div className="t">{a.title}</div><div className="c">{a.company}</div>
                  <div className="row wrap xs faint" style={{ marginTop: 8, gap: 8 }}><span>{timeAgo(a.updated_at)}</span>{a.next_action && <Chip tone="warn">{a.next_action}</Chip>}</div>
                  <select className="select" style={{ marginTop: 8, padding: "4px 8px", fontSize: ".8rem" }} value={a.status} aria-label={`Move ${a.title}`}
                    onClick={(e) => e.stopPropagation()} onChange={(e) => void move(a.id, e.target.value as Status)}>
                    {STATUSES.map((x) => <option key={x} value={x}>{STATUS_LABEL[x]}</option>)}</select>
                </button>))}
            </section>))}
        </div>
      )}
      {sel && <Drawer label="Application" onClose={() => setSel(null)}><Detail key={sel.id} app={sel} onChanged={(a) => { setSel(a); apps.reload(); }} onDeleted={() => { setSel(null); apps.reload(); }} /></Drawer>}
      {adding && <AddManual onClose={() => setAdding(false)} onSaved={() => { setAdding(false); apps.reload(); }} />}
    </>
  );
}

function toLocal(iso: string | null): string { return iso ? new Date(iso).toISOString().slice(0, 16) : ""; }

function Detail({ app, onChanged, onDeleted }: { app: Application; onChanged: (a: Application) => void; onDeleted: () => void }) {
  const toast = useToast();
  const ev = useAsync(() => api.get<AppEvent[]>(`/applications/${app.id}/events`), [app.id, app.status]);
  const [notes, setNotes] = useState(app.notes); const [next, setNext] = useState(app.next_action); const [when, setWhen] = useState(toLocal(app.next_action_at));
  const save = async () => {
    try {
      const a = await api.patch<Application>(`/applications/${app.id}`, { notes, next_action: next, next_action_at: when ? new Date(when).toISOString() : null });
      onChanged(a); toast("Saved", "ok");
    } catch (e) { toast((e as ApiError).message, "bad"); }
  };
  const remove = async () => { if (confirm("Remove this application?")) { await api.del(`/applications/${app.id}`); onDeleted(); } };
  return (
    <div className="stack" style={{ gap: 16 }}>
      <div><h2 style={{ fontSize: "1.35rem" }}>{app.title}</h2><p className="muted">{app.company}</p></div>
      <div className="row wrap"><span className={`wp ${app.status}`} /><b>{STATUS_LABEL[app.status]}</b>{app.job_id && <Link className="btn sm" to={`/jobs?open=${app.job_id}`}>View job</Link>}</div>
      <div className="field"><label htmlFor="nx">Next action</label><input id="nx" className="input" value={next} onChange={(e) => setNext(e.target.value)} placeholder="e.g. Send follow-up email" /></div>
      <div className="field"><label htmlFor="nw">When</label><input id="nw" type="datetime-local" className="input" value={when} onChange={(e) => setWhen(e.target.value)} /></div>
      <div className="field"><label htmlFor="nt">Notes</label><textarea id="nt" className="textarea" value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="Recruiter name, interview topics, salary talk…" /></div>
      <div className="row"><button className="btn primary" onClick={() => void save()}>Save</button><button className="btn danger" onClick={() => void remove()}><Icon name="trash" size={16} /> Remove</button></div>
      <div><h3 style={{ marginBottom: 10 }}>Timeline</h3>
        <ul className="timeline">{(ev.data ?? []).map((e) => (
          <li key={e.id}><b>{STATUS_LABEL[e.to_status]}</b>{e.from_status && <span className="muted small"> from {STATUS_LABEL[e.from_status]}</span>}<div className="xs faint">{new Date(e.created_at).toLocaleString()}{e.note ? ` · ${e.note}` : ""}</div></li>))}</ul></div>
    </div>
  );
}

function AddManual({ onClose, onSaved }: { onClose: () => void; onSaved: () => void }) {
  const [company, setCompany] = useState(""); const [title, setTitle] = useState(""); const [status, setStatus] = useState<Status>("applied"); const [err, setErr] = useState("");
  const go = async () => { try { await api.post("/applications", { company, title, status }); onSaved(); } catch (e) { setErr((e as ApiError).message); } };
  return (
    <Modal label="Add application" onClose={onClose}>
      <div className="stack">
        {err && <ErrorBox message={err} />}
        <div className="field"><label htmlFor="mc">Company</label><input id="mc" className="input" value={company} onChange={(e) => setCompany(e.target.value)} /></div>
        <div className="field"><label htmlFor="mt">Role</label><input id="mt" className="input" value={title} onChange={(e) => setTitle(e.target.value)} /></div>
        <div className="field"><label htmlFor="ms">Status</label><select id="ms" className="select" value={status} onChange={(e) => setStatus(e.target.value as Status)}>{STATUSES.map((s) => <option key={s} value={s}>{STATUS_LABEL[s]}</option>)}</select></div>
        <div className="row" style={{ justifyContent: "flex-end" }}><button className="btn" onClick={onClose}>Cancel</button><button className="btn primary" disabled={!company || !title} onClick={() => void go()}>Add</button></div>
      </div>
    </Modal>
  );
}

import { useEffect, useRef, useState, type FormEvent } from "react";
import { Icon } from "../components/Icon";
import { Chip, PageHead } from "../components/ui";
import { api, ApiError } from "../lib/api";
import { useAsync, useToast } from "../lib/hooks";
import type { ChatMsg, Source } from "../lib/types";

const SUGGESTIONS = ["Which skills am I missing to become an AI engineer?", "How can I improve my resume?", "Which jobs fit me best right now?", "Where did I improve performance in my past roles?", "What does my application pipeline look like?"];

function Sources({ list }: { list: Source[] }) {
  if (!list.length) return null;
  return (
    <details style={{ marginTop: 10 }}><summary className="xs muted" style={{ cursor: "pointer" }}>{list.length} source{list.length > 1 ? "s" : ""} used</summary>
      <div className="stack" style={{ gap: 6, marginTop: 8 }}>{list.map((s) => <div className="src" key={s.ref}><b>[{s.ref}] {s.title}</b><div>{s.text.slice(0, 220)}{s.text.length > 220 ? "…" : ""}</div></div>)}</div></details>
  );
}

export function Copilot() {
  const toast = useToast();
  const hist = useAsync(() => api.get<ChatMsg[]>("/assistant/history"), []);
  const [msgs, setMsgs] = useState<ChatMsg[]>([]); const [q, setQ] = useState(""); const [busy, setBusy] = useState(false);
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { if (hist.data) setMsgs(hist.data); }, [hist.data]);
  useEffect(() => { end.current?.scrollIntoView({ behavior: "smooth" }); }, [msgs, busy]);

  const ask = async (text: string) => {
    if (!text.trim() || busy) return;
    setMsgs((m) => [...m, { role: "user", content: text }]); setQ(""); setBusy(true);
    try {
      const r = await api.post<{ answer: string; sources: Source[]; mode: string }>("/assistant/ask", { question: text });
      setMsgs((m) => [...m, { role: "assistant", content: r.answer, sources: r.sources, mode: r.mode }]);
    } catch (e) { toast((e as ApiError).message, "bad"); } finally { setBusy(false); }
  };
  const clear = async () => { await api.del("/assistant/history"); setMsgs([]); };
  const lastMode = [...msgs].reverse().find((m) => m.mode)?.mode;

  return (
    <>
      <PageHead eyebrow="Copilot" title="Ask about your own career data"
        actions={<>{lastMode && <Chip tone={lastMode === "llm" ? "brand" : "warn"}>{lastMode === "llm" ? "Language model" : "Offline mode"}</Chip>}{msgs.length > 0 && <button className="btn sm" onClick={() => void clear()}><Icon name="trash" size={16} /> Clear</button>}</>}>
        Answers are grounded in your resume, saved jobs and tracker notes through retrieval, and cite their sources. Without a configured language model, it answers from your analytics directly.
      </PageHead>
      <section className="card chat">
        <div className="msgs" aria-live="polite">
          {msgs.length === 0 && !busy && (
            <div className="stack" style={{ margin: "auto", textAlign: "center", alignItems: "center", gap: 14 }}>
              <Icon name="spark" size={32} /><h3>What would you like to know?</h3>
              <div className="chips" style={{ justifyContent: "center", maxWidth: 640 }}>{SUGGESTIONS.map((s) => <button key={s} className="chip brand" style={{ cursor: "pointer", border: 0 }} onClick={() => void ask(s)}>{s}</button>)}</div>
            </div>)}
          {msgs.map((m, i) => (
            <div key={i} className={`msg ${m.role}`}>{m.content}{m.role === "assistant" && m.sources && <Sources list={m.sources} />}</div>))}
          {busy && <div className="msg assistant"><span className="spin" /> Thinking…</div>}
          <div ref={end} />
        </div>
        <form className="composer" onSubmit={(e: FormEvent) => { e.preventDefault(); void ask(q); }}>
          <input className="input" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Ask about skills, resume, jobs or your pipeline…" aria-label="Ask the copilot" maxLength={1000} />
          <button className="btn primary" disabled={busy || q.trim().length < 2}><Icon name="send" size={18} /> Send</button>
        </form>
      </section>
    </>
  );
}

import { useState } from "react";
import { PageHead } from "../components/ui";
import { api, ApiError } from "../lib/api";
import { useAuth, useToast } from "../lib/hooks";
import type { User } from "../lib/types";

export function Settings() {
  const { user, setUser } = useAuth(); const toast = useToast();
  const p = user?.preferences ?? {};
  const [name, setName] = useState(user?.full_name ?? "");
  const [locations, setLocations] = useState((p.locations ?? []).join(", "));
  const [roles, setRoles] = useState((p.desired_roles ?? []).join(", "));
  const [remote, setRemote] = useState(!!p.remote_only);
  const [salary, setSalary] = useState(p.min_salary ? String(p.min_salary) : "");
  const list = (s: string) => s.split(",").map((x) => x.trim()).filter(Boolean);
  const save = async () => {
    try {
      const u = await api.patch<User>("/auth/me", { full_name: name, preferences: { desired_roles: list(roles), locations: list(locations), remote_only: remote, min_salary: salary ? Number(salary) : null } });
      setUser(u); toast("Settings saved", "ok");
    } catch (e) { toast((e as ApiError).message, "bad"); }
  };
  return (
    <>
      <PageHead eyebrow="Settings" title="Profile & preferences">Preferences feed the “preferences” part of every match score.</PageHead>
      <section className="card stack" style={{ maxWidth: 640 }}>
        <div className="field"><label htmlFor="n">Full name</label><input id="n" className="input" value={name} onChange={(e) => setName(e.target.value)} /></div>
        <div className="field"><label htmlFor="r">Target roles</label><input id="r" className="input" value={roles} onChange={(e) => setRoles(e.target.value)} placeholder="Backend Engineer, AI / LLM Engineer" /><span className="hint">Comma separated. The first one is preselected in Skill radar.</span></div>
        <div className="field"><label htmlFor="l">Preferred locations</label><input id="l" className="input" value={locations} onChange={(e) => setLocations(e.target.value)} placeholder="Mumbai, Bengaluru" /></div>
        <div className="field"><label htmlFor="s">Minimum salary (same currency as postings)</label><input id="s" type="number" min={0} className="input" value={salary} onChange={(e) => setSalary(e.target.value)} /></div>
        <label className="toggle"><input type="checkbox" checked={remote} onChange={(e) => setRemote(e.target.checked)} /> Prefer remote roles only</label>
        <div><button className="btn primary" onClick={() => void save()}>Save changes</button></div>
      </section>
    </>
  );
}

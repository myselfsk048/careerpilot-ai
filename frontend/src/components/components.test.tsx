import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { vi } from "vitest";
import { Dial } from "./Dial";
import { Chip, Empty, SkillChips } from "./ui";
import { AuthProvider, ToastProvider } from "../lib/hooks";
import { AuthPage } from "../pages/Auth";
import { Tracker } from "../pages/Tracker";

function mockFetch(routes: Record<string, { status?: number; body?: unknown }>) {
  const calls: { url: string; method: string; body?: string }[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const method = init?.method ?? "GET";
    calls.push({ url, method, body: init?.body as string | undefined });
    const r = routes[`${method} ${url}`] ?? { status: 404, body: { detail: "not mocked" } };
    return { ok: (r.status ?? 200) < 400, status: r.status ?? 200, json: async () => r.body ?? {} } as Response;
  }));
  return calls;
}
const wrap = (ui: React.ReactNode, path = "/") => (
  <MemoryRouter initialEntries={[path]}><ToastProvider><AuthProvider>{ui}</AuthProvider></ToastProvider></MemoryRouter>
);
afterEach(() => vi.unstubAllGlobals());

describe("Dial", () => {
  it("exposes an accessible score", () => {
    render(<Dial value={72} label="match" name="Match score" />);
    expect(screen.getByRole("img", { name: "Match score 72 out of 100" })).toBeInTheDocument();
  });
  it("clamps out-of-range values", () => {
    render(<Dial value={250} />);
    expect(screen.getByRole("img")).toHaveAttribute("aria-label", expect.stringContaining("250"));
  });
});

describe("ui kit", () => {
  it("renders chips, limits skill lists and empty states", () => {
    render(<><Chip tone="ok">fine</Chip><SkillChips skills={["a", "b", "c", "d"]} limit={2} /><Empty title="Nothing here">Add one</Empty></>);
    expect(screen.getByText("fine")).toHaveClass("ok");
    expect(screen.getByText("+2")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Nothing here" })).toBeInTheDocument();
  });
});

describe("AuthPage", () => {
  it("shows server errors on failed login and sends credentials", async () => {
    const calls = mockFetch({
      "GET /api/v1/auth/me": { status: 401, body: { detail: "Not authenticated" } },
      "POST /api/v1/auth/login": { status: 401, body: { detail: "Incorrect email or password." } },
    });
    render(wrap(<AuthPage mode="login" />, "/login"));
    fireEvent.change(await screen.findByLabelText("Email"), { target: { value: "a@b.co" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "wrongpass" } });
    fireEvent.click(screen.getByRole("button", { name: /sign in/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Incorrect email or password.");
    expect(JSON.parse(calls.find((c) => c.url.endsWith("/auth/login"))!.body!)).toEqual({ email: "a@b.co", password: "wrongpass" });
  });
  it("register form enforces password length hint", async () => {
    mockFetch({ "GET /api/v1/auth/me": { status: 401, body: {} } });
    render(wrap(<AuthPage mode="register" />, "/register"));
    expect(await screen.findByLabelText("Password")).toHaveAttribute("minlength", "8");
    expect(screen.getByLabelText("Full name")).toBeInTheDocument();
  });
});

describe("Tracker", () => {
  const app = (id: number, status: string) => ({ id, job_id: null, company: `Co${id}`, title: `Role${id}`, status, notes: "", applied_at: null, next_action: "", next_action_at: null, created_at: "2026-01-01T00:00:00Z", updated_at: new Date().toISOString() });
  it("groups applications by status and moves one via the status select", async () => {
    const calls = mockFetch({
      "GET /api/v1/applications": { body: [app(1, "saved"), app(2, "interview")] },
      "PATCH /api/v1/applications/1": { body: app(1, "applied") },
    });
    render(wrap(<Tracker />, "/tracker"));
    const saved = await screen.findByRole("region", { name: "Saved" });
    expect(saved).toHaveTextContent("Role1");
    expect(screen.getByRole("region", { name: "Interview" })).toHaveTextContent("Role2");
    fireEvent.change(screen.getByLabelText("Move Role1"), { target: { value: "applied" } });
    await waitFor(() => expect(calls.some((c) => c.method === "PATCH" && c.body === JSON.stringify({ status: "applied" }))).toBe(true));
  });
  it("shows an empty state with a call to action", async () => {
    mockFetch({ "GET /api/v1/applications": { body: [] } });
    render(wrap(<Tracker />, "/tracker"));
    expect(await screen.findByText(/flight plan is empty/i)).toBeInTheDocument();
  });
});

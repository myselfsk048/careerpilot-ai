import { errorMessage, qs } from "./api";
import { initials, money, pct, salaryRange, scoreTone, timeAgo } from "./format";

describe("format", () => {
  it("formats salary ranges and money", () => {
    expect(salaryRange(90000, 120000, "USD")).toContain("–");
    expect(salaryRange(null, null)).toBe("");
    expect(money(null)).toBe("");
    expect(money(1800000, "INR")).toMatch(/\d/);
  });
  it("pct / tone / initials", () => {
    expect(pct(0.456)).toBe("46%");
    expect(pct(null)).toBe("–");
    expect(scoreTone(80)).toBe("ok"); expect(scoreTone(50)).toBe("signal"); expect(scoreTone(10)).toBe("bad");
    expect(initials("Ana Rao", "a@b.c")).toBe("AR");
    expect(initials("", "bob@example.com")).toBe("BE");
  });
  it("timeAgo", () => {
    const now = Date.now();
    expect(timeAgo(new Date(now - 5_000).toISOString(), now)).toBe("just now");
    expect(timeAgo(new Date(now - 3 * 3600_000).toISOString(), now)).toBe("3h ago");
    expect(timeAgo(new Date(now - 2 * 86400_000).toISOString(), now)).toBe("2d ago");
  });
});

describe("api helpers", () => {
  it("builds query strings, skipping empties", () => {
    expect(qs({ q: "a b", remote: true, x: "", y: undefined, n: 0 })).toBe("?q=a+b&remote=true&n=0");
    expect(qs({})).toBe("");
  });
  it("extracts error messages from FastAPI shapes", () => {
    expect(errorMessage({ detail: "Nope" }, 400)).toBe("Nope");
    expect(errorMessage({ detail: [{ loc: ["body", "email"], msg: "bad email" }] }, 422)).toBe("email: bad email");
    expect(errorMessage(null, 500)).toMatch(/our side/);
    expect(errorMessage(null, 404)).toBe("Request failed (404)");
  });
});

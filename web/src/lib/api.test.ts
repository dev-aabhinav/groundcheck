import { describe, expect, it } from "vitest";
import { errorFromResponse, resolveApiUrl } from "./api";

function response(status: number, body: unknown, headers: Record<string, string> = {}) {
  return new Response(JSON.stringify(body), { status, headers });
}

describe("errorFromResponse", () => {
  it("turns a FastAPI validation error into field-by-field text", async () => {
    const error = await errorFromResponse(
      response(422, {
        detail: [{ loc: ["body", "sources", 0], msg: "each source needs a url or a non-empty text" }],
      }),
    );
    expect(error.kind).toBe("validation");
    expect(error.message).toBe("sources → 0: each source needs a url or a non-empty text");
  });

  it("reads Retry-After on 429 and 503", async () => {
    const limited = await errorFromResponse(response(429, { detail: "x" }, { "Retry-After": "42" }));
    expect([limited.kind, limited.retryAfterSeconds]).toEqual(["rate_limit", 42]);
    const busy = await errorFromResponse(response(503, { detail: "x" }, { "Retry-After": "10" }));
    expect([busy.kind, busy.retryAfterSeconds]).toEqual(["busy", 10]);
  });

  it("survives a body that is not JSON", async () => {
    const error = await errorFromResponse(new Response("<html>bad gateway</html>", { status: 502 }));
    expect(error.kind).toBe("server");
    expect(error.message).toContain("502");
  });
});

describe("resolveApiUrl", () => {
  it("uses the configured URL, without a trailing slash", () => {
    expect(resolveApiUrl("https://api.example.org/", "production")).toBe("https://api.example.org");
  });
  it("falls back to a local API outside production builds", () => {
    expect(resolveApiUrl(undefined, "development")).toBe("http://localhost:8000");
    expect(resolveApiUrl("  ", "test")).toBe("http://localhost:8000");
  });
  it("means 'no live API' in a production build with nothing set", () => {
    expect(resolveApiUrl(undefined, "production")).toBeNull();
    expect(resolveApiUrl("", "production")).toBeNull();
  });
});

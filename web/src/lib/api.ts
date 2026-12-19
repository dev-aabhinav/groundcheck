// The only module that talks to the GroundCheck API.
//
// Types come from src/lib/api-schema.ts, which is generated from the API's
// OpenAPI schema (`npm run gen:types`), so a renamed field in Python becomes a
// TypeScript error here instead of a blank space on the page.
import type { components } from "./api-schema";

type Schemas = components["schemas"];
export type CheckRequest = Schemas["CheckRequest"];
export type SourceIn = Schemas["SourceIn"];
export type CheckReport = Schemas["CheckReport"];
export type CheckResponse = Schemas["CheckResponse"];
export type ClaimReport = Schemas["ClaimReport"];
export type SourceReport = Schemas["SourceReport"];
export type Fix = Schemas["Fix"];
export type Label = Schemas["Label"];
export type CitationStatus = Schemas["CitationStatus"];
export type SavedCheck = Schemas["SavedCheck"];

// Same limits as api/schemas.py; checked here too so people get an answer
// before a round trip. The API stays the authority.
export const LIMITS = { answerChars: 5000, sources: 5, sourceChars: 50000 } as const;

/**
 * Where the API runs, or null when this deployment has none.
 *
 * Set NEXT_PUBLIC_API_URL to use an API. Left unset, `next dev` and the tests
 * use a local API, while a production build means "no live API": the public
 * site runs at $0 with only the examples and the dashboard (ADR 0035), and the
 * check page says so instead of failing to connect.
 */
export function resolveApiUrl(value: string | undefined, nodeEnv: string | undefined): string | null {
  const url = value?.trim();
  if (url) return url.replace(/\/$/, "");
  return nodeEnv === "production" ? null : "http://localhost:8000";
}

export const API_URL = resolveApiUrl(process.env.NEXT_PUBLIC_API_URL, process.env.NODE_ENV);

/** The public repository: how to run the checker yourself. */
export const REPO_URL = "https://github.com/dev-aabhinav/groundcheck";

export type ApiErrorKind =
  | "validation"
  | "rate_limit"
  | "busy"
  | "not_found"
  | "network"
  | "server"
  | "unavailable";

export class ApiError extends Error {
  constructor(
    public kind: ApiErrorKind,
    message: string,
    public retryAfterSeconds: number | null = null,
  ) {
    super(message);
  }
}

// FastAPI sends {"detail": "..."} or, for validation errors, {"detail": [{loc, msg}, ...]}.
function detailText(body: unknown): string | null {
  if (!body || typeof body !== "object" || !("detail" in body)) return null;
  const detail = (body as { detail: unknown }).detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((d: { loc?: unknown[]; msg?: string }) => {
        // loc is like ["body", "sources", 0, "text"]; show it from "sources" on.
        const where = (d.loc ?? []).slice(1).join(" → ");
        return where ? `${where}: ${d.msg}` : (d.msg ?? "");
      })
      .join("; ");
  }
  return null;
}

/** Turn a non-OK response into an ApiError with a message a person can act on. */
export async function errorFromResponse(response: Response): Promise<ApiError> {
  let body: unknown = null;
  try {
    body = await response.json();
  } catch {
    // not JSON (for example a proxy's HTML error page)
  }
  const detail = detailText(body);
  const retryHeader = response.headers.get("Retry-After");
  const retry = retryHeader !== null && /^\d+$/.test(retryHeader) ? Number(retryHeader) : null;
  switch (response.status) {
    case 404:
      return new ApiError("not_found", detail ?? "Not found.");
    case 422:
      return new ApiError("validation", detail ?? "The request was not valid.");
    case 429:
      return new ApiError("rate_limit", "Too many checks from your address.", retry);
    case 503:
      return new ApiError("busy", "The checker is busy with other requests.", retry);
    default:
      return new ApiError("server", `The API answered with status ${response.status}.`);
  }
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  if (API_URL === null) {
    throw new ApiError("unavailable", "This site has no live checking server.");
  }
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, init);
  } catch {
    throw new ApiError("network", `Could not reach the API at ${API_URL}.`);
  }
  if (!response.ok) throw await errorFromResponse(response);
  return (await response.json()) as T;
}

export function checkAnswer(body: CheckRequest, signal?: AbortSignal): Promise<CheckResponse> {
  return call<CheckResponse>("/check", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
}

export function getCheck(id: string): Promise<SavedCheck> {
  return call<SavedCheck>(`/checks/${encodeURIComponent(id)}`);
}

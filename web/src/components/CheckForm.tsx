"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import {
  API_URL,
  ApiError,
  type CheckResponse,
  checkAnswer,
  LIMITS,
  REPO_URL,
  type SourceIn,
} from "@/lib/api";
import { findExample, gallery } from "@/lib/data";
import { ReportView } from "./ReportView";

interface SourceDraft {
  mode: "text" | "url";
  text: string;
  url: string;
}

type State =
  | { status: "idle" }
  | { status: "loading"; started: number }
  | { status: "error"; error: ApiError }
  | { status: "done"; result: CheckResponse; answer: string; texts: string[] };

const EMPTY: SourceDraft = { mode: "text", text: "", url: "" };

/** Problems we can see before sending; the API checks the same rules again. */
export function validate(answer: string, sources: SourceDraft[]): string | null {
  if (!answer.trim()) return "Paste the answer you want to check.";
  if (answer.length > LIMITS.answerChars)
    return `The answer is longer than ${LIMITS.answerChars.toLocaleString()} characters.`;
  if (sources.length === 0) return "Add at least one source.";
  for (const [i, s] of sources.entries()) {
    if (s.mode === "text" && !s.text.trim()) return `Source [${i + 1}] is empty.`;
    if (s.mode === "text" && s.text.length > LIMITS.sourceChars)
      return `Source [${i + 1}] is longer than ${LIMITS.sourceChars.toLocaleString()} characters.`;
    if (s.mode === "url" && !/^https?:\/\/\S+$/i.test(s.url.trim()))
      return `Source [${i + 1}] needs a URL starting with http:// or https://.`;
  }
  return null;
}

export function toRequestSource(s: SourceDraft): SourceIn {
  return s.mode === "url" ? { url: s.url.trim() } : { text: s.text };
}

function ErrorBox({ error }: { error: ApiError }) {
  const advice: Record<ApiError["kind"], React.ReactNode> = {
    validation: "Fix the request and try again.",
    rate_limit: `Please wait${error.retryAfterSeconds ? ` ${error.retryAfterSeconds} seconds` : ""} before the next check.`,
    busy: `Try again in ${error.retryAfterSeconds ?? 10} seconds.`,
    not_found: "",
    network: (
      <>
        Is the API running? Start it with{" "}
        <code className="rounded bg-red-100 px-1 dark:bg-red-900">
          uv run uvicorn api.main:app
        </code>
        . Meanwhile, the{" "}
        <Link href="/examples" className="underline">
          examples
        </Link>{" "}
        work without it.
      </>
    ),
    server: "Something went wrong on the server. Try again later.",
    unavailable: <NoApiAdvice />,
  };
  return (
    <div
      role="alert"
      className="rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-900 dark:border-red-900 dark:bg-red-950 dark:text-red-100"
    >
      <p className="font-medium">{error.message}</p>
      <p className="mt-1">{advice[error.kind]}</p>
    </div>
  );
}

function NoApiAdvice() {
  return (
    <>
      Browse the{" "}
      <Link href="/examples" className="underline">
        examples
      </Link>{" "}
      (real checks, run in advance), or run GroundCheck on your own computer with{" "}
      <code className="rounded bg-zinc-200 px-1 dark:bg-zinc-800">docker compose up</code> (see the{" "}
      <a href={REPO_URL} className="underline">
        repository
      </a>
      ).
    </>
  );
}

/** Shown instead of a connection error when this deployment has no API at all. */
export function NoApiNotice() {
  return (
    <div
      role="note"
      className="max-w-3xl rounded-md border border-amber-300 bg-amber-50 p-3 text-sm text-amber-950 dark:border-amber-800 dark:bg-amber-950 dark:text-amber-100"
    >
      <p className="font-medium">Checking your own answers is not available on this site.</p>
      <p className="mt-1">
        The checker runs language models that need a paid server, so this public site only shows
        results computed in advance. <NoApiAdvice />
      </p>
    </div>
  );
}

export function CheckForm({ apiUrl = API_URL }: { apiUrl?: string | null } = {}) {
  const [answer, setAnswer] = useState("");
  const [sources, setSources] = useState<SourceDraft[]>([{ ...EMPTY }]);
  const [state, setState] = useState<State>({ status: "idle" });
  const [problem, setProblem] = useState<string | null>(null);
  const [elapsed, setElapsed] = useState(0);
  const abort = useRef<AbortController | null>(null);

  const loadExample = (id: string) => {
    const example = findExample(id);
    if (!example) return;
    setAnswer(example.answer);
    setSources(example.sources.map((s) => ({ mode: "text", text: s.text, url: s.url ?? "" })));
    setState({ status: "idle" });
    setProblem(null);
  };

  // "/?example=<id>" pre-fills the form (used by "Run in the checker" links).
  // Read once on mount from window.location, so the page needs no Suspense boundary.
  useEffect(() => {
    const id = new URLSearchParams(window.location.search).get("example");
    if (id) loadExample(id);
  }, []);

  // A ticking clock while waiting: a check takes about a second, a cold start longer.
  useEffect(() => {
    if (state.status !== "loading") return;
    const timer = setInterval(() => setElapsed((Date.now() - state.started) / 1000), 200);
    return () => clearInterval(timer);
  }, [state]);

  const update = (i: number, patch: Partial<SourceDraft>) =>
    setSources((all) => all.map((s, j) => (j === i ? { ...s, ...patch } : s)));

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    const issue = validate(answer, sources);
    setProblem(issue);
    if (issue) return;
    abort.current = new AbortController();
    setElapsed(0);
    setState({ status: "loading", started: Date.now() });
    try {
      const result = await checkAnswer(
        { answer, sources: sources.map(toRequestSource) },
        abort.current.signal,
      );
      setState({ status: "done", result, answer, texts: sources.map((s) => s.text) });
    } catch (error) {
      if (abort.current.signal.aborted) {
        setState({ status: "idle" });
        return;
      }
      setState({
        status: "error",
        error: error instanceof ApiError ? error : new ApiError("server", String(error)),
      });
    }
  }

  const loading = state.status === "loading";
  const field =
    "w-full rounded-md border border-zinc-300 bg-white p-2 text-sm text-zinc-900 focus:outline-2 focus:outline-blue-600 dark:border-zinc-600 dark:bg-zinc-900 dark:text-zinc-100";

  return (
    <div className="space-y-8">
      {apiUrl === null && <NoApiNotice />}
      <form onSubmit={submit} className="space-y-5" aria-busy={loading}>
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <label htmlFor="example" className="text-zinc-700 dark:text-zinc-300">
            Try an example:
          </label>
          <select
            id="example"
            className="rounded-md border border-zinc-300 bg-white p-1.5 dark:border-zinc-600 dark:bg-zinc-900"
            value=""
            onChange={(e) =>
              // Without an API the form cannot run: open the example's saved report instead.
              apiUrl === null ? window.location.assign(`/examples/${e.target.value}`) : loadExample(e.target.value)
            }
          >
            <option value="" disabled>
              choose…
            </option>
            {gallery.examples.map((e) => (
              <option key={e.id} value={e.id}>
                {e.title}
              </option>
            ))}
          </select>
        </div>

        <div className="space-y-1">
          <label htmlFor="answer" className="font-medium text-zinc-900 dark:text-zinc-100">
            AI answer
          </label>
          <p className="text-xs text-zinc-600 dark:text-zinc-400">
            Citation markers like [1] refer to the sources below, in order.
          </p>
          <textarea
            id="answer"
            rows={6}
            className={field}
            value={answer}
            maxLength={LIMITS.answerChars}
            onChange={(e) => setAnswer(e.target.value)}
            placeholder="The Eiffel Tower is in Paris. [1] It was completed in 1889. [1]"
          />
          <p className="text-right text-xs text-zinc-500 tabular-nums">
            {answer.length.toLocaleString()} / {LIMITS.answerChars.toLocaleString()}
          </p>
        </div>

        <fieldset className="space-y-3">
          <legend className="font-medium text-zinc-900 dark:text-zinc-100">Sources</legend>
          {sources.map((s, i) => (
            <div
              key={i}
              className="space-y-2 rounded-lg border border-zinc-200 p-3 dark:border-zinc-700"
            >
              <div className="flex flex-wrap items-center gap-3 text-sm">
                <span className="font-semibold">[{i + 1}]</span>
                <div role="radiogroup" aria-label={`Source ${i + 1} type`} className="flex gap-3">
                  {(["text", "url"] as const).map((mode) => (
                    <label key={mode} className="flex items-center gap-1">
                      <input
                        type="radio"
                        name={`mode-${i}`}
                        checked={s.mode === mode}
                        onChange={() => update(i, { mode })}
                      />
                      {mode === "text" ? "Paste text" : "Fetch URL"}
                    </label>
                  ))}
                </div>
                {sources.length > 1 && (
                  <button
                    type="button"
                    className="ml-auto text-zinc-600 underline dark:text-zinc-400"
                    onClick={() => setSources((all) => all.filter((_, j) => j !== i))}
                  >
                    Remove
                  </button>
                )}
              </div>
              {s.mode === "text" ? (
                <textarea
                  aria-label={`Source ${i + 1} text`}
                  rows={4}
                  className={field}
                  value={s.text}
                  maxLength={LIMITS.sourceChars}
                  onChange={(e) => update(i, { text: e.target.value })}
                />
              ) : (
                <>
                  <input
                    aria-label={`Source ${i + 1} URL`}
                    type="url"
                    className={field}
                    value={s.url}
                    placeholder="https://…"
                    onChange={(e) => update(i, { url: e.target.value })}
                  />
                  <p className="text-xs text-zinc-500 dark:text-zinc-400">
                    The API fetches this one page, only if the site’s robots.txt allows it.
                  </p>
                </>
              )}
            </div>
          ))}
          {sources.length < LIMITS.sources && (
            <button
              type="button"
              className="text-sm text-blue-700 underline dark:text-blue-400"
              onClick={() => setSources((all) => [...all, { ...EMPTY }])}
            >
              + Add source
            </button>
          )}
        </fieldset>

        {problem && (
          <p role="alert" className="text-sm text-red-800 dark:text-red-300">
            {problem}
          </p>
        )}

        <div className="flex items-center gap-3">
          <button
            type="submit"
            disabled={loading || apiUrl === null}
            className="rounded-md bg-blue-700 px-4 py-2 text-sm font-medium text-white hover:bg-blue-800 disabled:opacity-60"
          >
            {loading ? "Checking…" : "Check answer"}
          </button>
          {loading && (
            <>
              <span className="text-sm text-zinc-600 tabular-nums dark:text-zinc-400" aria-live="polite">
                {elapsed.toFixed(1)} s
              </span>
              <button
                type="button"
                className="text-sm text-zinc-600 underline dark:text-zinc-400"
                onClick={() => abort.current?.abort()}
              >
                Cancel
              </button>
            </>
          )}
        </div>
        {apiUrl !== null && (
          <p className="text-xs text-zinc-500 dark:text-zinc-400">API: {apiUrl}</p>
        )}
      </form>

      {state.status === "error" && <ErrorBox error={state.error} />}
      {state.status === "done" && (
        <div className="space-y-4">
          {state.result.id && (
            <p className="text-sm text-zinc-700 dark:text-zinc-300">
              Share this report:{" "}
              <Link href={`/checks/${state.result.id}`} className="text-blue-700 underline dark:text-blue-400">
                /checks/{state.result.id.slice(0, 8)}…
              </Link>{" "}
              (kept for 30 days)
            </p>
          )}
          <ReportView answer={state.answer} report={state.result.report} sourceTexts={state.texts} />
        </div>
      )}
    </div>
  );
}

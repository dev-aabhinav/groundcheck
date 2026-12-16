import type { SourceReport } from "@/lib/api";

const LEVEL_STYLE: Record<string, string> = {
  high: "bg-green-50 text-green-800 ring-green-600/30 dark:bg-green-950 dark:text-green-300",
  medium: "bg-zinc-100 text-zinc-800 ring-zinc-500/30 dark:bg-zinc-800 dark:text-zinc-200",
  low: "bg-red-50 text-red-800 ring-red-600/30 dark:bg-red-950 dark:text-red-300",
};

/**
 * One source: its credibility card with every scoring line, and which claims
 * cite it or are supported by it. `text` is shown (collapsed) when known,
 * as in the gallery.
 */
export function SourceCard({
  source,
  weakReasons,
  text,
  claimNumber,
}: {
  source: SourceReport;
  weakReasons?: string[];
  text?: string;
  /** Claim id ("c0") → the number shown on the page ("1"). */
  claimNumber?: (id: string) => string;
}) {
  const name = claimNumber ?? ((id: string) => id);
  const list = (ids: readonly string[]) => ids.map(name).join(", ");
  const c = source.credibility;
  return (
    <article
      id={`source-${source.id}`}
      className="rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-700 dark:bg-zinc-900"
    >
      <header className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <h3 className="font-semibold text-zinc-900 dark:text-zinc-100">
            [{source.id}] {source.title ?? source.url ?? "Pasted text"}
          </h3>
          {source.url && (
            <a
              href={source.url}
              className="block truncate text-sm text-blue-700 underline dark:text-blue-400"
              rel="noopener noreferrer nofollow"
              target="_blank"
            >
              {source.url}
            </a>
          )}
        </div>
        <span
          className={`rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${LEVEL_STYLE[c.level] ?? LEVEL_STYLE.medium}`}
          title="Credibility score: describes the kind of source, not whether it is right"
        >
          {c.level} · {c.score}/100 · {c.site_type.replace("_", " ")}
        </span>
      </header>

      {source.fetch_error && (
        <p className="mt-2 rounded-md bg-amber-50 p-2 text-sm text-amber-900 dark:bg-amber-950 dark:text-amber-200">
          ⚠ Could not read this page: {source.fetch_error}
        </p>
      )}
      {weakReasons && weakReasons.length > 0 && (
        <p className="mt-2 text-sm text-red-800 dark:text-red-300">
          <span aria-hidden="true">▲ </span>Weak source: {weakReasons.join("; ")}
        </p>
      )}

      <p className="mt-2 text-sm text-zinc-700 dark:text-zinc-300">
        Cited by {source.cited_by.length ? `claim${source.cited_by.length > 1 ? "s" : ""} ${list(source.cited_by)}` : "no claim"}
        {" · "}
        supports {source.supports.length ? `claim${source.supports.length > 1 ? "s" : ""} ${list(source.supports)}` : "no claim"}
      </p>

      <details className="mt-2 text-sm">
        <summary className="cursor-pointer text-zinc-700 dark:text-zinc-300">
          How the score {c.score} was reached
        </summary>
        <table className="mt-2 w-full text-left">
          <tbody>
            {c.reasons.map((r, i) => (
              <tr key={i} className="border-t border-zinc-100 dark:border-zinc-800">
                <td className="py-1 pr-3 text-zinc-500 dark:text-zinc-400">{r.signal}</td>
                <td className="py-1 pr-3 text-right tabular-nums">
                  {r.points > 0 ? `+${r.points}` : r.points}
                </td>
                <td className="py-1 text-zinc-700 dark:text-zinc-300">{r.detail}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>

      {text && (
        <details className="mt-2 text-sm">
          <summary className="cursor-pointer text-zinc-700 dark:text-zinc-300">Source text</summary>
          <p className="mt-2 max-h-64 overflow-y-auto whitespace-pre-wrap rounded-md bg-zinc-50 p-3 text-zinc-800 dark:bg-zinc-800 dark:text-zinc-200">
            {text}
          </p>
        </details>
      )}
    </article>
  );
}

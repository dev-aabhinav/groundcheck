import type { Fix } from "@/lib/api";

const KIND_WORD: Record<Fix["kind"], string> = {
  contradicted: "Contradicted",
  sources_disagree: "Sources disagree",
  wrong_source: "Wrong source",
  missing_source: "Missing source",
  unsupported_citation: "Unsupported citation",
  no_support: "No support",
  add_citation: "Add citation",
  weak_support: "Weak support",
  unreadable_source: "Unreadable source",
};

/** The to-do list, already ordered by the API from most to least serious. */
export function FixList({ fixes, onSelectClaim }: { fixes: Fix[]; onSelectClaim: (id: string) => void }) {
  if (fixes.length === 0) {
    return <p className="text-sm text-zinc-600 dark:text-zinc-400">No changes suggested.</p>;
  }
  return (
    <ol className="space-y-2">
      {fixes.map((fix, i) => (
        <li key={i} className="flex gap-3 text-sm">
          <span className="w-36 shrink-0 font-medium text-zinc-900 dark:text-zinc-100">
            {KIND_WORD[fix.kind]}
          </span>
          <span className="text-zinc-700 dark:text-zinc-300">
            {fix.message}
            {fix.claim_id && (
              <>
                {" "}
                <button
                  type="button"
                  onClick={() => onSelectClaim(fix.claim_id as string)}
                  className="text-blue-700 underline dark:text-blue-400"
                >
                  show claim
                </button>
              </>
            )}
          </span>
        </li>
      ))}
    </ol>
  );
}

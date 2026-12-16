import type { ClaimReport, SourceReport } from "@/lib/api";
import { CITATION_STATUS, percent, refs } from "@/lib/format";
import { LabelChip } from "./LabelChip";

/** Everything the report says about one claim: verdict, quote, citations. */
export function EvidencePanel({
  claim,
  index,
  sources,
}: {
  claim: ClaimReport | undefined;
  index: number | null;
  sources: SourceReport[];
}) {
  if (!claim || index === null) {
    return (
      <p className="text-sm text-zinc-600 dark:text-zinc-400">
        No claims were found in this answer, so there is nothing to check.
      </p>
    );
  }
  const evidence = sources.find((s) => s.id === claim.evidence_source_id);
  return (
    <div className="space-y-4 text-sm">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-semibold text-zinc-900 dark:text-zinc-100">Claim {index + 1}</span>
        <LabelChip label={claim.label} />
        <span className="text-zinc-600 dark:text-zinc-400">
          model score {percent(claim.confidence)}
        </span>
      </div>
      {claim.label === "supported" && claim.confidence < 0.5 && (
        <p className="rounded-md bg-amber-50 p-2 text-amber-950 dark:bg-amber-950 dark:text-amber-100">
          Uncertain: the model gave only a {percent(claim.confidence)} probability that a source
          backs this claim. The default verifier counts support from 5%, a threshold chosen on
          development data, so read this verdict with care.
        </p>
      )}
      <blockquote className="border-l-2 border-zinc-300 pl-3 text-zinc-800 dark:border-zinc-600 dark:text-zinc-200">
        {claim.text}
      </blockquote>

      <dl className="space-y-3">
        <div>
          <dt className="font-medium text-zinc-900 dark:text-zinc-100">Citation</dt>
          <dd className="text-zinc-700 dark:text-zinc-300">
            {CITATION_STATUS[claim.citation_status]}
            {claim.cited_source_ids.length > 0 && <> (cites {refs(claim.cited_source_ids)})</>}
          </dd>
        </div>
        {claim.supporting_source_ids.length > 0 && (
          <div>
            <dt className="font-medium text-zinc-900 dark:text-zinc-100">Supported by</dt>
            <dd className="text-zinc-700 dark:text-zinc-300">
              {refs(claim.supporting_source_ids)}
            </dd>
          </div>
        )}
        {claim.contradicting_source_ids.length > 0 && (
          <div>
            <dt className="font-medium text-zinc-900 dark:text-zinc-100">Contradicted by</dt>
            <dd className="text-zinc-700 dark:text-zinc-300">
              {refs(claim.contradicting_source_ids)}
            </dd>
          </div>
        )}
        {claim.quote && (
          <div>
            <dt className="font-medium text-zinc-900 dark:text-zinc-100">
              Evidence{evidence ? ` from [${evidence.id}]` : ""}
              {evidence?.title ? `: ${evidence.title}` : ""}
            </dt>
            <dd className="mt-1 rounded-md bg-zinc-100 p-3 text-zinc-800 dark:bg-zinc-800 dark:text-zinc-200">
              “{claim.quote}”
            </dd>
          </div>
        )}
        {claim.rationale && (
          <div>
            <dt className="font-medium text-zinc-900 dark:text-zinc-100">Reviewer’s reason</dt>
            <dd className="text-zinc-700 dark:text-zinc-300">{claim.rationale}</dd>
          </div>
        )}
        {claim.label === "not_enough_info" && (
          <p className="text-zinc-600 dark:text-zinc-400">
            The verifier did not find a source that backs this claim or says the opposite. That is
            not the same as false, and the verifier can miss support that is there.
          </p>
        )}
      </dl>
    </div>
  );
}

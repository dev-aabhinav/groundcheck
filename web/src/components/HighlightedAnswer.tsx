"use client";

import type { ClaimReport } from "@/lib/api";
import { LABELS } from "@/lib/format";
import { segment, type Span } from "@/lib/segments";

interface Props {
  answer: string;
  claims: ClaimReport[];
  selected: number | null;
  onSelect: (index: number) => void;
  humanLabels?: Span[];
}

/**
 * The answer with each claim highlighted by its verdict. A claim is a
 * keyboard-focusable control (Enter or Space selects it) so the evidence
 * panel works without a mouse. It is a span, not a <button>, because buttons
 * are inline-block and would stop a long sentence from wrapping.
 */
export function HighlightedAnswer({ answer, claims, selected, onSelect, humanLabels = [] }: Props) {
  const parts = segment(
    answer,
    claims.map((c) => c.span),
    humanLabels,
  );
  return (
    <p className="text-base leading-8 whitespace-pre-wrap text-zinc-900 dark:text-zinc-100">
      {parts.map((part) => {
        const human = part.human
          ? " border-b-2 border-dashed border-violet-600 dark:border-violet-400"
          : "";
        if (part.claim === null) {
          return (
            <span key={part.start} className={human}>
              {part.text}
            </span>
          );
        }
        const index = part.claim;
        const claim = claims[index];
        if (!claim) return null;
        const isSelected = selected === index;
        return (
          <span
            key={part.start}
            role="button"
            tabIndex={0}
            aria-pressed={isSelected}
            aria-label={`Claim ${index + 1}: ${LABELS[claim.label].word}`}
            title={`${LABELS[claim.label].word}: click to see the evidence`}
            onClick={() => onSelect(index)}
            onKeyDown={(e) => {
              if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                onSelect(index);
              }
            }}
            className={`box-decoration-clone cursor-pointer rounded-sm px-0.5 underline decoration-2 underline-offset-4 focus:outline-2 focus:outline-offset-2 focus:outline-blue-600 ${LABELS[claim.label].mark}${human}${isSelected ? " outline-2 outline-zinc-900 dark:outline-zinc-100" : ""}`}
          >
            {part.text}
          </span>
        );
      })}
    </p>
  );
}

export function HighlightLegend({ showHuman = false }: { showHuman?: boolean }) {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-zinc-600 dark:text-zinc-400">
      {(Object.keys(LABELS) as (keyof typeof LABELS)[]).map((key) => (
        <li key={key} className="flex items-center gap-1.5">
          <span
            className={`rounded-sm px-1 underline decoration-2 underline-offset-2 ${LABELS[key].mark}`}
          >
            {LABELS[key].icon} text
          </span>
          {LABELS[key].word}
        </li>
      ))}
      {showHuman && (
        <li className="flex items-center gap-1.5">
          <span className="border-b-2 border-dashed border-violet-600 px-1 dark:border-violet-400">
            text
          </span>
          Marked unsupported by human annotators
        </li>
      )}
    </ul>
  );
}

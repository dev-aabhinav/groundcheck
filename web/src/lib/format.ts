// Display helpers: words, icons and colours for labels and statuses.
//
// Colour never carries meaning alone: every verdict is shown with an icon
// and a word as well (people with colour-vision deficiency, or printing in
// black and white, still get the meaning).
import type { CitationStatus, Label } from "./api";

export const LABELS: Record<Label, { word: string; icon: string; chip: string; mark: string }> = {
  supported: {
    word: "Supported",
    icon: "✓",
    chip: "bg-green-50 text-green-800 ring-green-600/30 dark:bg-green-950 dark:text-green-300",
    mark: "bg-green-100 decoration-green-600 dark:bg-green-900/60",
  },
  contradicted: {
    word: "Contradicted",
    icon: "✗",
    chip: "bg-red-50 text-red-800 ring-red-600/30 dark:bg-red-950 dark:text-red-300",
    mark: "bg-red-100 decoration-red-600 decoration-wavy dark:bg-red-900/60",
  },
  not_enough_info: {
    word: "Not enough info",
    icon: "?",
    chip: "bg-amber-50 text-amber-900 ring-amber-600/30 dark:bg-amber-950 dark:text-amber-300",
    mark: "bg-amber-100 decoration-amber-600 decoration-dotted dark:bg-amber-900/50",
  },
};

export const CITATION_STATUS: Record<CitationStatus, string> = {
  correct: "Citation correct: the cited source supports it",
  wrong_source: "Wrong source: another source supports it, the cited one does not",
  unsupported: "Cited source does not support it, and no other source does",
  uncited_supported: "No citation, but a source supports it",
  uncited_unsupported: "No citation, and no source supports it",
};

/** 0.6683 → "0.668"; null → "n/a" (undefined, not zero). */
export function score(value: number | null | undefined, digits = 3): string {
  return value === null || value === undefined ? "n/a" : value.toFixed(digits);
}

/** 0.6683 → "67%"; null → "n/a". */
export function percent(value: number | null | undefined): string {
  return value === null || value === undefined ? "n/a" : `${Math.round(value * 100)}%`;
}

export function refs(ids: readonly string[]): string {
  return ids.map((id) => `[${id}]`).join(", ");
}

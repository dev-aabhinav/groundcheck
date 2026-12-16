import type { Label } from "@/lib/api";
import { LABELS } from "@/lib/format";

/** A verdict as icon + word + colour, never colour alone. */
export function LabelChip({ label }: { label: Label }) {
  const l = LABELS[label];
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${l.chip}`}
    >
      <span aria-hidden="true">{l.icon}</span>
      {l.word}
    </span>
  );
}

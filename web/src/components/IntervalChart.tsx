import type { Interval } from "@/lib/data";

interface Row {
  label: string;
  isDefault: boolean;
  interval: Interval;
}

const TICKS = [0, 0.25, 0.5, 0.75, 1];

/**
 * Dot-and-whisker chart: each method's score (dot) and its 95% confidence
 * interval (line). Built from plain positioned elements so it reflows on a
 * phone; one series, so one colour and no legend. Overlapping whiskers mean
 * the data cannot tell the methods apart.
 *
 * Hovering a row (a target much bigger than the dot) shows the exact numbers;
 * the table above the chart holds the same values for screen readers.
 */
export function IntervalChart({ rows, metric }: { rows: Row[]; metric: string }) {
  const pct = (v: number) => `${Math.max(0, Math.min(1, v)) * 100}%`;
  return (
    <figure className="space-y-1" aria-label={`${metric} with 95% confidence intervals`}>
      {rows.map((row) => (
        <div
          key={row.label}
          className="grid grid-cols-[minmax(7rem,12rem)_1fr_3rem] items-center gap-3 rounded px-1 hover:bg-zinc-100 dark:hover:bg-zinc-800"
          title={`${row.label}: ${metric} ${row.interval.value.toFixed(3)} (95% CI ${row.interval.ci_low.toFixed(3)} to ${row.interval.ci_high.toFixed(3)})`}
        >
          <span
            className={`text-xs text-zinc-700 dark:text-zinc-300 ${row.isDefault ? "font-semibold" : ""}`}
          >
            {row.label}
          </span>
          <div className="relative h-6">
            {TICKS.map((t) => (
              <span
                key={t}
                className="absolute top-0 h-full w-px bg-zinc-200 dark:bg-zinc-700"
                style={{ left: pct(t) }}
              />
            ))}
            <span
              className="absolute top-1/2 h-0.5 -translate-y-1/2 rounded bg-[#257de0] dark:bg-[#338ced]"
              style={{ left: pct(row.interval.ci_low), width: `calc(${pct(row.interval.ci_high)} - ${pct(row.interval.ci_low)})` }}
            />
            <span
              className="absolute top-1/2 h-3 w-3 -translate-x-1/2 -translate-y-1/2 rounded-full bg-[#257de0] ring-2 ring-white dark:bg-[#338ced] dark:ring-zinc-900"
              style={{ left: pct(row.interval.value) }}
            />
          </div>
          <span className="text-right text-xs text-zinc-700 tabular-nums dark:text-zinc-300">
            {row.interval.value.toFixed(3)}
          </span>
        </div>
      ))}
      <div className="grid grid-cols-[minmax(7rem,12rem)_1fr_3rem] gap-3 px-1">
        <span />
        <div className="relative h-4 text-[10px] text-zinc-500 tabular-nums dark:text-zinc-400">
          {TICKS.map((t) => (
            <span key={t} className="absolute -translate-x-1/2" style={{ left: pct(t) }}>
              {t}
            </span>
          ))}
        </div>
        <span />
      </div>
      <figcaption className="text-xs text-zinc-500 dark:text-zinc-400">
        {metric}: dot = score, line = 95% confidence interval.
      </figcaption>
    </figure>
  );
}

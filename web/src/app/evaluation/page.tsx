import type { Metadata } from "next";
import { CalibrationChart } from "@/components/CalibrationChart";
import { IntervalChart } from "@/components/IntervalChart";
import { evaluation, type Interval, repoLink, type Table } from "@/lib/data";

export const metadata: Metadata = { title: "Evaluation" };

function Cell({ value, format }: { value: Interval | number | undefined; format: "score" | "ms" }) {
  if (value === undefined) return <td className="px-2 py-1.5">n/a</td>;
  if (typeof value === "number") {
    return (
      <td className="px-2 py-1.5 text-right tabular-nums">
        {format === "ms" ? value.toFixed(value < 10 ? 2 : 0) : value.toFixed(3)}
      </td>
    );
  }
  return (
    <td className="px-2 py-1.5 text-right tabular-nums whitespace-nowrap">
      {value.value.toFixed(3)}{" "}
      <span className="text-xs text-zinc-500 dark:text-zinc-400">
        [{value.ci_low.toFixed(3)}, {value.ci_high.toFixed(3)}]
      </span>
    </td>
  );
}

function MetricTable({ table }: { table: Table }) {
  const chart = table.columns.find((c) => c.chart);
  return (
    <section id={table.id} className="space-y-3 rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-700 dark:bg-zinc-900">
      <header className="space-y-1">
        <h2 className="text-lg font-semibold">{table.title}</h2>
        <p className="text-sm text-zinc-700 dark:text-zinc-300">{table.description}</p>
        <p className="text-xs text-zinc-500 dark:text-zinc-400">Split: {table.split}</p>
      </header>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-zinc-200 text-left text-xs text-zinc-600 dark:border-zinc-700 dark:text-zinc-400">
              <th className="px-2 py-1.5 font-medium">Method</th>
              {table.columns.map((c) => (
                <th key={c.key} className="px-2 py-1.5 text-right font-medium">
                  {c.label}
                </th>
              ))}
              <th className="px-2 py-1.5 font-medium">Run</th>
            </tr>
          </thead>
          <tbody>
            {table.rows.map((row) => (
              <tr
                key={row.label}
                className={`border-b border-zinc-100 dark:border-zinc-800 ${row.default ? "font-semibold" : ""}`}
              >
                <th
                  scope="row"
                  className={`px-2 py-1.5 text-left ${row.default ? "font-semibold" : "font-normal"}`}
                >
                  {row.label}
                </th>
                {table.columns.map((c) => (
                  <Cell key={c.key} value={row.cells[c.key]} format={c.format} />
                ))}
                <td className="px-2 py-1.5 text-xs font-normal">
                  <a
                    href={repoLink(row.run, row.commit)}
                    className="text-blue-700 underline dark:text-blue-400"
                    title={row.command}
                  >
                    {row.date} · {row.commit}
                  </a>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {chart && table.rows.length > 1 && (
        <IntervalChart
          metric={chart.label}
          rows={table.rows.map((r) => ({
            label: r.label,
            isDefault: r.default,
            interval: r.cells[chart.key] as Interval,
          }))}
        />
      )}
    </section>
  );
}

export default function EvaluationPage() {
  const { calibration: cal, latency: lat } = evaluation;
  const labels = cal.confusion.labels.map((l) => l.replaceAll("_", " "));
  return (
    <div className="space-y-8">
      <div className="max-w-3xl space-y-2">
        <h1 className="text-2xl font-semibold">How well does it work?</h1>
        <p className="text-zinc-700 dark:text-zinc-300">
          Every number on this page is copied by a script from a saved evaluation run; each row
          links to the run, its commit and the exact command. Scores measure whether claims are{" "}
          <em>supported by the given sources</em>, never whether they are true.
        </p>
        <p className="text-xs text-zinc-500 dark:text-zinc-400">{evaluation.note}</p>
      </div>

      <nav aria-label="Sections" className="flex flex-wrap gap-x-4 gap-y-1 text-sm">
        {evaluation.tables.map((t) => (
          <a key={t.id} href={`#${t.id}`} className="text-blue-700 underline dark:text-blue-400">
            {t.title}
          </a>
        ))}
        <a href="#calibration" className="text-blue-700 underline dark:text-blue-400">
          Calibration
        </a>
        <a href="#latency" className="text-blue-700 underline dark:text-blue-400">
          Latency
        </a>
        <a href="#not-measured" className="text-blue-700 underline dark:text-blue-400">
          Not measured yet
        </a>
      </nav>

      {evaluation.tables.map((table) => (
        <MetricTable key={table.id} table={table} />
      ))}

      <section id="calibration" className="space-y-3 rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-700 dark:bg-zinc-900">
        <h2 className="text-lg font-semibold">{cal.title}</h2>
        <p className="text-sm text-zinc-700 dark:text-zinc-300">
          Expected calibration error {cal.ece.value.toFixed(3)} [{cal.ece.ci_low.toFixed(3)},{" "}
          {cal.ece.ci_high.toFixed(3)}]. Hover a dot for its numbers.
        </p>
        <div className="grid gap-6 md:grid-cols-2">
          <figure className="space-y-1">
            <CalibrationChart bins={cal.bins} />
            <figcaption className="text-xs text-zinc-500 dark:text-zinc-400">
              Each dot is a band of claims grouped by the verifier’s stated confidence. Dashed
              line: perfect calibration. Above it the model is under-confident, below it
              over-confident.
            </figcaption>
          </figure>
          <div className="overflow-x-auto">
            <table className="text-sm">
              <caption className="mb-2 text-left text-xs text-zinc-600 dark:text-zinc-400">
                Confusion matrix: rows are the correct label, columns the verifier’s
              </caption>
              <thead>
                <tr>
                  <th />
                  {labels.map((l) => (
                    <th key={l} className="px-2 py-1 text-right text-xs font-medium text-zinc-600 dark:text-zinc-400">
                      {l}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {cal.confusion.rows_gold_columns_pred.map((row, i) => (
                  <tr key={labels[i]}>
                    <th scope="row" className="px-2 py-1 text-left text-xs font-medium text-zinc-600 dark:text-zinc-400">
                      {labels[i]}
                    </th>
                    {row.map((n, j) => (
                      <td
                        key={j}
                        className={`px-2 py-1 text-right tabular-nums ${i === j ? "font-semibold" : ""}`}
                      >
                        {n}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="mt-2 text-xs">
              <a href={repoLink(cal.run, cal.commit)} className="text-blue-700 underline dark:text-blue-400">
                {cal.date} · {cal.commit}
              </a>
            </p>
          </div>
        </div>
      </section>

      <section id="latency" className="space-y-3 rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-700 dark:bg-zinc-900">
        <h2 className="text-lg font-semibold">{lat.title}</h2>
        <p className="text-sm text-zinc-700 dark:text-zinc-300">
          {lat.n_requests} real AI answers, {lat.claims_per_request} claims and{" "}
          {lat.verifications_per_request} claim–source checks each on average, about{" "}
          {lat.ms_per_verification} ms per check. {lat.hardware}. Model load {lat.model_load_s} s.
        </p>
        <div className="overflow-x-auto">
          <table className="text-sm">
            <thead>
              <tr className="text-left text-xs text-zinc-600 dark:text-zinc-400">
                <th className="px-2 py-1 font-medium">Cache</th>
                <th className="px-2 py-1 text-right font-medium">Mean</th>
                <th className="px-2 py-1 text-right font-medium">p50</th>
                <th className="px-2 py-1 text-right font-medium">p95</th>
                <th className="px-2 py-1 text-right font-medium">Max</th>
              </tr>
            </thead>
            <tbody>
              {(["cold", "warm"] as const).map((pass) => (
                <tr key={pass} className="border-t border-zinc-100 dark:border-zinc-800">
                  <th scope="row" className="px-2 py-1 text-left font-medium">
                    {pass === "cold" ? "Cold (first time)" : "Warm (repeat)"}
                  </th>
                  {(["mean_s", "p50_s", "p95_s", "max_s"] as const).map((k) => (
                    <td key={k} className="px-2 py-1 text-right tabular-nums">
                      {lat[pass][k].toFixed(2)} s
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="text-xs">
          <a href={repoLink(lat.run, lat.commit)} className="text-blue-700 underline dark:text-blue-400" title={lat.command}>
            {lat.date} · {lat.commit}
          </a>
        </p>
      </section>

      <section id="not-measured" className="space-y-2">
        <h2 className="text-lg font-semibold">Not measured yet</h2>
        <ul className="list-disc space-y-1 pl-5 text-sm text-zinc-700 dark:text-zinc-300">
          {evaluation.not_measured.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      </section>
    </div>
  );
}

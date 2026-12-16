"use client";

import { useState } from "react";
import type { CheckReport } from "@/lib/api";
import { percent, score } from "@/lib/format";
import type { Span } from "@/lib/segments";
import { EvidencePanel } from "./EvidencePanel";
import { FixList } from "./FixList";
import { HighlightLegend, HighlightedAnswer } from "./HighlightedAnswer";
import { SourceCard } from "./SourceCard";

function Stat({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="rounded-lg border border-zinc-200 bg-white p-3 dark:border-zinc-700 dark:bg-zinc-900">
      <div className="text-xs text-zinc-600 dark:text-zinc-400">{label}</div>
      <div className="text-2xl font-semibold text-zinc-900 dark:text-zinc-100">{value}</div>
      {hint && <div className="text-xs text-zinc-500 dark:text-zinc-400">{hint}</div>}
    </div>
  );
}

export function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="space-y-3">
      <h2 className="text-lg font-semibold text-zinc-900 dark:text-zinc-100">{title}</h2>
      {children}
    </section>
  );
}

/** A full check report: summary, highlighted answer, evidence, fixes, sources. */
export function ReportView({
  answer,
  report,
  humanLabels,
  sourceTexts,
}: {
  answer: string;
  report: CheckReport;
  humanLabels?: Span[];
  sourceTexts?: string[];
}) {
  const [selected, setSelected] = useState<number | null>(report.claims.length ? 0 : null);
  const s = report.summary;
  const numbers = new Map(report.claims.map((c, i) => [c.id, String(i + 1)]));
  const claimNumber = (id: string) => numbers.get(id) ?? id;
  const weak = new Map(report.weakest_sources.map((w) => [w.source_id, w.reasons]));
  const selectById = (id: string) => {
    const index = report.claims.findIndex((c) => c.id === id);
    if (index >= 0) {
      setSelected(index);
      document.getElementById("evidence")?.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  };

  return (
    <div className="space-y-8">
      <p className="rounded-md border border-blue-200 bg-blue-50 p-3 text-sm text-blue-950 dark:border-blue-900 dark:bg-blue-950 dark:text-blue-100">
        {report.disclaimers[0]}
      </p>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Stat
          label="Grounded"
          value={percent(s.groundedness)}
          hint={`${s.n_supported} of ${s.n_claims} claims supported by a source`}
        />
        <Stat label="Contradicted" value={String(s.n_contradicted)} hint="claims a source contradicts" />
        <Stat
          label="Citation precision"
          value={score(s.citation_precision, 2)}
          hint={`${s.n_citations} citation${s.n_citations === 1 ? "" : "s"} · estimate`}
        />
        <Stat
          label="Citation recall"
          value={score(s.citation_recall, 2)}
          hint="supported claims cited correctly · estimate"
        />
      </div>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <Section title="Answer">
          <HighlightLegend showHuman={Boolean(humanLabels?.length)} />
          <div className="rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-700 dark:bg-zinc-900">
            <HighlightedAnswer
              answer={answer}
              claims={report.claims}
              selected={selected}
              onSelect={setSelected}
              humanLabels={humanLabels}
            />
          </div>
          <p className="text-xs text-zinc-500 dark:text-zinc-400">
            Click or tab to a highlighted claim to see its evidence.
          </p>
        </Section>
        <div id="evidence" className="lg:sticky lg:top-4 lg:self-start">
          <Section title="Evidence">
            <div className="rounded-lg border border-zinc-200 bg-white p-4 dark:border-zinc-700 dark:bg-zinc-900">
              <EvidencePanel
                claim={selected === null ? undefined : report.claims[selected]}
                index={selected}
                sources={report.sources}
              />
            </div>
          </Section>
        </div>
      </div>

      <Section title="Suggested fixes">
        <FixList fixes={report.fixes} onSelectClaim={selectById} />
      </Section>

      <Section title="Sources">
        <div className="grid gap-3 md:grid-cols-2">
          {report.sources.map((source, i) => (
            <SourceCard
              key={source.id}
              source={source}
              weakReasons={weak.get(source.id)}
              text={sourceTexts?.[i]}
              claimNumber={claimNumber}
            />
          ))}
        </div>
      </Section>

      <footer className="space-y-2 border-t border-zinc-200 pt-4 text-xs text-zinc-600 dark:border-zinc-700 dark:text-zinc-400">
        {report.disclaimers.map((d) => (
          <p key={d}>{d}</p>
        ))}
        <p>
          {report.meta.extractor} claims · {report.meta.verifier} v{report.meta.verifier_version}
          {report.meta.seconds > 0 && <> · {report.meta.seconds.toFixed(2)} s</>}
          {report.meta.cache_hits + report.meta.cache_misses > 0 && (
            <>
              {" · "}
              {report.meta.cache_hits} of {report.meta.cache_hits + report.meta.cache_misses}{" "}
              verdicts from cache
            </>
          )}
          {" · "}GroundCheck {report.meta.groundcheck_version}
        </p>
        {report.meta.notes.map((n) => (
          <p key={n}>Note: {n}</p>
        ))}
      </footer>
    </div>
  );
}

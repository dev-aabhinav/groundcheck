import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { ReportView } from "@/components/ReportView";
import { API_URL } from "@/lib/api";
import { findExample, gallery } from "@/lib/data";

// Every example page is rendered at build time: the gallery needs no API.
export function generateStaticParams() {
  return gallery.examples.map((e) => ({ id: e.id }));
}

export const dynamicParams = false;

type Props = { params: Promise<{ id: string }> };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const example = findExample((await params).id);
  return { title: example?.title ?? "Example" };
}

export default async function ExamplePage({ params }: Props) {
  const example = findExample((await params).id);
  if (!example) notFound();
  const humanFlagged = example.human_labels.length > 0;
  return (
    <div className="space-y-6">
      <div className="max-w-3xl space-y-2">
        <Link href="/examples" className="text-sm text-blue-700 underline dark:text-blue-400">
          ← All examples
        </Link>
        <h1 className="text-2xl font-semibold">{example.title}</h1>
        <p className="text-zinc-700 dark:text-zinc-300">{example.why}</p>
        {example.kind === "real" && (
          <p className="text-sm text-zinc-600 dark:text-zinc-400">
            {humanFlagged
              ? "The dashed underline marks what the human annotators flagged. Compare it with GroundCheck’s verdicts: agreement and disagreement are both shown as they came out."
              : "The human annotators flagged nothing in this answer."}
          </p>
        )}
        <p className="text-xs text-zinc-500 dark:text-zinc-400">{example.provenance}</p>
        {/* Only where an API can re-run it; the $0 deployment has none (ADR 0035). */}
        {API_URL !== null && (
          <Link
            href={`/?example=${example.id}`}
            className="inline-block rounded-md border border-zinc-300 px-3 py-1.5 text-sm hover:bg-zinc-100 dark:border-zinc-600 dark:hover:bg-zinc-800"
          >
            Open in the checker
          </Link>
        )}
      </div>
      <ReportView
        answer={example.answer}
        report={example.report}
        humanLabels={example.human_labels}
        sourceTexts={example.sources.map((s) => s.text)}
      />
    </div>
  );
}

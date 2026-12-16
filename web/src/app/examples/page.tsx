import type { Metadata } from "next";
import Link from "next/link";
import { gallery } from "@/lib/data";
import { percent } from "@/lib/format";

export const metadata: Metadata = { title: "Examples" };

export default function ExamplesPage() {
  return (
    <div className="space-y-6">
      <div className="max-w-3xl space-y-2">
        <h1 className="text-2xl font-semibold">Examples</h1>
        <p className="text-zinc-700 dark:text-zinc-300">
          Each report below is real output of the free default pipeline. Real answers come from
          the RAGTruth dataset and were picked by a fixed rule, not by how well GroundCheck does
          on them; the constructed ones were written to show one problem each.
        </p>
        <p className="text-xs text-zinc-500 dark:text-zinc-400">
          Built {gallery.generated.date} at commit {gallery.generated.commit} with{" "}
          {gallery.generated.verifier}.
        </p>
      </div>
      <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {gallery.examples.map((example) => {
          const s = example.report.summary;
          return (
            <li key={example.id}>
              <Link
                href={`/examples/${example.id}`}
                className="flex h-full flex-col gap-2 rounded-lg border border-zinc-200 bg-white p-4 hover:border-blue-400 dark:border-zinc-700 dark:bg-zinc-900"
              >
                <span className="text-xs font-medium tracking-wide text-zinc-500 uppercase dark:text-zinc-400">
                  {example.kind === "real" ? "Real AI answer" : "Constructed"}
                </span>
                <span className="font-semibold">{example.title}</span>
                <span className="line-clamp-3 text-sm text-zinc-700 dark:text-zinc-300">
                  {example.why}
                </span>
                <span className="mt-auto text-sm text-zinc-600 dark:text-zinc-400">
                  {percent(s.groundedness)} grounded · {s.n_claims} claims ·{" "}
                  {s.n_contradicted} contradicted · {example.report.fixes.length} fixes
                </span>
              </Link>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

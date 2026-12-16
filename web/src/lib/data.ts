// Typed access to the two generated data files the site ships with.
//
// Both are written by Python scripts from saved runs (eval/build_dashboard.py,
// eval/build_gallery.py) and checked by tests/test_web_data.py, so the pages
// never show a number that is not in a run record.
import evaluationJson from "@/data/evaluation.json";
import examplesJson from "@/data/examples.json";
import type { CheckReport } from "./api";

export interface Interval {
  value: number;
  ci_low: number;
  ci_high: number;
}

export interface Column {
  key: string;
  label: string;
  format: "score" | "ms";
  chart?: boolean;
}

export interface Provenance {
  run: string;
  commit: string;
  date: string;
  command: string;
}

export interface TableRow extends Provenance {
  label: string;
  default: boolean;
  cells: Record<string, Interval | number>;
}

export interface Table {
  id: string;
  title: string;
  description: string;
  split: string;
  columns: Column[];
  rows: TableRow[];
}

export interface Bin {
  lower: number;
  upper: number;
  count: number;
  accuracy: number | null;
  mean_confidence: number | null;
}

export interface Evaluation {
  note: string;
  tables: Table[];
  calibration: Provenance & {
    title: string;
    bins: Bin[];
    ece: Interval;
    confusion: { labels: string[]; rows_gold_columns_pred: number[][] };
  };
  latency: Provenance & {
    title: string;
    n_requests: number;
    hardware: string;
    cold: Record<"mean_s" | "p50_s" | "p95_s" | "max_s", number>;
    warm: Record<"mean_s" | "p50_s" | "p95_s" | "max_s", number>;
    claims_per_request: number;
    verifications_per_request: number;
    ms_per_verification: number;
    model_load_s: number;
  };
  not_measured: string[];
}

export interface ExampleSource {
  url?: string;
  title?: string;
  text: string;
}

export interface Example {
  id: string;
  kind: "real" | "constructed";
  title: string;
  why: string;
  answer: string;
  sources: ExampleSource[];
  human_labels: { start: number; end: number; type: string }[];
  provenance: string;
  report: CheckReport;
}

export interface Gallery {
  note: string;
  generated: { date: string; commit: string; dirty: boolean; command: string; verifier: string };
  examples: Example[];
}

// JSON imports are typed from their contents; we assert the documented shape
// once here instead of everywhere they are used.
export const evaluation = evaluationJson as unknown as Evaluation;
export const gallery = examplesJson as unknown as Gallery;

export function findExample(id: string): Example | undefined {
  return gallery.examples.find((e) => e.id === id);
}

export const REPO_URL = "https://github.com/dev-aabhinav/groundcheck";

/** Link to a file or folder in the repository at the commit that produced it. */
export function repoLink(path: string, commit = "main"): string {
  return `${REPO_URL}/tree/${commit}/${path}`;
}

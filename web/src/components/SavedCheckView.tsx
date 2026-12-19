"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ApiError, type CheckReport, getCheck, type SavedCheck } from "@/lib/api";
import { NoApiNotice } from "./CheckForm";
import { ReportView } from "./ReportView";

/** Loads a saved check by id (share links) and shows it like a fresh one. */
export function SavedCheckView({ id }: { id: string }) {
  const [saved, setSaved] = useState<SavedCheck | null>(null);
  const [error, setError] = useState<ApiError | null>(null);

  useEffect(() => {
    let cancelled = false; // ignore a late answer after the user has navigated away
    getCheck(id)
      .then((result) => !cancelled && setSaved(result))
      .catch((e) => !cancelled && setError(e instanceof ApiError ? e : new ApiError("server", String(e))));
    return () => {
      cancelled = true;
    };
  }, [id]);

  if (error?.kind === "unavailable") {
    // Share links need the API that saved the check; this deployment has none.
    return (
      <div className="space-y-4">
        <h1 className="text-2xl font-semibold">Saved checks are not available on this site</h1>
        <NoApiNotice />
      </div>
    );
  }
  if (error) {
    return (
      <div role="alert" className="space-y-2">
        <h1 className="text-2xl font-semibold">
          {error.kind === "not_found" ? "This check does not exist or has expired" : "Could not load this check"}
        </h1>
        <p className="text-zinc-700 dark:text-zinc-300">
          {error.kind === "not_found" ? "Saved checks are kept for 30 days." : error.message}
        </p>
        <Link href="/" className="text-blue-700 underline dark:text-blue-400">
          Check an answer
        </Link>
      </div>
    );
  }
  if (!saved) {
    return (
      <p className="text-zinc-600 dark:text-zinc-400" aria-live="polite">
        Loading the saved check…
      </p>
    );
  }
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Saved check</h1>
        <p className="text-sm text-zinc-600 dark:text-zinc-400">
          Checked {new Date(saved.created_at).toLocaleString()}
        </p>
      </div>
      {/* Saved reports are stored as they were produced; older ones may lack newer fields. */}
      <ReportView answer={saved.answer} report={saved.report as unknown as CheckReport} />
    </div>
  );
}

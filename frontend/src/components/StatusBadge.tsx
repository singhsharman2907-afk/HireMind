import React from "react";

const STYLES: Record<string, string> = {
  active: "bg-emerald-100 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300",
  completed: "bg-emerald-100 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300",
  shortlisted: "bg-emerald-100 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300",
  processed: "bg-emerald-100 text-emerald-800 dark:bg-emerald-950/60 dark:text-emerald-300",
  new: "bg-indigo-100 text-indigo-800 dark:bg-indigo-950/60 dark:text-indigo-300",
  pending: "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300",
  reviewed: "bg-blue-100 text-blue-800 dark:bg-blue-950/60 dark:text-blue-300",
  draft: "bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300",
  hold: "bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300",
  duplicate: "bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300",
  processing: "bg-blue-100 text-blue-800 dark:bg-blue-950/60 dark:text-blue-300",
  closed: "bg-slate-200 text-slate-700 dark:bg-slate-800 dark:text-slate-400",
  archived: "bg-slate-200 text-slate-700 dark:bg-slate-800 dark:text-slate-400",
  declined: "bg-rose-100 text-rose-800 dark:bg-rose-950/60 dark:text-rose-300",
  failed: "bg-rose-100 text-rose-800 dark:bg-rose-950/60 dark:text-rose-300",
};

export function StatusBadge({ status }: { status: string }) {
  const cls = STYLES[status.toLowerCase()] || STYLES.pending;
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium capitalize ${cls}`}>
      {status}
    </span>
  );
}

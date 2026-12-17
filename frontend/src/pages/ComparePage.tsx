import React, { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Columns3, ShieldAlert } from "lucide-react";
import { apiRequest } from "../api/client";
import { StatusBadge } from "../components/StatusBadge";
import type { CandidateCompareResponse, CandidateListItem, Job } from "../types/api";

export function ComparePage() {
  const [searchParams] = useSearchParams();
  const [candidates, setCandidates] = useState<CandidateListItem[]>([]);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [selectedIds, setSelectedIds] = useState<string[]>(() => {
    const raw = searchParams.get("ids");
    return raw ? raw.split(",").filter(Boolean).slice(0, 4) : [];
  });
  const [jobId, setJobId] = useState<string>(() => searchParams.get("job_id") || "");
  const [comparison, setComparison] = useState<CandidateCompareResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      apiRequest<CandidateListItem[]>("/api/candidates"),
      apiRequest<Job[]>("/api/jobs"),
    ]).then(([candList, jobList]) => {
      setCandidates(candList);
      setJobs(jobList);
    });
  }, []);

  const runComparison = async (ids: string[], targetJob: string) => {
    if (ids.length < 2) {
      setError("Select at least 2 candidates (up to 4) to compare side by side.");
      return;
    }
    setError(null);
    setLoading(true);
    try {
      const res = await apiRequest<CandidateCompareResponse>("/api/candidates/compare", {
        method: "POST",
        body: JSON.stringify({
          candidate_ids: ids,
          job_id: targetJob || null,
        }),
      });
      setComparison(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Comparison failed");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (selectedIds.length >= 2) {
      runComparison(selectedIds, jobId);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const toggleCandidate = (id: string) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : prev.length < 4 ? [...prev, id] : prev
    );
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          Candidate Comparison
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Side-by-side analysis of skills, experience, projects, missing requirements, and AI explanations
        </p>
      </div>

      <div className="card-surface space-y-4 p-5">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700 dark:text-slate-300">
              Target Job Description (Optional)
            </label>
            <select
              value={jobId}
              onChange={(e) => setJobId(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
            >
              <option value="">General Profile Comparison</option>
              {jobs.map((j) => (
                <option key={j.id} value={j.id}>
                  {j.title}
                </option>
              ))}
            </select>
          </div>
          <div className="flex items-end">
            <button
              onClick={() => runComparison(selectedIds, jobId)}
              disabled={loading || selectedIds.length < 2}
              className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-xs font-semibold text-white hover:bg-brand-700 disabled:opacity-50"
            >
              <Columns3 className="h-4 w-4" />
              <span>{loading ? "Comparing..." : `Compare (${selectedIds.length}/4 selected)`}</span>
            </button>
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          {candidates.map((c) => {
            const active = selectedIds.includes(c.id);
            return (
              <button
                key={c.id}
                type="button"
                onClick={() => toggleCandidate(c.id)}
                className={`rounded-full border px-3 py-1 text-xs font-medium transition ${
                  active
                    ? "border-brand-600 bg-brand-600 text-white"
                    : "border-slate-300 text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
                }`}
              >
                {c.full_name} ({c.total_experience_years}y)
              </button>
            );
          })}
        </div>

        {error && <p className="text-xs text-rose-600">{error}</p>}
      </div>

      {comparison && (
        <div className="space-y-4">
          <div className="card-surface p-5">
            <div className="mb-1 flex items-center gap-2 text-xs font-semibold text-amber-700 dark:text-amber-300">
              <ShieldAlert className="h-4 w-4" />
              <span>AI Comparative Summary {comparison.job_title ? `— ${comparison.job_title}` : ""}</span>
            </div>
            <p className="text-sm text-slate-700 dark:text-slate-200">{comparison.ai_comparison_summary}</p>
            <p className="mt-2 text-[11px] text-slate-400">{comparison.ai_disclaimer}</p>
          </div>

          <div className="card-surface overflow-x-auto p-5">
            <table className="w-full min-w-[700px] text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 dark:border-slate-800">
                  <th className="w-40 py-3 pr-4 font-semibold text-slate-500">Attribute</th>
                  {comparison.candidates.map((c) => (
                    <th key={c.candidate_id} className="py-3 pr-4 text-sm font-bold text-slate-900 dark:text-white">
                      {c.full_name}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                <tr>
                  <td className="py-3 pr-4 font-semibold text-slate-500">Match Score</td>
                  {comparison.candidates.map((c) => (
                    <td key={c.candidate_id} className="py-3 pr-4 text-base font-bold text-brand-600">
                      {c.effective_score !== null && c.effective_score !== undefined
                        ? `${c.effective_score}%`
                        : "—"}
                    </td>
                  ))}
                </tr>
                <tr>
                  <td className="py-3 pr-4 font-semibold text-slate-500">Decision</td>
                  {comparison.candidates.map((c) => (
                    <td key={c.candidate_id} className="py-3 pr-4">
                      <StatusBadge status={c.recruiter_decision} />
                    </td>
                  ))}
                </tr>
                <tr>
                  <td className="py-3 pr-4 font-semibold text-slate-500">Experience</td>
                  {comparison.candidates.map((c) => (
                    <td key={c.candidate_id} className="py-3 pr-4">
                      {c.total_experience_years} years
                    </td>
                  ))}
                </tr>
                <tr>
                  <td className="py-3 pr-4 font-semibold text-slate-500">Verified Skills</td>
                  {comparison.candidates.map((c) => (
                    <td key={c.candidate_id} className="py-3 pr-4">
                      <div className="flex flex-wrap gap-1">
                        {c.skills.slice(0, 12).map((sk) => (
                          <span
                            key={sk}
                            className="rounded bg-slate-100 px-1.5 py-0.5 text-[11px] dark:bg-slate-800"
                          >
                            {sk}
                          </span>
                        ))}
                      </div>
                    </td>
                  ))}
                </tr>
                <tr>
                  <td className="py-3 pr-4 font-semibold text-slate-500">Required Coverage</td>
                  {comparison.candidates.map((c) => (
                    <td key={c.candidate_id} className="py-3 pr-4 text-emerald-700 dark:text-emerald-400">
                      {c.matched_required_skills.join(", ") || "—"}
                    </td>
                  ))}
                </tr>
                <tr>
                  <td className="py-3 pr-4 font-semibold text-slate-500">Missing Requirements</td>
                  {comparison.candidates.map((c) => (
                    <td key={c.candidate_id} className="py-3 pr-4 text-rose-600 dark:text-rose-400">
                      {c.missing_required_skills.join(", ") || "None"}
                    </td>
                  ))}
                </tr>
                <tr>
                  <td className="py-3 pr-4 font-semibold text-slate-500">Projects</td>
                  {comparison.candidates.map((c) => (
                    <td key={c.candidate_id} className="py-3 pr-4">
                      {c.top_projects.length > 0 ? (
                        <ul className="list-disc space-y-1 pl-4">
                          {c.top_projects.map((p, i) => (
                            <li key={i}>{p}</li>
                          ))}
                        </ul>
                      ) : (
                        `${c.projects_count} project(s)`
                      )}
                    </td>
                  ))}
                </tr>
                <tr>
                  <td className="py-3 pr-4 font-semibold text-slate-500">Education</td>
                  {comparison.candidates.map((c) => (
                    <td key={c.candidate_id} className="py-3 pr-4">
                      {c.education.map((e) => e.degree).filter(Boolean).join("; ") || "—"}
                    </td>
                  ))}
                </tr>
                <tr>
                  <td className="py-3 pr-4 font-semibold text-slate-500">AI Explanation</td>
                  {comparison.candidates.map((c) => (
                    <td key={c.candidate_id} className="py-3 pr-4 text-slate-600 dark:text-slate-300">
                      {c.explanation}
                    </td>
                  ))}
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

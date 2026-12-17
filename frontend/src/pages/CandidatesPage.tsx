import React, { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Columns3, Search, Star } from "lucide-react";
import { apiRequest } from "../api/client";
import { ScoreRing } from "../components/ScoreRing";
import { StatusBadge } from "../components/StatusBadge";
import type { CandidateListItem, Job } from "../types/api";

export function CandidatesPage() {
  const navigate = useNavigate();
  const [candidates, setCandidates] = useState<CandidateListItem[]>([]);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [loading, setLoading] = useState(true);

  const [searchQ, setSearchQ] = useState("");
  const [jobId, setJobId] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [skillFilter, setSkillFilter] = useState("");
  const [minScore, setMinScore] = useState("");
  const [selectedIds, setSelectedIds] = useState<string[]>([]);

  const loadCandidates = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (searchQ.trim()) params.set("q", searchQ.trim());
      if (jobId) params.set("job_id", jobId);
      if (statusFilter) params.set("status", statusFilter);
      if (skillFilter.trim()) params.set("skill", skillFilter.trim());
      if (minScore) params.set("min_score", minScore);

      const qs = params.toString() ? `?${params.toString()}` : "";
      const list = await apiRequest<CandidateListItem[]>(`/api/candidates${qs}`);
      setCandidates(list);
    } finally {
      setLoading(false);
    }
  }, [searchQ, jobId, statusFilter, skillFilter, minScore]);

  useEffect(() => {
    apiRequest<Job[]>("/api/jobs").then(setJobs).catch(() => {});
  }, []);

  useEffect(() => {
    loadCandidates();
  }, [loadCandidates]);

  const toggleSelect = (id: string) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : prev.length < 4 ? [...prev, id] : prev
    );
  };

  const toggleShortlist = async (c: CandidateListItem) => {
    const nextStatus = c.status === "shortlisted" ? "reviewed" : "shortlisted";
    await apiRequest(`/api/candidates/${c.id}`, {
      method: "PATCH",
      body: JSON.stringify({ status: nextStatus }),
    });
    await loadCandidates();
  };

  const goCompare = () => {
    const qs = new URLSearchParams();
    qs.set("ids", selectedIds.join(","));
    if (jobId) qs.set("job_id", jobId);
    navigate(`/compare?${qs.toString()}`);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Candidates
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Filter candidates, inspect skill evidence, shortlist talent, or select 2–4 for comparison
          </p>
        </div>

        <button
          disabled={selectedIds.length < 2}
          onClick={goCompare}
          className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-xs font-semibold text-white hover:bg-brand-700 disabled:opacity-40"
        >
          <Columns3 className="h-4 w-4" />
          <span>Compare Selected ({selectedIds.length}/4)</span>
        </button>
      </div>

      {/* Filters */}
      <div className="card-surface grid grid-cols-1 gap-3 p-4 sm:grid-cols-2 lg:grid-cols-5">
        <div className="relative">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            value={searchQ}
            onChange={(e) => setSearchQ(e.target.value)}
            placeholder="Search name, summary, skill..."
            className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-xs dark:border-slate-700 dark:bg-slate-800"
          />
        </div>

        <select
          value={jobId}
          onChange={(e) => setJobId(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
        >
          <option value="">All Job Matches</option>
          {jobs.map((j) => (
            <option key={j.id} value={j.id}>
              {j.title}
            </option>
          ))}
        </select>

        <input
          value={skillFilter}
          onChange={(e) => setSkillFilter(e.target.value)}
          placeholder="Filter skill (e.g. React)"
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
        />

        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
        >
          <option value="">All Statuses</option>
          <option value="new">New</option>
          <option value="shortlisted">Shortlisted</option>
          <option value="reviewed">Reviewed</option>
          <option value="archived">Archived</option>
        </select>

        <input
          type="number"
          min="0"
          max="100"
          value={minScore}
          onChange={(e) => setMinScore(e.target.value)}
          placeholder="Min Match Score %"
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
        />
      </div>

      {loading ? (
        <div className="text-sm text-slate-500">Loading candidates...</div>
      ) : candidates.length === 0 ? (
        <div className="card-surface p-8 text-center text-sm text-slate-500">
          No candidates match your filters.{" "}
          <Link to="/upload" className="font-semibold text-brand-600 hover:underline">
            Upload resumes
          </Link>{" "}
          to get started.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {candidates.map((c) => {
            const checked = selectedIds.includes(c.id);
            const score =
              c.top_match?.recruiter_override_score ?? c.top_match?.overall_score ?? null;

            return (
              <div
                key={c.id}
                className={`card-surface flex flex-col justify-between p-5 transition ${
                  checked ? "ring-2 ring-brand-500" : ""
                }`}
              >
                <div>
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-start gap-3">
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => toggleSelect(c.id)}
                        aria-label={`Select ${c.full_name} for comparison`}
                        className="mt-1 h-4 w-4 rounded border-slate-300 text-brand-600"
                      />
                      <div>
                        <Link
                          to={`/candidates/${c.id}`}
                          className="text-base font-bold text-slate-900 hover:text-brand-600 dark:text-white"
                        >
                          {c.full_name}
                        </Link>
                        <div className="text-xs text-slate-500 dark:text-slate-400">
                          {[c.email, c.location, `${c.total_experience_years} yrs exp`]
                            .filter(Boolean)
                            .join(" • ")}
                        </div>
                      </div>
                    </div>

                    <div className="flex items-center gap-2">
                      {score !== null && <ScoreRing score={score} size={48} />}
                      <StatusBadge status={c.status} />
                    </div>
                  </div>

                  {c.summary && (
                    <p className="mt-3 line-clamp-2 text-xs text-slate-600 dark:text-slate-300">
                      {c.summary}
                    </p>
                  )}

                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {c.skills.slice(0, 8).map((sk) => (
                      <span
                        key={sk.id}
                        className="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-300"
                      >
                        {sk.skill_name}
                      </span>
                    ))}
                  </div>

                  {c.top_match && (
                    <div className="mt-3 rounded-lg bg-slate-50 p-2.5 text-[11px] text-slate-600 dark:bg-slate-800/60 dark:text-slate-300">
                      <span className="font-semibold">{c.top_match.job_title}: </span>
                      {c.top_match.explanation.slice(0, 140)}...
                    </div>
                  )}
                </div>

                <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3 dark:border-slate-800">
                  <button
                    onClick={() => toggleShortlist(c)}
                    className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-medium ${
                      c.status === "shortlisted"
                        ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300"
                        : "border border-slate-200 text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300"
                    }`}
                  >
                    <Star className="h-3.5 w-3.5" />
                    <span>{c.status === "shortlisted" ? "Shortlisted" : "Shortlist"}</span>
                  </button>

                  <Link
                    to={`/candidates/${c.id}`}
                    className="text-xs font-semibold text-brand-600 hover:underline"
                  >
                    View Full Profile →
                  </Link>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

import React, { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ArrowLeft, Award, Briefcase, FolderGit2, GraduationCap, ShieldAlert, Trash2 } from "lucide-react";
import { apiRequest } from "../api/client";
import { ScoreRing } from "../components/ScoreRing";
import { StatusBadge } from "../components/StatusBadge";
import type { CandidateDetail, CandidateMatchSummary } from "../types/api";

export function CandidateProfilePage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const [candidate, setCandidate] = useState<CandidateDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [notes, setNotes] = useState("");
  const [status, setStatus] = useState<CandidateDetail["status"]>("new");
  const [saving, setSaving] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);

  const loadCandidate = useCallback(async () => {
    if (!id) return;
    setLoading(true);
    try {
      const detail = await apiRequest<CandidateDetail>(`/api/candidates/${id}`);
      setCandidate(detail);
      setNotes(detail.recruiter_notes || "");
      setStatus(detail.status);
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    loadCandidate();
  }, [loadCandidate]);

  const handleSaveProfile = async () => {
    if (!id) return;
    setSaving(true);
    try {
      const updated = await apiRequest<CandidateDetail>(`/api/candidates/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ status, recruiter_notes: notes }),
      });
      setCandidate(updated);
      setFeedback("Recruiter notes and status saved.");
    } finally {
      setSaving(false);
    }
  };

  const handleOverride = async (
    match: CandidateMatchSummary,
    decision: CandidateMatchSummary["recruiter_decision"],
    overrideScore?: number | null,
    reason?: string
  ) => {
    await apiRequest(`/api/matches/${match.id}/override`, {
      method: "PATCH",
      body: JSON.stringify({
        recruiter_decision: decision,
        recruiter_override_score: overrideScore,
        override_reason: reason,
      }),
    });
    setFeedback("Match decision updated.");
    await loadCandidate();
  };

  const handleDeleteCandidate = async () => {
    if (!candidate) return;
    if (!window.confirm(`Permanently delete ${candidate.full_name} and all stored resume/vector data?`)) return;
    await apiRequest(`/api/candidates/${candidate.id}`, { method: "DELETE" });
    navigate("/candidates");
  };

  if (loading) {
    return <div className="p-6 text-sm text-slate-500">Loading candidate profile...</div>;
  }
  if (!candidate) {
    return <div className="p-6 text-sm text-rose-600">Candidate not found.</div>;
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          to="/candidates"
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-600 hover:text-brand-600 dark:text-slate-300"
        >
          <ArrowLeft className="h-4 w-4" />
          <span>Back to Candidates</span>
        </Link>
        <button
          onClick={handleDeleteCandidate}
          className="inline-flex items-center gap-1.5 rounded-lg border border-rose-200 px-3 py-1.5 text-xs font-semibold text-rose-600 hover:bg-rose-50 dark:border-rose-900 dark:hover:bg-rose-950/40"
        >
          <Trash2 className="h-3.5 w-3.5" />
          <span>Delete Candidate Data</span>
        </button>
      </div>

      {feedback && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2 text-xs font-medium text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-300">
          {feedback}
        </div>
      )}

      {/* Header Card */}
      <div className="card-surface p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-3">
              <h1 className="text-2xl font-bold text-slate-900 dark:text-white">
                {candidate.full_name}
              </h1>
              <StatusBadge status={candidate.status} />
            </div>
            <div className="mt-1 flex flex-wrap gap-3 text-xs text-slate-500 dark:text-slate-400">
              {candidate.email && <span>{candidate.email}</span>}
              {candidate.phone && <span>{candidate.phone}</span>}
              {candidate.location && <span>{candidate.location}</span>}
              <span>{candidate.total_experience_years} yrs parsed experience</span>
              {candidate.original_filename && <span>File: {candidate.original_filename}</span>}
            </div>
            {candidate.summary && (
              <p className="mt-3 max-w-3xl text-sm leading-relaxed text-slate-700 dark:text-slate-300">
                {candidate.summary}
              </p>
            )}
          </div>

          <div className="flex flex-col gap-2 sm:w-64">
            <select
              value={status}
              onChange={(e) => setStatus(e.target.value as CandidateDetail["status"])}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
            >
              <option value="new">New</option>
              <option value="shortlisted">Shortlisted</option>
              <option value="reviewed">Reviewed</option>
              <option value="archived">Archived</option>
            </select>
            <textarea
              rows={2}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Recruiter notes..."
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
            />
            <button
              onClick={handleSaveProfile}
              disabled={saving}
              className="rounded-lg bg-brand-600 px-3 py-2 text-xs font-semibold text-white hover:bg-brand-700 disabled:opacity-60"
            >
              {saving ? "Saving..." : "Save Recruiter Review"}
            </button>
          </div>
        </div>
      </div>

      {/* Job Match Breakdown */}
      <div className="card-surface p-6">
        <h2 className="mb-3 text-base font-bold text-slate-900 dark:text-white">
          Explainable Job Match Reports
        </h2>
        {candidate.matches.length === 0 ? (
          <p className="text-xs text-slate-500">
            Not matched to a job yet. Run &ldquo;Match All&rdquo; from the Job Descriptions page.
          </p>
        ) : (
          <div className="space-y-4">
            {candidate.matches.map((m) => (
              <MatchReportCard key={m.id} match={m} onOverride={handleOverride} />
            ))}
          </div>
        )}
      </div>

      {/* Skills + Experience + Projects + Education */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="card-surface p-5">
          <h2 className="mb-3 text-sm font-bold text-slate-900 dark:text-white">
            Extracted Technical Skills ({candidate.skills.length})
          </h2>
          <div className="space-y-2">
            {candidate.skills.map((sk) => (
              <div
                key={sk.id}
                className="rounded-lg border border-slate-100 p-2.5 text-xs dark:border-slate-800"
              >
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-slate-900 dark:text-white">{sk.skill_name}</span>
                  <span className="rounded bg-slate-100 px-2 py-0.5 text-[10px] uppercase text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                    {sk.category} • {sk.proficiency_level}
                  </span>
                </div>
                {sk.evidence_snippet && (
                  <p className="mt-1 text-[11px] italic text-slate-500 dark:text-slate-400">
                    &ldquo;{sk.evidence_snippet}&rdquo;
                  </p>
                )}
              </div>
            ))}
          </div>
        </div>

        <div className="space-y-6">
          <div className="card-surface p-5">
            <div className="mb-3 flex items-center gap-2">
              <Briefcase className="h-4 w-4 text-brand-600" />
              <h2 className="text-sm font-bold text-slate-900 dark:text-white">Work Experience</h2>
            </div>
            {candidate.work_experience.length === 0 ? (
              <p className="text-xs text-slate-400">No work experience entries parsed.</p>
            ) : (
              <div className="space-y-3">
                {candidate.work_experience.map((exp, idx) => (
                  <div key={idx} className="border-l-2 border-brand-500 pl-3 text-xs">
                    <div className="font-semibold text-slate-900 dark:text-white">
                      {exp.role} {exp.company ? `@ ${exp.company}` : ""}
                    </div>
                    {exp.duration && <div className="text-[11px] text-slate-400">{exp.duration}</div>}
                    {exp.highlights && exp.highlights.length > 0 && (
                      <ul className="mt-1 list-disc space-y-0.5 pl-4 text-slate-600 dark:text-slate-300">
                        {exp.highlights.map((h, i) => (
                          <li key={i}>{h}</li>
                        ))}
                      </ul>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="card-surface p-5">
            <div className="mb-3 flex items-center gap-2">
              <FolderGit2 className="h-4 w-4 text-brand-600" />
              <h2 className="text-sm font-bold text-slate-900 dark:text-white">Projects</h2>
            </div>
            {candidate.projects.length === 0 ? (
              <p className="text-xs text-slate-400">No projects parsed.</p>
            ) : (
              <div className="space-y-2.5 text-xs">
                {candidate.projects.map((p, idx) => (
                  <div key={idx} className="rounded-lg bg-slate-50 p-3 dark:bg-slate-800/60">
                    <div className="font-semibold text-slate-900 dark:text-white">{p.name}</div>
                    <p className="mt-1 text-slate-600 dark:text-slate-300">{p.description}</p>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="card-surface p-5">
            <div className="mb-3 flex items-center gap-2">
              <GraduationCap className="h-4 w-4 text-brand-600" />
              <h2 className="text-sm font-bold text-slate-900 dark:text-white">
                Education & Certifications
              </h2>
            </div>
            <div className="space-y-2 text-xs">
              {candidate.education.map((edu, idx) => (
                <div key={idx} className="text-slate-700 dark:text-slate-300">
                  <span className="font-semibold">{edu.degree}</span>{" "}
                  {[edu.field_of_study, edu.institution, edu.graduation_year].filter(Boolean).join(" • ")}
                </div>
              ))}
              {candidate.certifications.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-1.5 pt-2">
                  {candidate.certifications.map((cert, idx) => (
                    <span
                      key={idx}
                      className="inline-flex items-center gap-1 rounded-md bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-800 dark:bg-amber-950/50 dark:text-amber-300"
                    >
                      <Award className="h-3 w-3" />
                      {cert}
                    </span>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* AI Analysis Disclosure */}
      {candidate.analyses[0] && (
        <div className="card-surface p-5">
          <div className="mb-2 flex items-center gap-2 text-xs font-semibold text-amber-700 dark:text-amber-300">
            <ShieldAlert className="h-4 w-4" />
            <span>
              AI Analysis Summary ({candidate.analyses[0].analysis_mode}) — {candidate.analyses[0].ai_disclaimer}
            </span>
          </div>
          <div className="grid grid-cols-1 gap-4 text-xs sm:grid-cols-2">
            <div>
              <div className="mb-1 font-semibold text-emerald-700 dark:text-emerald-400">Strengths</div>
              <ul className="list-disc space-y-1 pl-4 text-slate-600 dark:text-slate-300">
                {candidate.analyses[0].strengths.map((s, i) => (
                  <li key={i}>{s}</li>
                ))}
              </ul>
            </div>
            <div>
              <div className="mb-1 font-semibold text-amber-700 dark:text-amber-400">Gaps to Verify</div>
              <ul className="list-disc space-y-1 pl-4 text-slate-600 dark:text-slate-300">
                {candidate.analyses[0].gaps_and_risks.map((g, i) => (
                  <li key={i}>{g}</li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function MatchReportCard({
  match,
  onOverride,
}: {
  match: CandidateMatchSummary;
  onOverride: (
    m: CandidateMatchSummary,
    decision: CandidateMatchSummary["recruiter_decision"],
    score?: number | null,
    reason?: string
  ) => Promise<void>;
}) {
  const [overrideInput, setOverrideInput] = useState(
    match.recruiter_override_score !== null && match.recruiter_override_score !== undefined
      ? String(match.recruiter_override_score)
      : ""
  );
  const [reason, setReason] = useState(match.override_reason || "");

  const effectiveScore = match.recruiter_override_score ?? match.overall_score;

  const subBars = [
    { label: "Skills", value: match.skill_score },
    { label: "Semantic", value: match.semantic_score },
    { label: "Experience", value: match.experience_score },
    { label: "Coverage", value: match.coverage_score },
    { label: "Education", value: match.education_score },
  ];

  return (
    <div className="rounded-xl border border-slate-200 p-4 dark:border-slate-800">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex items-center gap-4">
          <ScoreRing score={effectiveScore} size={64} />
          <div>
            <div className="flex items-center gap-2">
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                {match.job_title || "Job Match"}
              </h3>
              <StatusBadge status={match.recruiter_decision} />
              {match.recruiter_override_score !== null && match.recruiter_override_score !== undefined && (
                <span className="text-[11px] font-medium text-amber-600">
                  (Human override; AI: {match.overall_score}%)
                </span>
              )}
            </div>
            <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">{match.explanation}</p>
          </div>
        </div>
      </div>

      <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-5">
        {subBars.map((b) => (
          <div key={b.label} className="rounded-lg bg-slate-50 p-2 dark:bg-slate-800/60">
            <div className="flex justify-between text-[11px] text-slate-500 dark:text-slate-400">
              <span>{b.label}</span>
              <span className="font-bold text-slate-800 dark:text-slate-100">{Math.round(b.value)}%</span>
            </div>
            <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-700">
              <div className="h-full bg-brand-600" style={{ width: `${Math.min(100, b.value)}%` }} />
            </div>
          </div>
        ))}
      </div>

      <div className="mt-3 flex flex-wrap gap-4 text-xs">
        <div>
          <span className="font-semibold text-emerald-700 dark:text-emerald-400">Matched: </span>
          {match.matched_required_skills.join(", ") || "None"}
        </div>
        <div>
          <span className="font-semibold text-rose-600 dark:text-rose-400">Missing: </span>
          {match.missing_required_skills.join(", ") || "None"}
        </div>
      </div>

      {/* Human Override Controls */}
      <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-3 text-xs dark:border-slate-800">
        <input
          type="number"
          min="0"
          max="100"
          placeholder="Override % (optional)"
          value={overrideInput}
          onChange={(e) => setOverrideInput(e.target.value)}
          className="w-36 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 dark:border-slate-700 dark:bg-slate-800"
        />
        <input
          type="text"
          placeholder="Reason for decision / override"
          value={reason}
          onChange={(e) => setReason(e.target.value)}
          className="min-w-[200px] flex-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 dark:border-slate-700 dark:bg-slate-800"
        />
        {(["shortlisted", "hold", "declined"] as const).map((dec) => (
          <button
            key={dec}
            onClick={() =>
              onOverride(
                match,
                dec,
                overrideInput ? parseFloat(overrideInput) : undefined,
                reason || undefined
              )
            }
            className={`rounded-lg px-3 py-1.5 font-semibold capitalize ${
              dec === "shortlisted"
                ? "bg-emerald-600 text-white hover:bg-emerald-700"
                : dec === "hold"
                ? "bg-amber-500 text-white hover:bg-amber-600"
                : "border border-slate-300 text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300"
            }`}
          >
            {dec}
          </button>
        ))}
      </div>
    </div>
  );
}

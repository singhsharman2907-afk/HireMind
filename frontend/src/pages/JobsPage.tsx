import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Edit2, Play, Plus, Trash2, Users } from "lucide-react";
import { apiRequest } from "../api/client";
import { StatusBadge } from "../components/StatusBadge";
import type { CandidateMatchSummary, Job } from "../types/api";

interface JobApplicantsResponse {
  job: Job;
  applicants: Array<{
    candidate_id: string;
    full_name: string;
    email?: string | null;
    total_experience_years: number;
    candidate_status: string;
    skills: string[];
    match: CandidateMatchSummary;
  }>;
}

export function JobsPage() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [loading, setLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [editingJob, setEditingJob] = useState<Job | null>(null);
  const [selectedApplicants, setSelectedApplicants] = useState<JobApplicantsResponse | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  const [title, setTitle] = useState("");
  const [department, setDepartment] = useState("");
  const [location, setLocation] = useState("Remote");
  const [employmentType, setEmploymentType] = useState("Full-time");
  const [description, setDescription] = useState("");
  const [reqSkillsText, setReqSkillsText] = useState("");
  const [optSkillsText, setOptSkillsText] = useState("");
  const [minExp, setMinExp] = useState("2");
  const [eduReq, setEduReq] = useState("Bachelor's degree in Computer Science or related field");
  const [jobStatus, setJobStatus] = useState<"active" | "closed" | "draft">("active");

  const loadJobs = useCallback(async () => {
    setLoading(true);
    try {
      const list = await apiRequest<Job[]>("/api/jobs");
      setJobs(list);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadJobs();
  }, [loadJobs]);

  const resetForm = () => {
    setEditingJob(null);
    setTitle("");
    setDepartment("");
    setLocation("Remote");
    setEmploymentType("Full-time");
    setDescription("");
    setReqSkillsText("");
    setOptSkillsText("");
    setMinExp("2");
    setEduReq("Bachelor's degree in Computer Science or related field");
    setJobStatus("active");
  };

  const openEdit = (job: Job) => {
    setEditingJob(job);
    setTitle(job.title);
    setDepartment(job.department || "");
    setLocation(job.location || "");
    setEmploymentType(job.employment_type);
    setDescription(job.description);
    setReqSkillsText(job.required_skills.join(", "));
    setOptSkillsText(job.optional_skills.join(", "));
    setMinExp(String(job.min_experience_years));
    setEduReq(job.education_requirement || "");
    setJobStatus(job.status);
    setShowForm(true);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const payload = {
      title,
      department: department || null,
      location: location || null,
      employment_type: employmentType,
      description,
      required_skills: reqSkillsText.split(",").map((s) => s.trim()).filter(Boolean),
      optional_skills: optSkillsText.split(",").map((s) => s.trim()).filter(Boolean),
      min_experience_years: parseFloat(minExp) || 0,
      education_requirement: eduReq || null,
      status: jobStatus,
    };

    if (editingJob) {
      await apiRequest<Job>(`/api/jobs/${editingJob.id}`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      setStatusMessage(`Updated job "${title}".`);
    } else {
      await apiRequest<Job>("/api/jobs", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      setStatusMessage(`Created job "${title}".`);
    }
    setShowForm(false);
    resetForm();
    await loadJobs();
  };

  const handleDelete = async (job: Job) => {
    if (!window.confirm(`Delete job "${job.title}" and its match records?`)) return;
    await apiRequest(`/api/jobs/${job.id}`, { method: "DELETE" });
    if (selectedApplicants?.job.id === job.id) {
      setSelectedApplicants(null);
    }
    await loadJobs();
  };

  const handleMatchAll = async (job: Job) => {
    const res = await apiRequest<{ evaluated_candidates: number }>(`/api/jobs/${job.id}/match-all`, {
      method: "POST",
    });
    setStatusMessage(`Evaluated ${res.evaluated_candidates} candidate(s) against "${job.title}".`);
    await loadJobs();
    await viewApplicants(job.id);
  };

  const viewApplicants = async (jobId: string) => {
    const res = await apiRequest<JobApplicantsResponse>(`/api/jobs/${jobId}/applicants`);
    setSelectedApplicants(res);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Job Descriptions
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Define required skills, experience thresholds, and evaluate candidate matches
          </p>
        </div>
        <button
          onClick={() => {
            resetForm();
            setShowForm((prev) => !prev);
          }}
          className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-xs font-semibold text-white hover:bg-brand-700"
        >
          <Plus className="h-4 w-4" />
          <span>{showForm ? "Cancel" : "New Job Description"}</span>
        </button>
      </div>

      {statusMessage && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs font-medium text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-300">
          {statusMessage}
        </div>
      )}

      {showForm && (
        <form onSubmit={handleSubmit} className="card-surface space-y-4 p-6">
          <h2 className="text-base font-semibold text-slate-900 dark:text-white">
            {editingJob ? "Edit Job Description" : "Create Job Description"}
          </h2>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700 dark:text-slate-300">
                Job Title *
              </label>
              <input
                required
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Full-Stack Developer"
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700 dark:text-slate-300">
                Department
              </label>
              <input
                value={department}
                onChange={(e) => setDepartment(e.target.value)}
                placeholder="Engineering"
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700 dark:text-slate-300">
                Location
              </label>
              <input
                value={location}
                onChange={(e) => setLocation(e.target.value)}
                placeholder="Remote / Hybrid"
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700 dark:text-slate-300">
                Min Experience (Years)
              </label>
              <input
                type="number"
                step="0.5"
                min="0"
                value={minExp}
                onChange={(e) => setMinExp(e.target.value)}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700 dark:text-slate-300">
                Education Requirement
              </label>
              <input
                value={eduReq}
                onChange={(e) => setEduReq(e.target.value)}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700 dark:text-slate-300">
                Status
              </label>
              <select
                value={jobStatus}
                onChange={(e) => setJobStatus(e.target.value as "active" | "closed" | "draft")}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
              >
                <option value="active">Active</option>
                <option value="draft">Draft</option>
                <option value="closed">Closed</option>
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700 dark:text-slate-300">
                Required Skills (comma-separated)
              </label>
              <input
                value={reqSkillsText}
                onChange={(e) => setReqSkillsText(e.target.value)}
                placeholder="React, TypeScript, Python, FastAPI, PostgreSQL"
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700 dark:text-slate-300">
                Optional / Nice-to-Have Skills (comma-separated)
              </label>
              <input
                value={optSkillsText}
                onChange={(e) => setOptSkillsText(e.target.value)}
                placeholder="Docker, AWS, LangChain, Redis"
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700 dark:text-slate-300">
              Job Description * (min 20 characters)
            </label>
            <textarea
              required
              minLength={20}
              rows={4}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Describe role responsibilities, architecture expectations, and impact..."
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
          </div>

          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowForm(false)}
              className="rounded-lg border border-slate-300 px-4 py-2 text-xs font-semibold dark:border-slate-700"
            >
              Cancel
            </button>
            <button
              type="submit"
              className="rounded-lg bg-brand-600 px-4 py-2 text-xs font-semibold text-white hover:bg-brand-700"
            >
              {editingJob ? "Save Changes" : "Create Job"}
            </button>
          </div>
        </form>
      )}

      {/* Jobs Grid */}
      {loading ? (
        <div className="text-sm text-slate-500">Loading job descriptions...</div>
      ) : jobs.length === 0 ? (
        <div className="card-surface p-8 text-center text-sm text-slate-500 dark:text-slate-400">
          No job descriptions yet. Click &ldquo;New Job Description&rdquo; to create your first role.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {jobs.map((job) => (
            <div key={job.id} className="card-surface flex flex-col justify-between p-5">
              <div>
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h3 className="text-base font-bold text-slate-900 dark:text-white">{job.title}</h3>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      {[job.department, job.location, job.employment_type].filter(Boolean).join(" • ")}
                    </p>
                  </div>
                  <StatusBadge status={job.status} />
                </div>

                <p className="mt-3 line-clamp-2 text-xs text-slate-600 dark:text-slate-300">
                  {job.description}
                </p>

                <div className="mt-3 flex flex-wrap gap-1.5">
                  {job.required_skills.slice(0, 6).map((sk) => (
                    <span
                      key={sk}
                      className="rounded-md bg-brand-50 px-2 py-0.5 text-[11px] font-medium text-brand-700 dark:bg-brand-950/60 dark:text-brand-200"
                    >
                      {sk}
                    </span>
                  ))}
                  {job.optional_skills.slice(0, 3).map((sk) => (
                    <span
                      key={sk}
                      className="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] text-slate-600 dark:bg-slate-800 dark:text-slate-300"
                    >
                      +{sk}
                    </span>
                  ))}
                </div>

                <div className="mt-3 flex items-center gap-4 text-xs text-slate-500 dark:text-slate-400">
                  <span>Min Exp: {job.min_experience_years} yrs</span>
                  <span>Applicants: {job.applicant_count}</span>
                  <span>Shortlisted: {job.shortlisted_count}</span>
                </div>
              </div>

              <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3 dark:border-slate-800">
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => viewApplicants(job.id)}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
                  >
                    <Users className="h-3.5 w-3.5" />
                    <span>Applicants ({job.applicant_count})</span>
                  </button>
                  <button
                    onClick={() => handleMatchAll(job)}
                    className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-2.5 py-1.5 text-xs font-medium text-white hover:bg-emerald-700"
                  >
                    <Play className="h-3.5 w-3.5" />
                    <span>Match All</span>
                  </button>
                </div>

                <div className="flex items-center gap-1">
                  <button
                    onClick={() => openEdit(job)}
                    title="Edit job"
                    className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
                  >
                    <Edit2 className="h-4 w-4" />
                  </button>
                  <button
                    onClick={() => handleDelete(job)}
                    title="Delete job"
                    className="rounded-lg p-1.5 text-slate-500 hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-slate-800"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Applicants Drawer/Panel */}
      {selectedApplicants && (
        <div className="card-surface p-5">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-base font-bold text-slate-900 dark:text-white">
                Applicants for {selectedApplicants.job.title}
              </h2>
              <p className="text-xs text-slate-500">
                Sorted by transparent AI match score
              </p>
            </div>
            <button
              onClick={() => setSelectedApplicants(null)}
              className="text-xs font-medium text-slate-500 hover:underline"
            >
              Close
            </button>
          </div>

          {selectedApplicants.applicants.length === 0 ? (
            <p className="text-xs text-slate-500">
              No candidates evaluated for this job yet. Upload resumes or click &ldquo;Match All&rdquo;.
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 text-slate-500 dark:border-slate-800">
                  <tr>
                    <th className="py-2 pr-4">Candidate</th>
                    <th className="py-2 pr-4">Score</th>
                    <th className="py-2 pr-4">Experience</th>
                    <th className="py-2 pr-4">Matched Skills</th>
                    <th className="py-2 pr-4">Decision</th>
                    <th className="py-2">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {selectedApplicants.applicants.map((app) => (
                    <tr key={app.candidate_id}>
                      <td className="py-2.5 pr-4 font-semibold text-slate-900 dark:text-white">
                        {app.full_name}
                      </td>
                      <td className="py-2.5 pr-4 font-bold text-brand-600">
                        {app.match.recruiter_override_score ?? app.match.overall_score}%
                      </td>
                      <td className="py-2.5 pr-4">{app.total_experience_years} yrs</td>
                      <td className="py-2.5 pr-4">
                        {app.match.matched_required_skills.join(", ") || "—"}
                      </td>
                      <td className="py-2.5 pr-4">
                        <StatusBadge status={app.match.recruiter_decision} />
                      </td>
                      <td className="py-2.5">
                        <Link
                          to={`/candidates/${app.candidate_id}`}
                          className="font-semibold text-brand-600 hover:underline"
                        >
                          View Profile
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

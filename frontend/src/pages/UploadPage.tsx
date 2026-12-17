import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { CheckCircle2, FileUp, Loader2, XCircle } from "lucide-react";
import { apiRequest } from "../api/client";
import { StatusBadge } from "../components/StatusBadge";
import type { BatchUploadResponse, Job, ProcessingJob } from "../types/api";

export function UploadPage() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [selectedJobId, setSelectedJobId] = useState<string>("");
  const [files, setFiles] = useState<File[]>([]);
  const [uploading, setUploading] = useState(false);
  const [progressPct, setProgressPct] = useState(0);
  const [batchResult, setBatchResult] = useState<BatchUploadResponse | null>(null);
  const [procJobs, setProcJobs] = useState<ProcessingJob[]>([]);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    const [jobList, procList] = await Promise.all([
      apiRequest<Job[]>("/api/jobs"),
      apiRequest<ProcessingJob[]>("/api/resumes/processing-jobs"),
    ]);
    setJobs(jobList);
    setProcJobs(procList);
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleFileChange = (incoming: FileList | null) => {
    if (!incoming) return;
    setFiles(Array.from(incoming));
    setError(null);
  };

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (files.length === 0) {
      setError("Please select at least one PDF or DOCX resume.");
      return;
    }

    setUploading(true);
    setError(null);
    setProgressPct(25);

    try {
      const formData = new FormData();
      files.forEach((f) => formData.append("files", f));
      if (selectedJobId) {
        formData.append("job_id", selectedJobId);
      }

      setProgressPct(60);
      const result = await apiRequest<BatchUploadResponse>("/api/resumes/upload-batch", {
        method: "POST",
        body: formData,
      });
      setProgressPct(100);
      setBatchResult(result);
      setFiles([]);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
      setProgressPct(0);
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          Resume Upload & Pipeline
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Upload single or batch PDF/DOCX resumes (max 10 MB each). Duplicate SHA-256 hashes are automatically detected.
        </p>
      </div>

      <form onSubmit={handleUpload} className="card-surface space-y-5 p-6">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-700 dark:text-slate-300">
              Target Job Description (Optional — auto-scores matches)
            </label>
            <select
              value={selectedJobId}
              onChange={(e) => setSelectedJobId(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            >
              <option value="">Index only (match against jobs later)</option>
              {jobs.map((j) => (
                <option key={j.id} value={j.id}>
                  {j.title} ({j.status})
                </option>
              ))}
            </select>
          </div>
        </div>

        <label className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-300 bg-slate-50 p-8 text-center transition hover:border-brand-500 dark:border-slate-700 dark:bg-slate-800/40">
          <FileUp className="mb-2 h-8 w-8 text-brand-600" />
          <span className="text-sm font-semibold text-slate-800 dark:text-slate-200">
            Click to select PDF or DOCX resumes
          </span>
          <span className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            Supports up to 100 resumes per batch • Files are validated and never executed
          </span>
          <input
            type="file"
            multiple
            accept=".pdf,.docx"
            onChange={(e) => handleFileChange(e.target.files)}
            className="hidden"
          />
        </label>

        {files.length > 0 && (
          <div className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
            <div className="mb-2 text-xs font-semibold text-slate-700 dark:text-slate-300">
              Selected Files ({files.length})
            </div>
            <div className="max-h-36 space-y-1 overflow-y-auto text-xs text-slate-600 dark:text-slate-400">
              {files.map((f, idx) => (
                <div key={`${f.name}-${idx}`} className="flex justify-between">
                  <span>{f.name}</span>
                  <span>{(f.size / 1024).toFixed(1)} KB</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {uploading && (
          <div className="space-y-1">
            <div className="flex justify-between text-xs text-slate-600 dark:text-slate-300">
              <span className="inline-flex items-center gap-1.5">
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                Parsing resumes, extracting skills, and indexing into ChromaDB...
              </span>
              <span>{progressPct}%</span>
            </div>
            <div className="h-2 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
              <div
                className="h-full bg-brand-600 transition-all duration-300"
                style={{ width: `${progressPct}%` }}
              />
            </div>
          </div>
        )}

        {error && (
          <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300">
            {error}
          </div>
        )}

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={uploading || files.length === 0}
            className="rounded-lg bg-brand-600 px-5 py-2.5 text-xs font-semibold text-white hover:bg-brand-700 disabled:opacity-50"
          >
            {uploading ? "Processing..." : `Process ${files.length || ""} Resume(s)`}
          </button>
        </div>
      </form>

      {batchResult && (
        <div className="card-surface p-5">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-bold text-slate-900 dark:text-white">
              Upload Results ({batchResult.processed_count} processed, {batchResult.duplicate_count} duplicate,{" "}
              {batchResult.failed_count} failed)
            </h2>
            <Link to="/candidates" className="text-xs font-semibold text-brand-600 hover:underline">
              View All Candidates →
            </Link>
          </div>
          <div className="divide-y divide-slate-100 dark:divide-slate-800">
            {batchResult.results.map((r, i) => (
              <div key={`${r.filename}-${i}`} className="flex items-center justify-between py-2.5 text-xs">
                <div className="flex items-center gap-2.5">
                  {r.status === "failed" ? (
                    <XCircle className="h-4 w-4 text-rose-500" />
                  ) : (
                    <CheckCircle2 className="h-4 w-4 text-emerald-500" />
                  )}
                  <div>
                    <div className="font-semibold text-slate-800 dark:text-slate-200">{r.filename}</div>
                    <div className="text-slate-500">{r.message}</div>
                  </div>
                </div>
                <div className="flex items-center gap-3">
                  <StatusBadge status={r.status} />
                  {r.candidate_id && (
                    <Link
                      to={`/candidates/${r.candidate_id}`}
                      className="font-semibold text-brand-600 hover:underline"
                    >
                      Open Profile
                    </Link>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Recent Processing Jobs */}
      <div className="card-surface p-5">
        <h2 className="mb-3 text-sm font-bold text-slate-900 dark:text-white">
          Recent Processing Jobs
        </h2>
        {procJobs.length === 0 ? (
          <p className="text-xs text-slate-400">No processing jobs logged yet.</p>
        ) : (
          <div className="divide-y divide-slate-100 text-xs dark:divide-slate-800">
            {procJobs.slice(0, 10).map((pj) => (
              <div key={pj.id} className="flex items-center justify-between py-2.5">
                <div>
                  <span className="font-medium text-slate-800 dark:text-slate-200">{pj.message}</span>
                  {pj.error_detail && (
                    <div className="text-rose-500">{pj.error_detail}</div>
                  )}
                </div>
                <div className="flex items-center gap-3">
                  <span className="text-slate-400">{pj.progress}%</span>
                  <StatusBadge status={pj.status} />
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

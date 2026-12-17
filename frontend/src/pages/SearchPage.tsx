import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Database, Search, Send, Sparkles } from "lucide-react";
import { apiRequest } from "../api/client";
import type { Job, RagQueryResponse, RagStatus } from "../types/api";

const SAMPLE_QUESTIONS = [
  "Which candidates have React and Node.js experience?",
  "Find candidates with Python and FastAPI projects.",
  "Which candidates have experience with PostgreSQL or MongoDB?",
  "Compare backend and cloud skills across candidates.",
];

export function SearchPage() {
  const [question, setQuestion] = useState("");
  const [jobId, setJobId] = useState("");
  const [jobs, setJobs] = useState<Job[]>([]);
  const [status, setStatus] = useState<RagStatus | null>(null);
  const [result, setResult] = useState<RagQueryResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      apiRequest<Job[]>("/api/jobs"),
      apiRequest<RagStatus>("/api/rag/status"),
    ])
      .then(([j, s]) => {
        setJobs(j);
        setStatus(s);
      })
      .catch(() => {});
  }, []);

  const executeQuery = async (qText: string) => {
    if (qText.trim().length < 3) return;
    setLoading(true);
    setError(null);
    try {
      const res = await apiRequest<RagQueryResponse>("/api/rag/query", {
        method: "POST",
        body: JSON.stringify({
          question: qText.trim(),
          top_k: 6,
          job_id: jobId || null,
        }),
      });
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "RAG query failed");
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    await executeQuery(question);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Semantic Resume Search (RAG)
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Ask natural-language questions grounded exclusively in your workspace&apos;s uploaded resumes
          </p>
        </div>

        {status && (
          <div className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs dark:border-slate-800 dark:bg-slate-900">
            <Database className="h-3.5 w-3.5 text-brand-600" />
            <span>
              {status.indexed_candidates} candidates • {status.indexed_chunks} vector chunks
            </span>
          </div>
        )}
      </div>

      <form onSubmit={handleSubmit} className="card-surface space-y-4 p-5">
        <div className="flex flex-col gap-3 sm:flex-row">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask about skills, projects, frameworks, or experience..."
              className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
          </div>

          <select
            value={jobId}
            onChange={(e) => setJobId(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
          >
            <option value="">All Uploaded Resumes</option>
            {jobs.map((j) => (
              <option key={j.id} value={j.id}>
                Filter by Job: {j.title}
              </option>
            ))}
          </select>

          <button
            type="submit"
            disabled={loading || question.trim().length < 3}
            className="inline-flex items-center justify-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-xs font-semibold text-white hover:bg-brand-700 disabled:opacity-50"
          >
            <Send className="h-3.5 w-3.5" />
            <span>{loading ? "Searching..." : "Ask HireMind"}</span>
          </button>
        </div>

        <div className="flex flex-wrap gap-2">
          {SAMPLE_QUESTIONS.map((q) => (
            <button
              key={q}
              type="button"
              onClick={() => {
                setQuestion(q);
                executeQuery(q);
              }}
              className="rounded-full border border-slate-200 px-3 py-1 text-[11px] text-slate-600 hover:border-brand-500 hover:text-brand-600 dark:border-slate-700 dark:text-slate-300"
            >
              {q}
            </button>
          ))}
        </div>
      </form>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-700 dark:border-rose-900 dark:bg-rose-950/40">
          {error}
        </div>
      )}

      {result && (
        <div className="space-y-4">
          <div className="card-surface p-5">
            <div className="mb-2 flex items-center justify-between">
              <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-brand-600">
                <Sparkles className="h-4 w-4" />
                Grounded Answer ({result.mode})
              </span>
            </div>
            <div className="whitespace-pre-line text-sm leading-relaxed text-slate-800 dark:text-slate-200">
              {result.answer}
            </div>
            <p className="mt-3 text-[11px] text-slate-400">{result.ai_disclaimer}</p>
          </div>

          <div className="card-surface p-5">
            <h2 className="mb-3 text-sm font-bold text-slate-900 dark:text-white">
              Retrieved Resume Sources ({result.citations.length})
            </h2>
            {result.citations.length === 0 ? (
              <p className="text-xs text-slate-400">No matching resume sections found.</p>
            ) : (
              <div className="space-y-3">
                {result.citations.map((cit, i) => (
                  <div
                    key={`${cit.candidate_id}-${i}`}
                    className="rounded-lg border border-slate-200 p-3 text-xs dark:border-slate-800"
                  >
                    <div className="mb-1 flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <Link
                          to={`/candidates/${cit.candidate_id}`}
                          className="font-bold text-brand-600 hover:underline"
                        >
                          {cit.candidate_name}
                        </Link>
                        <span className="rounded bg-slate-100 px-2 py-0.5 text-[10px] font-mono text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                          {cit.section_type}
                        </span>
                      </div>
                      <span className="text-[11px] font-semibold text-emerald-600">
                        Relevance: {(cit.relevance_score * 100).toFixed(0)}%
                      </span>
                    </div>
                    <p className="text-slate-600 dark:text-slate-300">{cit.excerpt}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

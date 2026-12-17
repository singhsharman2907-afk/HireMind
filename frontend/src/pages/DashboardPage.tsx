import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  Briefcase,
  CheckCircle2,
  Cpu,
  FileCheck2,
  TrendingUp,
  Users,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiRequest } from "../api/client";
import { StatusBadge } from "../components/StatusBadge";
import type { DashboardOverview } from "../types/api";

export function DashboardPage() {
  const [data, setData] = useState<DashboardOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiRequest<DashboardOverview>("/api/dashboard/overview")
      .then(setData)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load dashboard"))
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <div className="p-6 text-sm text-slate-500">Loading recruitment overview...</div>;
  }
  if (error || !data) {
    return (
      <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300">
        {error || "Unable to load dashboard."}
      </div>
    );
  }

  const kpis = [
    {
      label: "Resumes Processed",
      value: data.total_resumes_processed,
      icon: FileCheck2,
      tone: "text-brand-600 bg-brand-50 dark:bg-brand-950/60",
    },
    {
      label: "Active Jobs",
      value: data.active_jobs,
      icon: Briefcase,
      tone: "text-emerald-600 bg-emerald-50 dark:bg-emerald-950/60",
    },
    {
      label: "Total Candidates",
      value: data.total_candidates,
      icon: Users,
      tone: "text-sky-600 bg-sky-50 dark:bg-sky-950/60",
    },
    {
      label: "Shortlisted",
      value: data.shortlisted_candidates,
      icon: CheckCircle2,
      tone: "text-violet-600 bg-violet-50 dark:bg-violet-950/60",
    },
    {
      label: "Avg Match Score",
      value: `${data.average_match_score}%`,
      icon: TrendingUp,
      tone: "text-amber-600 bg-amber-50 dark:bg-amber-950/60",
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Recruitment Overview
          </h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Real-time resume intelligence, matching insights, and pipeline activity
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Link
            to="/jobs"
            className="rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            Manage Jobs
          </Link>
          <Link
            to="/upload"
            className="rounded-lg bg-brand-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-brand-700"
          >
            Upload Resumes
          </Link>
        </div>
      </div>

      {/* KPI Row */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
        {kpis.map((kpi) => {
          const Icon = kpi.icon;
          return (
            <div key={kpi.label} className="card-surface p-4">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-500 dark:text-slate-400">
                  {kpi.label}
                </span>
                <span className={`rounded-lg p-2 ${kpi.tone}`}>
                  <Icon className="h-4 w-4" />
                </span>
              </div>
              <div className="mt-2 text-2xl font-bold text-slate-900 dark:text-white">
                {kpi.value}
              </div>
            </div>
          );
        })}
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="card-surface p-5">
          <h2 className="mb-1 text-sm font-semibold text-slate-900 dark:text-white">
            Candidates per Job Description
          </h2>
          <p className="mb-4 text-xs text-slate-500 dark:text-slate-400">
            Evaluated applicants vs. shortlisted candidates across active roles
          </p>
          {data.candidates_per_job.length === 0 ? (
            <div className="flex h-56 items-center justify-center text-xs text-slate-400">
              Create a job description and upload resumes to view job matching stats.
            </div>
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.candidates_per_job}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#94a3b8" opacity={0.2} />
                  <XAxis dataKey="title" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="applicants" name="Applicants" fill="#6366f1" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="shortlisted" name="Shortlisted" fill="#10b981" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="card-surface p-5">
          <h2 className="mb-1 text-sm font-semibold text-slate-900 dark:text-white">
            Top Extracted Technical Skills
          </h2>
          <p className="mb-4 text-xs text-slate-500 dark:text-slate-400">
            Normalized skills verified across uploaded candidate resumes
          </p>
          {data.top_skills.length === 0 ? (
            <div className="flex h-56 items-center justify-center text-xs text-slate-400">
              No extracted skills yet. Upload PDF or DOCX resumes to populate skill analytics.
            </div>
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.top_skills} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" stroke="#94a3b8" opacity={0.2} />
                  <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11 }} />
                  <YAxis type="category" dataKey="skill" width={100} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="count" name="Candidates" fill="#4f46e5" radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      {/* Status, AI Backend, and Recent Activity */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="card-surface p-5">
          <div className="mb-3 flex items-center gap-2">
            <Cpu className="h-4 w-4 text-brand-600" />
            <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
              Processing & AI Engine Status
            </h2>
          </div>
          <div className="space-y-2.5 text-xs">
            <div className="flex items-center justify-between rounded-lg bg-slate-50 p-2.5 dark:bg-slate-800/70">
              <span className="text-slate-500 dark:text-slate-400">LLM Pipeline</span>
              <span className="font-mono font-medium text-slate-900 dark:text-slate-100">
                {data.ai_provider_status.llm_backend}
              </span>
            </div>
            <div className="flex items-center justify-between rounded-lg bg-slate-50 p-2.5 dark:bg-slate-800/70">
              <span className="text-slate-500 dark:text-slate-400">Vector Embeddings</span>
              <span className="font-mono font-medium text-slate-900 dark:text-slate-100">
                {data.ai_provider_status.embedding_backend}
              </span>
            </div>
            <div className="grid grid-cols-2 gap-2 pt-2">
              {Object.entries(data.processing_status_summary).map(([key, val]) => (
                <div
                  key={key}
                  className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 dark:border-slate-800"
                >
                  <span className="capitalize text-slate-500 dark:text-slate-400">{key}</span>
                  <span className="font-bold text-slate-900 dark:text-white">{val}</span>
                </div>
              ))}
            </div>
          </div>
        </div>

        <div className="card-surface p-5 lg:col-span-2">
          <div className="mb-3 flex items-center gap-2">
            <Activity className="h-4 w-4 text-brand-600" />
            <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
              Recent Workspace Activity
            </h2>
          </div>
          {data.recent_activity.length === 0 ? (
            <p className="text-xs text-slate-400">No recent activity recorded.</p>
          ) : (
            <div className="divide-y divide-slate-100 dark:divide-slate-800">
              {data.recent_activity.slice(0, 6).map((item) => (
                <div key={item.id} className="flex items-center justify-between py-2.5 text-xs">
                  <div className="flex items-center gap-2.5">
                    <StatusBadge status={item.resource_type} />
                    <span className="font-medium text-slate-800 dark:text-slate-200">
                      {item.action.replace(/_/g, " ")}
                    </span>
                  </div>
                  <span className="text-slate-400">
                    {new Date(item.created_at).toLocaleString()}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

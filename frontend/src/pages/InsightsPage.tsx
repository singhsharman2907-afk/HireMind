import React, { useEffect, useState } from "react";
import { ShieldCheck } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiRequest } from "../api/client";
import type { InsightsResponse } from "../types/api";

export function InsightsPage() {
  const [insights, setInsights] = useState<InsightsResponse | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiRequest<InsightsResponse>("/api/matches/insights")
      .then(setInsights)
      .finally(() => setLoading(false));
  }, []);

  if (loading) {
    return <div className="p-6 text-sm text-slate-500">Loading AI matching insights...</div>;
  }
  if (!insights) {
    return <div className="p-6 text-sm text-rose-600">Unable to load insights.</div>;
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          AI Matching Insights
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Skill supply vs. job demand gaps, score distribution, and human decision analytics
        </p>
      </div>

      <div className="flex items-start gap-3 rounded-xl border border-indigo-200 bg-indigo-50 p-4 text-xs text-indigo-900 dark:border-indigo-900 dark:bg-indigo-950/40 dark:text-indigo-200">
        <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0" />
        <span>{insights.responsible_ai_notice}</span>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="card-surface p-5">
          <h2 className="mb-1 text-sm font-bold text-slate-900 dark:text-white">
            Skill Supply vs. Job Demand
          </h2>
          <p className="mb-4 text-xs text-slate-500">
            Compares required skills across your jobs against candidate pool availability
          </p>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={insights.skill_supply_vs_demand}>
                <CartesianGrid strokeDasharray="3 3" stroke="#94a3b8" opacity={0.2} />
                <XAxis dataKey="skill" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Legend />
                <Bar dataKey="demand_count" name="Job Demand" fill="#f59e0b" radius={[4, 4, 0, 0]} />
                <Bar dataKey="supply_count" name="Candidate Supply" fill="#6366f1" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card-surface p-5">
          <h2 className="mb-1 text-sm font-bold text-slate-900 dark:text-white">
            Match Score Distribution
          </h2>
          <p className="mb-4 text-xs text-slate-500">
            Distribution of effective match scores across {insights.total_matches} evaluation(s)
          </p>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={insights.score_distribution}>
                <CartesianGrid strokeDasharray="3 3" stroke="#94a3b8" opacity={0.2} />
                <XAxis dataKey="range" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" name="Matches" fill="#10b981" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="card-surface p-5">
        <h2 className="mb-3 text-sm font-bold text-slate-900 dark:text-white">
          Recruiter Decision Breakdown
        </h2>
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          {insights.decision_breakdown.map((d) => (
            <div key={d.decision} className="rounded-lg bg-slate-50 p-4 dark:bg-slate-800/70">
              <div className="text-xs capitalize text-slate-500 dark:text-slate-400">{d.decision}</div>
              <div className="mt-1 text-2xl font-bold text-slate-900 dark:text-white">{d.count}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

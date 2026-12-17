import React, { useState } from "react";
import { Save } from "lucide-react";
import { apiRequest } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import type { MatchWeights, User } from "../types/api";

export function SettingsPage() {
  const { user, refreshUser } = useAuth();
  const { theme, toggleTheme } = useTheme();

  const [fullName, setFullName] = useState(user?.full_name || "");
  const [companyName, setCompanyName] = useState(user?.company_name || "");
  const [weights, setWeights] = useState<MatchWeights>(
    user?.match_weights || {
      skill: 0.35,
      semantic: 0.25,
      experience: 0.2,
      coverage: 0.1,
      education: 0.1,
    }
  );
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const weightSum =
    weights.skill + weights.semantic + weights.experience + weights.coverage + weights.education;

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setMessage(null);
    setError(null);
    setSaving(true);
    try {
      await apiRequest<User>("/api/auth/settings", {
        method: "PUT",
        body: JSON.stringify({
          full_name: fullName,
          company_name: companyName || null,
          match_weights: weights,
        }),
      });
      await refreshUser();
      setMessage("Workspace settings and matching weights saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save settings");
    } finally {
      setSaving(false);
    }
  };

  const weightFields: Array<{ key: keyof MatchWeights; label: string }> = [
    { key: "skill", label: "Technical Skill Overlap" },
    { key: "semantic", label: "Semantic Embedding Similarity" },
    { key: "experience", label: "Years of Experience" },
    { key: "coverage", label: "Evidence Requirement Coverage" },
    { key: "education", label: "Education Relevance" },
  ];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          Workspace Settings
        </h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Configure transparent matching weights, profile details, and interface appearance
        </p>
      </div>

      {message && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs font-medium text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-300">
          {message}
        </div>
      )}
      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs font-medium text-rose-700 dark:border-rose-900 dark:bg-rose-950/40 dark:text-rose-300">
          {error}
        </div>
      )}

      <form onSubmit={handleSave} className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="card-surface space-y-4 p-6">
          <h2 className="text-sm font-bold text-slate-900 dark:text-white">Recruiter Profile</h2>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-400">
              Full Name
            </label>
            <input
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-600 dark:text-slate-400">
              Company / Organization
            </label>
            <input
              value={companyName}
              onChange={(e) => setCompanyName(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
            />
          </div>
          <div className="flex items-center justify-between border-t border-slate-100 pt-4 dark:border-slate-800">
            <div>
              <div className="text-xs font-semibold text-slate-900 dark:text-white">Interface Theme</div>
              <div className="text-[11px] text-slate-500">Current: {theme} mode</div>
            </div>
            <button
              type="button"
              onClick={toggleTheme}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium dark:border-slate-700"
            >
              Switch to {theme === "dark" ? "Light" : "Dark"}
            </button>
          </div>
        </div>

        <div className="card-surface space-y-4 p-6">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold text-slate-900 dark:text-white">
              Matching Engine Weights
            </h2>
            <span
              className={`text-xs font-bold ${
                Math.abs(weightSum - 1) <= 0.02 ? "text-emerald-600" : "text-rose-600"
              }`}
            >
              Sum: {(weightSum * 100).toFixed(0)}% (target 100%)
            </span>
          </div>

          <div className="space-y-3">
            {weightFields.map((wf) => (
              <div key={wf.key}>
                <div className="mb-1 flex justify-between text-xs">
                  <span className="text-slate-700 dark:text-slate-300">{wf.label}</span>
                  <span className="font-mono font-semibold">
                    {(weights[wf.key] * 100).toFixed(0)}%
                  </span>
                </div>
                <input
                  type="range"
                  min="0"
                  max="1"
                  step="0.05"
                  value={weights[wf.key]}
                  onChange={(e) =>
                    setWeights((prev) => ({
                      ...prev,
                      [wf.key]: parseFloat(e.target.value),
                    }))
                  }
                  className="w-full accent-brand-600"
                />
              </div>
            ))}
          </div>

          <button
            type="submit"
            disabled={saving}
            className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-brand-600 px-4 py-2.5 text-xs font-semibold text-white hover:bg-brand-700 disabled:opacity-50"
          >
            <Save className="h-4 w-4" />
            <span>{saving ? "Saving..." : "Save Settings"}</span>
          </button>
        </div>
      </form>
    </div>
  );
}

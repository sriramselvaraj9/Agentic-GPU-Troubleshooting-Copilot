"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { FormEvent, useState } from "react";
import { Plus } from "lucide-react";

import { Card, EmptyState, ErrorState, LoadingState, StatusBadge } from "@/components/ui";
import { apiRequest } from "@/lib/api";
import type { Incident, PaginatedResponse } from "@/types/api";

export default function IncidentsPage() {
  const qc = useQueryClient();
  const [showForm, setShowForm] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState({
    title: "",
    description: "",
    severity: "high",
    initial_log: "",
  });

  const incidents = useQuery({
    queryKey: ["incidents"],
    queryFn: () => apiRequest<PaginatedResponse<Incident>>("/incidents"),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      apiRequest<Incident>("/incidents", {
        method: "POST",
        body: JSON.stringify(form),
      }),
    onSuccess: () => {
      setShowForm(false);
      setError(null);
      setForm({ title: "", description: "", severity: "high", initial_log: "" });
      qc.invalidateQueries({ queryKey: ["incidents"] });
    },
    onError: (err) => setError(err instanceof Error ? err.message : "Failed to create incident."),
  });

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    createMutation.mutate();
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-semibold text-slate-100">Incidents</h1>
          <p className="text-xs text-slate-400">
            Attach training logs and trigger LangGraph root-cause investigation.
          </p>
        </div>
        <button
          onClick={() => setShowForm((v) => !v)}
          className="inline-flex items-center gap-1.5 rounded-lg bg-sky-500 px-3 py-1.5 text-xs font-medium text-slate-950 hover:bg-sky-400"
        >
          <Plus className="h-3.5 w-3.5" /> Report incident
        </button>
      </div>

      {showForm && (
        <Card title="Report Incident" subtitle="Requires Engineer or Admin role.">
          {error && <div className="mb-3"><ErrorState message={error} /></div>}
          <form onSubmit={onSubmit} className="space-y-3">
            <div className="grid gap-3 sm:grid-cols-3">
              <input
                required
                placeholder="Incident title"
                value={form.title}
                onChange={(e) => setForm({ ...form, title: e.target.value })}
                className="rounded-lg border border-border bg-canvas px-3 py-2 text-sm sm:col-span-2"
              />
              <select
                value={form.severity}
                onChange={(e) => setForm({ ...form, severity: e.target.value })}
                className="rounded-lg border border-border bg-canvas px-3 py-2 text-sm"
              >
                <option value="low">low</option>
                <option value="medium">medium</option>
                <option value="high">high</option>
                <option value="critical">critical</option>
              </select>
            </div>
            <textarea
              placeholder="Description..."
              rows={2}
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              className="w-full rounded-lg border border-border bg-canvas px-3 py-2 text-sm"
            />
            <textarea
              placeholder="Paste PyTorch / TensorFlow training logs here (optional)..."
              rows={5}
              value={form.initial_log}
              onChange={(e) => setForm({ ...form, initial_log: e.target.value })}
              className="w-full rounded-lg border border-border bg-canvas px-3 py-2 font-mono text-xs"
            />
            <div className="flex justify-end">
              <button
                type="submit"
                disabled={createMutation.isPending}
                className="rounded-lg bg-sky-500 px-4 py-2 text-xs font-medium text-slate-950 hover:bg-sky-400 disabled:opacity-50"
              >
                {createMutation.isPending ? "Saving..." : "Create Incident"}
              </button>
            </div>
          </form>
        </Card>
      )}

      {incidents.isLoading ? (
        <LoadingState label="Loading incidents..." />
      ) : incidents.isError ? (
        <ErrorState message={incidents.error.message} />
      ) : !incidents.data?.items.length ? (
        <EmptyState
          title="No incidents reported"
          description="Report a training failure with logs to test multi-agent diagnosis."
        />
      ) : (
        <Card title={`Incidents (${incidents.data.total})`}>
          <div className="space-y-2">
            {incidents.data.items.map((inc) => (
              <Link
                key={inc.id}
                href={`/incidents/${inc.id}`}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border bg-elevated/40 p-3.5 text-xs transition hover:border-sky-500/40"
              >
                <div className="min-w-0">
                  <div className="font-semibold text-slate-100">{inc.title}</div>
                  <div className="mt-0.5 text-slate-400">
                    {inc.category} · {inc.root_cause_summary || inc.description || "Awaiting investigation"}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={inc.severity} />
                  <StatusBadge status={inc.status} />
                </div>
              </Link>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}

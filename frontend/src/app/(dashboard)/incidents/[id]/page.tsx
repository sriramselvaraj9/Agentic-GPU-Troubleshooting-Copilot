"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useState } from "react";
import { ArrowLeft, Bot } from "lucide-react";

import { ExecutionTraceView } from "@/components/ExecutionTraceView";
import { Card, ErrorState, LoadingState, StatusBadge } from "@/components/ui";
import { apiRequest } from "@/lib/api";
import type { AgentExecution, Incident } from "@/types/api";

export default function IncidentDetailPage() {
  const params = useParams<{ id: string }>();
  const id = params.id;
  const qc = useQueryClient();
  const [execution, setExecution] = useState<AgentExecution | null>(null);

  const incident = useQuery({
    queryKey: ["incidents", id],
    queryFn: () => apiRequest<Incident>(`/incidents/${id}`),
  });

  const investigate = useMutation({
    mutationFn: () =>
      apiRequest<AgentExecution>(`/incidents/${id}/investigate`, { method: "POST" }),
    onSuccess: (data) => {
      setExecution(data);
      qc.invalidateQueries({ queryKey: ["incidents", id] });
    },
  });

  const decide = useMutation({
    mutationFn: ({ execId, approve }: { execId: string; approve: boolean }) =>
      apiRequest<AgentExecution>(
        `/executions/${execId}/${approve ? "approve" : "reject"}`,
        {
          method: "POST",
          body: JSON.stringify({
            comment: approve ? "Approved from incident view" : "Rejected from incident view",
          }),
        }
      ),
    onSuccess: (data) => setExecution(data),
  });

  if (incident.isLoading) return <LoadingState label="Loading incident..." />;
  if (incident.isError) return <ErrorState message={incident.error.message} />;
  const inc = incident.data!;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <Link
            href="/incidents"
            className="mb-1 inline-flex items-center gap-1 text-xs text-slate-400 hover:text-slate-200"
          >
            <ArrowLeft className="h-3 w-3" /> Back to Incidents
          </Link>
          <h1 className="text-xl font-semibold text-slate-100">{inc.title}</h1>
        </div>
        <button
          onClick={() => investigate.mutate()}
          disabled={investigate.isPending}
          className="inline-flex items-center gap-1.5 rounded-lg bg-sky-500 px-3 py-1.5 text-xs font-medium text-slate-950 hover:bg-sky-400 disabled:opacity-50"
        >
          <Bot className="h-3.5 w-3.5" />
          {investigate.isPending ? "Investigating..." : "Run Agent Investigation"}
        </button>
      </div>

      <Card
        title="Incident Summary"
        action={
          <div className="flex gap-2">
            <StatusBadge status={inc.severity} />
            <StatusBadge status={inc.status} />
          </div>
        }
      >
        <p className="text-sm text-slate-300">{inc.description || "No description provided."}</p>
        {inc.root_cause_summary && (
          <div className="mt-3 rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200">
            <strong>Root cause:</strong> {inc.root_cause_summary}
          </div>
        )}
      </Card>

      <Card title={`Attached Logs (${inc.logs?.length || 0})`}>
        {!inc.logs?.length ? (
          <p className="text-xs text-slate-400">No training logs attached.</p>
        ) : (
          <div className="space-y-3">
            {inc.logs.map((log) => (
              <pre
                key={log.id}
                className="overflow-x-auto rounded-lg border border-border bg-canvas p-3 font-mono text-[11px] text-slate-300"
              >
                {log.raw_content}
              </pre>
            ))}
          </div>
        )}
      </Card>

      {(investigate.isError || decide.isError) && (
        <ErrorState
          message={(investigate.error || decide.error)?.message || "Operation failed."}
        />
      )}

      {execution && (
        <ExecutionTraceView
          execution={execution}
          busy={decide.isPending}
          onApprove={(execId) => decide.mutate({ execId, approve: true })}
          onReject={(execId) => decide.mutate({ execId, approve: false })}
        />
      )}
    </div>
  );
}

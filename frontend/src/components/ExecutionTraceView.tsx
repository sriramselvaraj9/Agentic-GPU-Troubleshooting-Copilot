"use client";

import { CheckCircle2, Clock, Wrench, XCircle } from "lucide-react";

import { Card, StatusBadge } from "@/components/ui";
import type { AgentExecution } from "@/types/api";

export function ExecutionTraceView({
  execution,
  onApprove,
  onReject,
  busy = false,
}: {
  execution: AgentExecution;
  onApprove?: (executionId: string) => void;
  onReject?: (executionId: string) => void;
  busy?: boolean;
}) {
  const report = execution.final_report_json;

  return (
    <div className="space-y-4">
      <Card
        title="Execution Summary"
        subtitle={`Thread ${execution.thread_id} · ${execution.workflow_type} · ${execution.total_latency_ms.toFixed(0)} ms · ${execution.iterations}/${execution.max_iterations} steps`}
        action={<StatusBadge status={execution.status} />}
      >
        <p className="text-sm text-slate-200">{report?.summary || "No summary available."}</p>
        {report?.root_cause && (
          <div className="mt-3 rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200">
            <strong className="font-semibold">Root cause:</strong> {report.root_cause}
          </div>
        )}
        {report?.recommended_gpu && (
          <div className="mt-3 rounded-lg border border-sky-500/30 bg-sky-500/10 p-3 text-xs text-sky-200">
            <strong className="font-semibold">Recommended GPU (simulated inventory):</strong>{" "}
            {report.recommended_gpu}
          </div>
        )}
        <div className="mt-3 flex flex-wrap gap-3 text-xs text-slate-400">
          <span>Tokens: {execution.total_tokens ?? "N/A (mock)"}</span>
          <span>Latency: {execution.total_latency_ms.toFixed(1)} ms</span>
        </div>
      </Card>

      {execution.approvals && execution.approvals.length > 0 && (
        <Card
          title="Human Approval Gate"
          subtitle="Mutating or disruptive actions remain blocked until explicitly approved."
          action={
            execution.status === "awaiting_approval" && onApprove && onReject ? (
              <div className="flex gap-2">
                <button
                  disabled={busy}
                  onClick={() => onApprove(execution.id)}
                  className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-500 disabled:opacity-50"
                >
                  <CheckCircle2 className="h-3.5 w-3.5" /> Approve &amp; Execute
                </button>
                <button
                  disabled={busy}
                  onClick={() => onReject(execution.id)}
                  className="inline-flex items-center gap-1 rounded-lg bg-rose-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-rose-500 disabled:opacity-50"
                >
                  <XCircle className="h-3.5 w-3.5" /> Reject
                </button>
              </div>
            ) : undefined
          }
        >
          <div className="space-y-2">
            {execution.approvals.map((apr) => (
              <div
                key={apr.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border bg-elevated/60 p-3 text-xs"
              >
                <div>
                  <div className="font-mono font-medium text-slate-100">{apr.action_name}</div>
                  <div className="mt-1 font-mono text-[11px] text-slate-400">
                    {JSON.stringify(apr.action_params_json)}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={apr.risk_level} />
                  <StatusBadge status={apr.status} />
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

      {report?.citations && report.citations.length > 0 && (
        <Card title="Retrieved Knowledge Sources" subtitle="Grounded citations from Qdrant">
          <div className="space-y-2">
            {report.citations.map((cit, idx) => (
              <div key={`${cit.document_id}-${idx}`} className="rounded-lg border border-border bg-elevated/40 p-3 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-medium text-sky-300">
                    {cit.title} <span className="text-slate-500">({cit.filename} · chunk {cit.chunk_index})</span>
                  </span>
                  <div className="flex items-center gap-2">
                    {cit.is_sample && (
                      <span className="rounded bg-slate-700 px-1.5 py-0.5 text-[10px] text-slate-300">
                        sample doc
                      </span>
                    )}
                    <span className="font-mono text-slate-400">score {cit.score.toFixed(3)}</span>
                  </div>
                </div>
                <p className="mt-1.5 text-slate-300">{cit.snippet}</p>
              </div>
            ))}
          </div>
        </Card>
      )}

      {execution.messages && execution.messages.length > 0 && (
        <Card title="Agent Execution Trace" subtitle="Step-by-step LangGraph transitions and tool calls">
          <ol className="space-y-2">
            {execution.messages.map((msg) => (
              <li
                key={msg.id}
                className="rounded-lg border border-border bg-elevated/40 p-3 text-xs"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[10px] text-slate-300">
                      #{msg.step_order}
                    </span>
                    <span className="font-semibold text-slate-100">{msg.agent_name}</span>
                    {msg.tool_name && (
                      <span className="inline-flex items-center gap-1 rounded bg-sky-500/10 px-1.5 py-0.5 font-mono text-[10px] text-sky-300">
                        <Wrench className="h-2.5 w-2.5" />
                        {msg.tool_name}
                      </span>
                    )}
                  </div>
                  <span className="inline-flex items-center gap-1 font-mono text-[11px] text-slate-500">
                    <Clock className="h-3 w-3" /> {msg.latency_ms.toFixed(1)} ms
                  </span>
                </div>
                <p className="mt-1.5 text-slate-300">{msg.content_text}</p>
              </li>
            ))}
          </ol>
        </Card>
      )}

      {execution.history && execution.history.length > 0 && (
        <Card title="Sandbox Execution Audit History" subtitle="Allowlisted actions recorded in PostgreSQL">
          <div className="space-y-2">
            {execution.history.map((h) => (
              <div key={h.id} className="rounded-lg border border-border bg-elevated/40 p-3 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-mono font-medium text-slate-100">{h.action_name}</span>
                  <div className="flex items-center gap-2">
                    <span className="text-slate-500">{h.sandbox_mode}</span>
                    <StatusBadge status={h.status} />
                  </div>
                </div>
                {h.output_summary && <p className="mt-1 text-slate-300">{h.output_summary}</p>}
                {h.error_message && <p className="mt-1 text-rose-300">{h.error_message}</p>}
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}

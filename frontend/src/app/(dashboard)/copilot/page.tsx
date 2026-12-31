"use client";

import { useMutation } from "@tanstack/react-query";
import { FormEvent, useState } from "react";
import { Bot, Send } from "lucide-react";

import { ExecutionTraceView } from "@/components/ExecutionTraceView";
import { Card, ErrorState } from "@/components/ui";
import { apiRequest } from "@/lib/api";
import type { AgentExecution } from "@/types/api";

export default function CopilotPage() {
  const [query, setQuery] = useState("");
  const [logs, setLogs] = useState("");
  const [paramsB, setParamsB] = useState("7");
  const [precision, setPrecision] = useState("bf16");
  const [batchSize, setBatchSize] = useState("4");
  const [execution, setExecution] = useState<AgentExecution | null>(null);

  const chat = useMutation({
    mutationFn: () =>
      apiRequest<AgentExecution>("/ai/chat", {
        method: "POST",
        body: JSON.stringify({
          query,
          logs: logs.trim() || undefined,
          workload_config: {
            model_type: "llm",
            framework: "pytorch",
            model_size_params_b: Number(paramsB),
            precision,
            batch_size: Number(batchSize),
            sequence_length: 2048,
            gradient_checkpointing: false,
            num_workers: 4,
          },
        }),
      }),
    onSuccess: (data) => setExecution(data),
  });

  const decide = useMutation({
    mutationFn: ({ execId, approve }: { execId: string; approve: boolean }) =>
      apiRequest<AgentExecution>(
        `/executions/${execId}/${approve ? "approve" : "reject"}`,
        {
          method: "POST",
          body: JSON.stringify({
            comment: approve ? "Approved from AI Copilot" : "Rejected from AI Copilot",
          }),
        }
      ),
    onSuccess: (data) => setExecution(data),
  });

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (!query.trim()) return;
    chat.mutate();
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="flex items-center gap-2 text-xl font-semibold text-slate-100">
          <Bot className="h-5 w-5 text-sky-400" /> AI Copilot
        </h1>
        <p className="text-xs text-slate-400">
          Runs the full LangGraph multi-agent workflow with deterministic tools, Qdrant citations, and approval gates.
        </p>
      </div>

      <Card title="Ask GPU Copilot">
        <form onSubmit={onSubmit} className="space-y-4">
          <textarea
            required
            rows={2}
            placeholder="e.g. Why did my 7B PyTorch job hit CUDA out of memory and which GPU fits it?"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            className="w-full rounded-lg border border-border bg-canvas px-3 py-2 text-sm text-slate-100 outline-none focus:border-sky-500"
          />

          <div className="grid gap-3 sm:grid-cols-3">
            <label className="text-xs text-slate-400">
              Model Size (B params)
              <input
                type="number"
                step="0.1"
                min="0.01"
                value={paramsB}
                onChange={(e) => setParamsB(e.target.value)}
                className="mt-1 w-full rounded-lg border border-border bg-canvas px-3 py-1.5 text-sm text-slate-100"
              />
            </label>
            <label className="text-xs text-slate-400">
              Precision
              <select
                value={precision}
                onChange={(e) => setPrecision(e.target.value)}
                className="mt-1 w-full rounded-lg border border-border bg-canvas px-3 py-1.5 text-sm text-slate-100"
              >
                <option value="bf16">bf16</option>
                <option value="fp16">fp16</option>
                <option value="fp32">fp32</option>
                <option value="int8">int8</option>
              </select>
            </label>
            <label className="text-xs text-slate-400">
              Batch Size
              <input
                type="number"
                min="1"
                value={batchSize}
                onChange={(e) => setBatchSize(e.target.value)}
                className="mt-1 w-full rounded-lg border border-border bg-canvas px-3 py-1.5 text-sm text-slate-100"
              />
            </label>
          </div>

          <textarea
            rows={4}
            placeholder="Optional: paste training log snippet for Failure Investigation Agent..."
            value={logs}
            onChange={(e) => setLogs(e.target.value)}
            className="w-full rounded-lg border border-border bg-canvas px-3 py-2 font-mono text-xs text-slate-200 outline-none focus:border-sky-500"
          />

          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => {
                  setQuery("Diagnose CUDA out of memory failure and recommend recovery");
                  setLogs("torch.OutOfMemoryError: CUDA out of memory. Tried to allocate 2.40 GiB.");
                }}
                className="rounded border border-border px-2 py-1 text-[11px] text-slate-400 hover:bg-elevated"
              >
                Sample: CUDA OOM
              </button>
              <button
                type="button"
                onClick={() => {
                  setQuery("Why is GPU utilization low during training?");
                  setLogs("step=10 data_time=1.84s compute_time=0.19s gpu_util=18% cpu_util=92%");
                }}
                className="rounded border border-border px-2 py-1 text-[11px] text-slate-400 hover:bg-elevated"
              >
                Sample: Low Util
              </button>
              <button
                type="button"
                onClick={() => {
                  setQuery("Fix missing dependency error in training container");
                  setLogs("ModuleNotFoundError: No module named 'flash_attn'");
                }}
                className="rounded border border-border px-2 py-1 text-[11px] text-slate-400 hover:bg-elevated"
              >
                Sample: Missing Dep
              </button>
            </div>
            <button
              type="submit"
              disabled={chat.isPending}
              className="inline-flex items-center gap-1.5 rounded-lg bg-sky-500 px-4 py-2 text-xs font-medium text-slate-950 hover:bg-sky-400 disabled:opacity-50"
            >
              <Send className="h-3.5 w-3.5" />
              {chat.isPending ? "Running Agents..." : "Run Copilot"}
            </button>
          </div>
        </form>
      </Card>

      {(chat.isError || decide.isError) && (
        <ErrorState message={(chat.error || decide.error)?.message || "Request failed."} />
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

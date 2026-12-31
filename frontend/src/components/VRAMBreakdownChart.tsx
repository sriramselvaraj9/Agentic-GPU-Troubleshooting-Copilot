"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import type { VRAMEstimate } from "@/types/api";

export function VRAMBreakdownChart({ estimate }: { estimate: VRAMEstimate }) {
  const data = [
    { name: "Weights", gb: estimate.weights_gb },
    { name: "Gradients", gb: estimate.gradients_gb },
    { name: "Optimizer", gb: estimate.optimizer_gb },
    { name: "Activations", gb: estimate.activations_gb },
    { name: "CUDA Ovhd", gb: estimate.cuda_overhead_gb },
    { name: "Safety Mgn", gb: estimate.safety_margin_gb },
  ];

  return (
    <div className="h-64 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 10, right: 16, left: 0, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#222f46" />
          <XAxis dataKey="name" tick={{ fill: "#94a3b8", fontSize: 12 }} />
          <YAxis tick={{ fill: "#94a3b8", fontSize: 12 }} unit="G" />
          <Tooltip
            contentStyle={{
              backgroundColor: "#0f1623",
              border: "1px solid #222f46",
              borderRadius: "8px",
              color: "#e2e8f0",
            }}
          />
          <Bar dataKey="gb" fill="#38bdf8" radius={[6, 6, 0, 0]} name="GiB" />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

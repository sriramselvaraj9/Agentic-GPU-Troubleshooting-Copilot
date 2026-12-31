import type { Metadata } from "next";

import { Providers } from "@/components/Providers";
import "./globals.css";

export const metadata: Metadata = {
  title: "GPU Copilot — Agentic Infrastructure Intelligence",
  description:
    "Monitor, diagnose, and optimize GPU ML workloads with multi-agent LangGraph workflows.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-canvas text-slate-100 antialiased">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}

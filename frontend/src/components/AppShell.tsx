"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  BookOpen,
  Bot,
  CheckCircle2,
  Cpu,
  History,
  LayoutDashboard,
  LogOut,
  Menu,
  Settings,
  Sparkles,
  Wrench,
  X,
} from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { SimulatedBanner } from "@/components/ui";
import { apiRequest, clearAuthSession, getAccessToken, getRefreshToken, getStoredUser } from "@/lib/api";
import type { User } from "@/types/api";

const NAV_ITEMS = [
  { href: "/", label: "Dashboard", icon: LayoutDashboard },
  { href: "/gpus", label: "GPU Monitoring", icon: Activity },
  { href: "/workloads", label: "Workloads", icon: Cpu },
  { href: "/incidents", label: "Incidents", icon: AlertTriangle },
  { href: "/copilot", label: "AI Copilot", icon: Bot },
  { href: "/recommend", label: "GPU Sizing", icon: Sparkles },
  { href: "/knowledge", label: "Knowledge Base", icon: BookOpen },
  { href: "/executions", label: "Agent History", icon: History },
  { href: "/approvals", label: "Approvals", icon: CheckCircle2 },
  { href: "/settings", label: "Settings", icon: Settings },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  useEffect(() => {
    const token = getAccessToken();
    if (!token) {
      router.replace("/login");
      return;
    }
    setUser(getStoredUser<User>());
    setReady(true);
    apiRequest<User>("/auth/me")
      .then((u) => setUser(u))
      .catch(() => {
        clearAuthSession();
        router.replace("/login");
      });
  }, [router]);

  async function handleLogout() {
    const refresh = getRefreshToken();
    if (refresh) {
      await apiRequest("/auth/logout", {
        method: "POST",
        body: JSON.stringify({ refresh_token: refresh }),
      }).catch(() => undefined);
    }
    clearAuthSession();
    router.replace("/login");
  }

  if (!ready) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-canvas text-sm text-slate-400">
        Checking session...
      </div>
    );
  }

  const sidebarContent = (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-2.5 border-b border-border px-5 py-4">
        <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-sky-500/20 text-sky-400">
          <Wrench className="h-4 w-4" />
        </div>
        <div>
          <div className="text-sm font-semibold text-slate-100">GPU Copilot</div>
          <div className="text-[11px] text-slate-500">Infra Intelligence</div>
        </div>
      </div>

      <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
        {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
          const active = href === "/" ? pathname === "/" : pathname.startsWith(href);
          return (
            <Link
              key={href}
              href={href}
              onClick={() => setMobileOpen(false)}
              className={`flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm transition ${
                active
                  ? "bg-sky-500/15 font-medium text-sky-300"
                  : "text-slate-400 hover:bg-elevated hover:text-slate-200"
              }`}
            >
              <Icon className="h-4 w-4" />
              {label}
            </Link>
          );
        })}
      </nav>

      <div className="border-t border-border p-4">
        {user && (
          <div className="mb-3">
            <div className="truncate text-xs font-medium text-slate-200">{user.full_name}</div>
            <div className="truncate text-[11px] text-slate-500">
              {user.email} · <span className="uppercase text-sky-400">{user.role}</span>
            </div>
          </div>
        )}
        <button
          onClick={handleLogout}
          className="flex w-full items-center justify-center gap-2 rounded-lg border border-border px-3 py-1.5 text-xs text-slate-300 transition hover:bg-elevated"
        >
          <LogOut className="h-3.5 w-3.5" />
          Sign out
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-canvas">
      <aside className="hidden w-60 shrink-0 border-r border-border bg-surface lg:block">
        {sidebarContent}
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="w-60 border-r border-border bg-surface">{sidebarContent}</div>
          <button
            aria-label="Close navigation"
            className="flex-1 bg-black/60"
            onClick={() => setMobileOpen(false)}
          />
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between border-b border-border bg-surface/80 px-4 py-3 backdrop-blur sm:px-6">
          <div className="flex items-center gap-3">
            <button
              aria-label="Toggle navigation"
              className="rounded-lg border border-border p-1.5 text-slate-300 lg:hidden"
              onClick={() => setMobileOpen((v) => !v)}
            >
              {mobileOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
            </button>
            <span className="text-sm font-medium text-slate-200">
              Agentic GPU Workload Reliability &amp; Optimization
            </span>
          </div>
          <SimulatedBanner isSimulated={true} />
        </header>

        <main className="flex-1 p-4 sm:p-6">{children}</main>
      </div>
    </div>
  );
}

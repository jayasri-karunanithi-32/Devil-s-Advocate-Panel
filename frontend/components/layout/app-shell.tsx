"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  LayoutDashboard,
  LogOut,
  Menu,
  PlusCircle,
  X,
} from "lucide-react";
import { BrandLogo } from "@/components/layout/brand-logo";
import { Button } from "@/components/ui/button";
import { createClient } from "@/lib/supabase/client";
import { panelApi } from "@/services/api/panel";
import { cn } from "@/lib/utils";

const APP_NAV = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/pitch/new", label: "New Pitch", icon: PlusCircle },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [userEmail, setUserEmail] = useState<string | null>(null);
  const [backendStatus, setBackendStatus] = useState<
    "checking" | "online" | "offline"
  >("checking");

  useEffect(() => {
    let active = true;

    panelApi
      .checkHealth()
      .then((res) => {
        if (active) {
          setBackendStatus(res.status === "healthy" ? "online" : "offline");
        }
      })
      .catch(() => {
        if (active) setBackendStatus("offline");
      });

    const supabase = createClient();
    let subscription: { unsubscribe: () => void } | null = null;
    if (supabase) {
      supabase.auth.getUser().then(({ data }) => {
        if (active) {
          setUserEmail(data.user?.email ?? null);
        }
      });

      const { data } = supabase.auth.onAuthStateChange((event, session) => {
        if (!active) return;
        setUserEmail(session?.user?.email ?? null);
        if (event === "SIGNED_OUT") {
          router.push("/login");
          router.refresh();
        }
      });
      subscription = data.subscription;
    }

    return () => {
      active = false;
      subscription?.unsubscribe();
    };
  }, [router]);

  async function handleSignOut() {
    const supabase = createClient();
    if (supabase) {
      await supabase.auth.signOut();
    }
    router.push("/login");
    router.refresh();
  }

  return (
    <div className="flex min-h-screen flex-col bg-background text-primary">
      <header className="sticky top-0 z-40 border-b border-border bg-surface/95 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <div className="flex items-center gap-8">
            <BrandLogo href="/dashboard" />
            <nav
              aria-label="Workspace navigation"
              className="hidden items-center gap-1 md:flex"
            >
              {APP_NAV.map((item) => {
                const Icon = item.icon;
                const isActive =
                  pathname === item.href ||
                  (item.href !== "/dashboard" && pathname.startsWith(item.href));
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={cn(
                      "inline-flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium transition-colors",
                      isActive
                        ? "bg-card text-gold"
                        : "text-secondary hover:bg-card/60 hover:text-primary"
                    )}
                  >
                    <Icon className="h-4 w-4" />
                    {item.label}
                  </Link>
                );
              })}
            </nav>
          </div>

          <div className="hidden items-center gap-4 md:flex">
            <div
              className="inline-flex items-center gap-2 rounded-full border border-border bg-card px-3 py-1 text-xs"
              title="FastAPI Backend Status"
            >
              <span
                className={cn(
                  "h-2 w-2 rounded-full",
                  backendStatus === "online"
                    ? "bg-success"
                    : backendStatus === "offline"
                      ? "bg-error"
                      : "bg-warning animate-pulse"
                )}
              />
              <span className="text-secondary">
                API:{" "}
                <span className="text-primary font-medium capitalize">
                  {backendStatus}
                </span>
              </span>
            </div>

            {userEmail && (
              <span className="text-xs text-muted max-w-[180px] truncate">
                {userEmail}
              </span>
            )}

            <Button
              variant="ghost"
              size="sm"
              onClick={handleSignOut}
              title="Sign out"
            >
              <LogOut className="h-4 w-4" />
              <span className="sr-only sm:not-sr-only">Sign Out</span>
            </Button>
          </div>

          <button
            type="button"
            onClick={() => setMobileOpen((prev) => !prev)}
            className="inline-flex h-10 w-10 items-center justify-center rounded-lg border border-border bg-card text-secondary hover:text-primary md:hidden"
            aria-label="Toggle workspace menu"
          >
            {mobileOpen ? (
              <X className="h-5 w-5" />
            ) : (
              <Menu className="h-5 w-5" />
            )}
          </button>
        </div>

        {mobileOpen && (
          <div className="border-t border-border bg-surface px-4 py-4 md:hidden space-y-3">
            {APP_NAV.map((item) => {
              const Icon = item.icon;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  onClick={() => setMobileOpen(false)}
                  className="flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium text-secondary hover:bg-card hover:text-primary"
                >
                  <Icon className="h-4 w-4" />
                  {item.label}
                </Link>
              );
            })}
            <div className="flex items-center justify-between border-t border-border pt-3">
              <span className="text-xs text-secondary">
                API: <strong className="text-primary">{backendStatus}</strong>
              </span>
              <Button variant="ghost" size="sm" onClick={handleSignOut}>
                <LogOut className="h-4 w-4" />
                Sign Out
              </Button>
            </div>
          </div>
        )}
      </header>

      <main className="flex-1">{children}</main>
    </div>
  );
}

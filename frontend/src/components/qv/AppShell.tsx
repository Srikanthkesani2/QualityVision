import { Link, Outlet, useLocation, useNavigate } from "@tanstack/react-router";
import { motion, MotionConfig } from "motion/react";
import { ChevronsLeft, Command as CmdIcon, Cpu, Menu } from "lucide-react";
import { useEffect, useState } from "react";
import { NAV } from "./nav";
import { Logo } from "./Logo";
import { useHealth } from "@/lib/queries";
import { setPrefs, usePrefs } from "@/lib/prefs";
import { cn } from "@/lib/utils";
import { Sheet, SheetContent, SheetTitle } from "@/components/ui/sheet";
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip";
import { CommandDialog, CommandEmpty, CommandGroup, CommandInput, CommandItem, CommandList } from "@/components/ui/command";

function NavList({ collapsed, onNav }: { collapsed: boolean; onNav?: () => void }) {
  const { pathname } = useLocation();
  return (
    <nav aria-label="Main" className="flex flex-col gap-0.5">
      {NAV.map((n, i) => {
        const active = n.to === "/" ? pathname === "/" : pathname.startsWith(n.to);
        const link = (
          <Link
            to={n.to}
            onClick={onNav}
            className={cn(
              "group relative flex items-center gap-3 px-3 py-2.5 text-sm text-muted-foreground transition-colors hover:bg-sidebar-accent hover:text-foreground",
              active && "bg-sidebar-accent text-foreground",
            )}
          >
            {active && <motion.span layoutId="nav-active" className="absolute inset-y-0 left-0 w-0.5 bg-primary" />}
            <n.icon className={cn("h-4 w-4 shrink-0", active && "text-primary")} aria-hidden />
            {!collapsed && <span className="truncate">{n.label}</span>}
            {!collapsed && <span className="ml-auto font-mono text-[0.6rem] opacity-40">0{i + 1}</span>}
          </Link>
        );
        return collapsed ? (
          <Tooltip key={n.to}>
            <TooltipTrigger asChild>{link}</TooltipTrigger>
            <TooltipContent side="right">{n.label}</TooltipContent>
          </Tooltip>
        ) : (
          <div key={n.to}>{link}</div>
        );
      })}
    </nav>
  );
}

function HealthPill() {
  const h = useHealth();
  const ok = h.isSuccess && String(h.data?.status ?? "").toLowerCase() !== "error";
  const label = h.isPending ? "Checking" : ok ? "Backend online" : "Backend offline";
  return (
    <Link to="/settings" className="flex items-center gap-2 border border-border px-2.5 py-1 font-mono text-[0.66rem] uppercase tracking-wider" aria-live="polite">
      <span className={cn("h-1.5 w-1.5 rounded-full", h.isPending ? "bg-muted-foreground" : ok ? "bg-primary shadow-[0_0_8px_var(--lime)]" : "bg-signal")} />
      <span className="hidden sm:inline">{label}</span>
    </Link>
  );
}

export function AppShell() {
  const prefs = usePrefs();
  const collapsed = prefs.sidebarCollapsed;
  const [mobile, setMobile] = useState(false);
  const [cmd, setCmd] = useState(false);
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const current = NAV.find((n) => (n.to === "/" ? pathname === "/" : pathname.startsWith(n.to)));

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setCmd((v) => !v);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  return (
    <MotionConfig reducedMotion={prefs.reduceMotion ? "always" : "user"}>
      <TooltipProvider delayDuration={200}>
        <div className={cn("flex min-h-screen", prefs.reduceMotion && "reduce-motion")}>
          <motion.aside
            animate={{ width: collapsed ? 64 : 248 }}
            transition={{ duration: 0.25, ease: "easeOut" }}
            className="no-print sticky top-0 hidden h-screen shrink-0 flex-col border-r border-sidebar-border bg-sidebar md:flex"
          >
            <div className="flex h-16 items-center border-b border-sidebar-border px-4">
              <Link to="/" aria-label="QualityVision home">
                <Logo compact={collapsed} />
              </Link>
            </div>
            <div className="flex-1 overflow-y-auto py-3">
              <NavList collapsed={collapsed} />
            </div>
            <div className="border-t border-sidebar-border p-3">
              {!collapsed && (
                <div className="mb-3 flex items-center gap-2 px-1 font-mono text-[0.62rem] uppercase tracking-wider text-muted-foreground">
                  <Cpu className="h-3 w-3 text-cyan" aria-hidden /> Local execution · CPU
                </div>
              )}
              <button
                onClick={() => setPrefs({ sidebarCollapsed: !collapsed })}
                className="flex w-full items-center justify-center gap-2 border border-border py-1.5 text-xs text-muted-foreground hover:text-foreground"
                aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
              >
                <ChevronsLeft className={cn("h-3.5 w-3.5 transition-transform", collapsed && "rotate-180")} />
                {!collapsed && "Collapse"}
              </button>
            </div>
          </motion.aside>

          <Sheet open={mobile} onOpenChange={setMobile}>
            <SheetContent side="left" className="w-72 border-sidebar-border bg-sidebar p-0">
              <SheetTitle className="flex h-16 items-center border-b border-border px-4">
                <Logo />
              </SheetTitle>
              <div className="py-3">
                <NavList collapsed={false} onNav={() => setMobile(false)} />
              </div>
            </SheetContent>
          </Sheet>

          <div className="flex min-w-0 flex-1 flex-col">
            <header className="no-print sticky top-0 z-30 flex h-16 items-center gap-3 border-b border-border bg-background/85 px-4 backdrop-blur md:px-8">
              <button className="md:hidden" onClick={() => setMobile(true)} aria-label="Open navigation">
                <Menu className="h-5 w-5" />
              </button>
              <nav aria-label="Breadcrumb" className="flex min-w-0 items-center gap-2 font-mono text-xs text-muted-foreground">
                <Link to="/" className="hover:text-foreground">QV</Link>
                <span>/</span>
                <span className="truncate text-foreground">{current?.label ?? "Page"}</span>
              </nav>
              <div className="ml-auto flex items-center gap-2">
                <span className="hidden items-center gap-1.5 border border-border px-2.5 py-1 font-mono text-[0.66rem] uppercase tracking-wider text-muted-foreground lg:flex">
                  <Cpu className="h-3 w-3 text-cyan" aria-hidden /> Local
                </span>
                <HealthPill />
                <button
                  onClick={() => setCmd(true)}
                  className="flex items-center gap-2 border border-border px-2.5 py-1 font-mono text-[0.66rem] uppercase tracking-wider text-muted-foreground hover:text-foreground"
                  aria-label="Open command palette"
                >
                  <CmdIcon className="h-3 w-3" /> <span className="hidden sm:inline">Ctrl K</span>
                </button>
              </div>
            </header>
            <motion.main
              key={pathname}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.3 }}
              className="print-area flex-1 px-4 py-8 md:px-8"
            >
              <Outlet />
            </motion.main>
          </div>
        </div>

        <CommandDialog open={cmd} onOpenChange={setCmd}>
          <CommandInput placeholder="Jump to a page or action…" />
          <CommandList>
            <CommandEmpty>No match.</CommandEmpty>
            <CommandGroup heading="Navigate">
              {NAV.map((n) => (
                <CommandItem
                  key={n.to}
                  value={n.label}
                  onSelect={() => {
                    setCmd(false);
                    navigate({ to: n.to });
                  }}
                >
                  <n.icon className="h-4 w-4" /> {n.label}
                </CommandItem>
              ))}
            </CommandGroup>
            <CommandGroup heading="Actions">
              <CommandItem value="Start inspection" onSelect={() => (setCmd(false), navigate({ to: "/inspect" }))}>Start inspection</CommandItem>
              <CommandItem value="Register batch" onSelect={() => (setCmd(false), navigate({ to: "/batches", search: { new: 1 } }))}>Register batch</CommandItem>
              <CommandItem value="Register supplier" onSelect={() => (setCmd(false), navigate({ to: "/suppliers", search: { new: 1 } }))}>Register supplier</CommandItem>
              <CommandItem value="Toggle sidebar" onSelect={() => (setCmd(false), setPrefs({ sidebarCollapsed: !collapsed }))}>Toggle sidebar</CommandItem>
            </CommandGroup>
          </CommandList>
        </CommandDialog>
      </TooltipProvider>
    </MotionConfig>
  );
}

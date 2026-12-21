import { clsx } from "clsx";
import {
  Bell,
  ChevronDown,
  FilePen,
  CircleHelp,
  FileText,
  LayoutDashboard,
  LayoutTemplate,
  LogOut,
  Menu,
  Network,
  Settings,
  ShieldCheck,
  Sparkles,
  SquareCheckBig,
  User,
  X,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { Button, Logo, useToast } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";

const NAV: { to: string; label: string; icon: typeof User; end?: boolean }[] = [
  { to: "/app", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/app/profile", label: "My Career Profile", icon: User },
  { to: "/app/resumes", label: "My Resumes", icon: FileText },
  { to: "/app/job-match", label: "Job Match Studio", icon: Network },
  { to: "/app/cover-letters", label: "Cover Letters", icon: FilePen },
  { to: "/app/applications", label: "Application Tracker", icon: SquareCheckBig },
  { to: "/app/templates", label: "Templates", icon: LayoutTemplate },
  { to: "/app/settings", label: "Settings", icon: Settings },
];

function initials(name: string, email: string) {
  const src = name.trim() || email;
  return src
    .split(/[\s@.]+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0]!.toUpperCase())
    .join("");
}

function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  const toast = useToast();
  const { me } = useAuth();
  const nav = me?.user.role === "admin" ? [...NAV, { to: "/app/admin", label: "Admin Console", icon: ShieldCheck, end: false }] : NAV;
  return (
    <div className="flex h-full flex-col">
      <div className="px-5 pb-6 pt-5">
        <Logo />
      </div>
      <nav className="flex-1 space-y-1 px-3" aria-label="Main">
        {nav.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            onClick={onNavigate}
            className={({ isActive }) =>
              clsx(
                "flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors",
                isActive ? "bg-brand-50 text-brand-700" : "text-slate-600 hover:bg-slate-50 hover:text-ink",
              )
            }
          >
            <Icon className="h-[18px] w-[18px]" aria-hidden />
            {label}
          </NavLink>
        ))}
      </nav>
      <div className="m-3 rounded-xl border border-brand-100 bg-gradient-to-b from-brand-50 to-white p-4">
        <Sparkles className="h-5 w-5 text-brand-600" aria-hidden />
        <p className="mt-2 text-sm font-semibold leading-snug text-ink">Unlock more with Roleprint Pro</p>
        <p className="mt-1 text-xs text-muted">Unlimited versions, AI-assisted writing and more.</p>
        <Button size="sm" className="mt-3" onClick={() => toast("Plans are coming soon — every core feature is free today.", "info")}>
          Upgrade Plan
        </Button>
      </div>
    </div>
  );
}

function UserMenu() {
  const { me, setMe } = useAuth();
  const navigate = useNavigate();
  const toast = useToast();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const onClick = (e: MouseEvent) => ref.current && !ref.current.contains(e.target as Node) && setOpen(false);
    document.addEventListener("mousedown", onClick);
    return () => document.removeEventListener("mousedown", onClick);
  }, []);
  if (!me) return null;
  const logout = async () => {
    try {
      await api.post("/auth/logout");
    } finally {
      setMe(null);
      navigate("/login");
      toast("Signed out", "info");
    }
  };
  return (
    <div className="relative" ref={ref}>
      <button
        className="flex items-center gap-2 rounded-lg px-2 py-1.5 hover:bg-slate-50"
        onClick={() => setOpen((o) => !o)}
        aria-haspopup="menu"
        aria-expanded={open}
      >
        <span className="flex h-8 w-8 items-center justify-center rounded-full bg-gradient-to-br from-brand-500 to-brand-700 text-xs font-semibold text-white">
          {initials(me.user.full_name, me.user.email)}
        </span>
        <span className="hidden text-sm font-medium sm:block">{me.user.full_name || me.user.email}</span>
        <ChevronDown className="h-4 w-4 text-muted" aria-hidden />
      </button>
      {open && (
        <div role="menu" className="absolute right-0 z-40 mt-2 w-56 rounded-xl border border-line bg-white p-1.5 shadow-lg">
          <div className="border-b border-line px-3 pb-2 pt-1">
            <p className="truncate text-sm font-medium">{me.user.full_name || "Your account"}</p>
            <p className="truncate text-xs text-muted">{me.user.email}</p>
          </div>
          <NavLink role="menuitem" to="/app/settings" onClick={() => setOpen(false)} className="mt-1 flex items-center gap-2 rounded-lg px-3 py-2 text-sm hover:bg-slate-50">
            <Settings className="h-4 w-4" /> Settings
          </NavLink>
          <NavLink role="menuitem" to="/help" onClick={() => setOpen(false)} className="flex items-center gap-2 rounded-lg px-3 py-2 text-sm hover:bg-slate-50">
            <CircleHelp className="h-4 w-4" /> Help
          </NavLink>
          <button role="menuitem" onClick={logout} className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-sm text-red-600 hover:bg-red-50">
            <LogOut className="h-4 w-4" /> Sign out
          </button>
        </div>
      )}
    </div>
  );
}

export function AppShell() {
  const [drawer, setDrawer] = useState(false);
  const { me } = useAuth();
  const location = useLocation();
  const fullBleed = /^\/app\/resumes\/[^/]+$/.test(location.pathname);

  return (
    <div className="flex min-h-screen">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-white focus:px-3 focus:py-2">
        Skip to content
      </a>
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 border-r border-line bg-white lg:block">
        <Sidebar />
      </aside>
      {drawer && (
        <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal="true" aria-label="Navigation">
          <div className="absolute inset-0 bg-slate-900/40" onClick={() => setDrawer(false)} />
          <aside className="absolute inset-y-0 left-0 w-72 bg-white shadow-xl">
            <button className="absolute right-3 top-4 rounded-md p-1 text-muted" onClick={() => setDrawer(false)} aria-label="Close menu">
              <X className="h-5 w-5" />
            </button>
            <Sidebar onNavigate={() => setDrawer(false)} />
          </aside>
        </div>
      )}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-line bg-white/90 px-4 backdrop-blur sm:px-6">
          <button className="rounded-md p-2 text-slate-600 lg:hidden" onClick={() => setDrawer(true)} aria-label="Open menu">
            <Menu className="h-5 w-5" />
          </button>
          <div className="flex-1">
            {me && !me.user.email_verified && (
              <p className="hidden text-xs text-amber-700 md:block">
                Please verify your email address — check your inbox for the link.
              </p>
            )}
          </div>
          <div className="flex items-center gap-2">
            <button className="relative rounded-lg p-2 text-slate-500 hover:bg-slate-50" aria-label="Notifications (none)">
              <Bell className="h-5 w-5" />
            </button>
            <UserMenu />
          </div>
        </header>
        <main id="main" className={clsx("flex-1", fullBleed ? "" : "mx-auto w-full max-w-7xl px-4 py-6 sm:px-6 lg:px-8")}>
          <Outlet />
        </main>
      </div>
    </div>
  );
}

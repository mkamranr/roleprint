import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Briefcase, CloudUpload, FilePlus2, FileText, Fingerprint, MoreVertical } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Badge, Button, Card, EmptyState, PageLoader, ProgressRing } from "@/components/ui";
import { CreateResumeModal } from "@/features/resumes/CreateResumeModal";
import { api } from "@/lib/api";
import { greeting, shortDate, timeAgo } from "@/lib/format";
import { APPLICATION_STATUS, countryName } from "@/lib/reference";
import type { Dashboard } from "@/lib/types";

function QuickAction({ icon, label, onClick, tint }: { icon: ReactNode; label: string; onClick: () => void; tint: string }) {
  return (
    <button
      onClick={onClick}
      className="group flex flex-col items-center gap-3 rounded-xl border border-line bg-white px-3 py-5 text-center transition hover:-translate-y-0.5 hover:border-brand-200 hover:shadow-sm"
    >
      <span className={`flex h-12 w-12 items-center justify-center rounded-xl ${tint}`}>{icon}</span>
      <span className="text-sm font-semibold leading-tight text-ink">{label}</span>
      <ArrowRight className="h-4 w-4 text-slate-300 transition group-hover:translate-x-0.5 group-hover:text-brand-600" aria-hidden />
    </button>
  );
}

export function DashboardPage() {
  const navigate = useNavigate();
  const [creating, setCreating] = useState(false);
  const { data, isLoading } = useQuery({ queryKey: ["dashboard"], queryFn: () => api.get<Dashboard>("/dashboard") });
  if (isLoading || !data) return <PageLoader />;
  const score = data.completeness.score;
  const nextHint = data.completeness.checks.find((c) => !c.done)?.hint;

  return (
    <div className="space-y-6">
      <section className="relative overflow-hidden rounded-2xl">
        <div className="relative z-10 py-2">
          <h1 className="text-3xl font-bold tracking-tight text-ink">
            {greeting()}{data.greeting_name ? `, ${data.greeting_name}` : ""} <span aria-hidden>👋</span>
          </h1>
          <p className="mt-1 text-muted">Let's build your next opportunity together.</p>
        </div>
        <svg className="pointer-events-none absolute -right-10 -top-6 hidden h-32 w-[520px] md:block" viewBox="0 0 520 130" aria-hidden>
          <defs>
            <linearGradient id="wave" x1="0" x2="1">
              <stop offset="0" stopColor="#dbe8fe" stopOpacity="0" />
              <stop offset="1" stopColor="#bfd5fe" />
            </linearGradient>
          </defs>
          <path d="M0 90 C120 40 220 120 340 70 S480 20 520 40 V0 H0Z" fill="url(#wave)" opacity=".7" />
          <path d="M0 110 C140 60 240 130 360 90 S500 50 520 60" stroke="#93c5fd" strokeWidth="1.5" fill="none" opacity=".6" />
        </svg>
      </section>

      <div className="grid gap-6 lg:grid-cols-5 [&>*]:min-w-0">
        <Card className="p-6 lg:col-span-2">
          <h2 className="font-semibold">Profile Completeness</h2>
          <div className="mt-4 flex items-center gap-6">
            <ProgressRing value={score} label={`Profile ${score}% complete`} />
            <div>
              <p className="font-semibold text-ink">{score >= 80 ? "Great progress!" : score >= 40 ? "Good start!" : "Let's get started"}</p>
              <p className="mt-1 text-sm text-muted">{nextHint ?? "Your profile is complete and ready to reuse."}</p>
              <Button variant="soft" size="sm" className="mt-3" onClick={() => navigate("/app/profile")}>
                Update Profile
              </Button>
            </div>
          </div>
        </Card>

        <div className="lg:col-span-3">
          <h2 className="mb-3 font-semibold">Quick Actions</h2>
          <div className="grid grid-cols-3 gap-3">
            <QuickAction label="Create Resume" tint="bg-brand-50 text-brand-600" icon={<FilePlus2 className="h-6 w-6" />} onClick={() => setCreating(true)} />
            <QuickAction label="Import Resume" tint="bg-violet-50 text-violet-600" icon={<CloudUpload className="h-6 w-6" />} onClick={() => navigate("/app/import")} />
            <QuickAction label="Match a Job" tint="bg-emerald-50 text-emerald-600" icon={<Briefcase className="h-6 w-6" />} onClick={() => navigate("/app/job-match")} />
          </div>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-2 [&>*]:min-w-0">
        <Card className="p-5">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="font-semibold">Recent Resume Versions</h2>
            <Link to="/app/resumes" className="inline-flex items-center gap-1 text-sm font-medium text-brand-700 hover:underline">
              View all <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
          {data.recent_resumes.length === 0 ? (
            <EmptyState
              icon={<FileText className="h-7 w-7" />}
              title="No resumes yet"
              body="Create your first resume from your Career DNA."
              action={<Button size="sm" onClick={() => setCreating(true)}>Create resume</Button>}
            />
          ) : (
            <ul className="divide-y divide-line">
              {data.recent_resumes.map((r) => (
                <li key={r.id}>
                  <Link to={`/app/resumes/${r.id}`} className="flex items-center gap-3 rounded-lg px-1 py-3 hover:bg-slate-50">
                    <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-brand-600">
                      <FileText className="h-[18px] w-[18px]" />
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-semibold">{r.title}</span>
                      <span className="block truncate text-xs text-muted">
                        {r.target_country ? `Tailored for ${countryName(r.target_country)}` : r.target_role || "General purpose"}
                      </span>
                    </span>
                    <span className="text-xs text-muted">{shortDate(r.updated_at)}</span>
                    <MoreVertical className="h-4 w-4 text-slate-300" aria-hidden />
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card className="p-5">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="font-semibold">Active Applications</h2>
            <Link to="/app/applications" className="inline-flex items-center gap-1 text-sm font-medium text-brand-700 hover:underline">
              View all <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
          {data.active_applications.length === 0 ? (
            <EmptyState
              icon={<Briefcase className="h-7 w-7" />}
              title="No active applications"
              body="Track where you've applied and which resume you used."
              action={<Button size="sm" variant="secondary" onClick={() => navigate("/app/applications")}>Add application</Button>}
            />
          ) : (
            <ul className="divide-y divide-line">
              {data.active_applications.map((a) => {
                const st = APPLICATION_STATUS[a.status] ?? APPLICATION_STATUS.planned;
                return (
                  <li key={a.id} className="flex items-center gap-3 px-1 py-3">
                    <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-slate-100 text-slate-500">
                      <Briefcase className="h-[18px] w-[18px]" />
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-semibold">{a.role}</span>
                      <span className="block truncate text-xs text-muted">{a.company}</span>
                    </span>
                    <Badge tone={st.tone}>{st.label}</Badge>
                    <span className="w-20 text-right text-xs text-muted">{timeAgo(a.updated_at)}</span>
                  </li>
                );
              })}
            </ul>
          )}
        </Card>
      </div>

      <Card className="flex flex-wrap items-center gap-4 p-5">
        <span className="flex h-12 w-12 items-center justify-center rounded-full bg-gradient-to-br from-brand-100 to-violet-100 text-brand-700">
          <Fingerprint className="h-6 w-6" />
        </span>
        <div className="min-w-0 flex-1">
          <p className="font-semibold">Career DNA</p>
          <p className="text-sm text-muted">
            Your professional identity, ready to use across all applications — {data.counts.experiences} roles, {data.counts.skills} skills.
          </p>
        </div>
        <Button variant="secondary" onClick={() => navigate("/app/profile")}>
          View Profile <ArrowRight className="h-4 w-4" />
        </Button>
      </Card>

      <CreateResumeModal open={creating} onClose={() => setCreating(false)} />
    </div>
  );
}

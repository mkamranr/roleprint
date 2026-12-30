import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import clsx from "clsx";
import {
  AlertTriangle, CheckCircle2, ChevronDown, CircleSlash, ExternalLink, FileSearch, History, Info, RefreshCw, Sparkles, Trash2, Wand2,
} from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import {
  Alert, Badge, Button, Card, EmptyState, InputField, PageHeader, PageLoader, ProgressRing, SelectField, TextareaField, useToast,
} from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { shortDate } from "@/lib/format";
import { COUNTRIES, countryFlag } from "@/lib/reference";
import type { JobAnalysis, JobAnalysisSummary, MatchRequirement, MatchStatus } from "@/lib/types";
import { GapQuestions } from "./GapQuestions";

const STATUS: Record<MatchStatus, { label: string; tone: string; icon: ReactNode; color: string }> = {
  supported: { label: "Supported", tone: "green", icon: <CheckCircle2 className="h-4 w-4" aria-hidden />, color: "text-emerald-700" },
  partial: { label: "Partial", tone: "amber", icon: <AlertTriangle className="h-4 w-4" aria-hidden />, color: "text-amber-700" },
  gap: { label: "Gaps", tone: "red", icon: <CircleSlash className="h-4 w-4" aria-hidden />, color: "text-red-700" },
};
const ORDER: MatchStatus[] = ["supported", "partial", "gap"];

/** Only web links are shown as links (the server accepts nothing else, this is a second check). */
export function PostingLink({ url, className }: { url?: string; className?: string }) {
  if (!url || !/^https?:\/\//i.test(url)) return null;
  return (
    <a href={url} target="_blank" rel="noopener noreferrer nofollow"
      className={clsx("inline-flex items-center gap-1 text-sm font-medium text-brand-700 hover:underline", className)}>
      <ExternalLink className="h-3.5 w-3.5" aria-hidden /> View job posting
    </a>
  );
}

function RequirementCard({ r }: { r: MatchRequirement }) {
  const [open, setOpen] = useState(false);
  return (
    <li className="rounded-lg border border-line bg-white p-3">
      <div className="flex items-start gap-2">
        <p className="flex-1 text-sm">{r.text}</p>
        {r.priority === "preferred" && <Badge>Preferred</Badge>}
      </div>
      {r.evidence.length > 0 && (
        <div className="mt-2 flex flex-wrap gap-1.5">
          {r.evidence.slice(0, open ? 5 : 2).map((e, i) => (
            <Link key={`${e.id}-${i}`} to="/app/profile" title={e.snippet}
              className={clsx("max-w-full truncate rounded-md border px-2 py-0.5 text-xs",
                e.strength === "evidence" ? "border-brand-200 bg-brand-50 text-brand-700" : "border-dashed border-slate-300 text-muted")}>
              {e.strength === "claim" && "Claimed: "}{e.label}
            </Link>
          ))}
        </div>
      )}
      <button className="mt-2 inline-flex items-center gap-1 text-xs text-muted hover:text-ink" onClick={() => setOpen(!open)} aria-expanded={open}>
        <ChevronDown className={clsx("h-3.5 w-3.5 transition", open && "rotate-180")} aria-hidden /> Why
      </button>
      {open && (
        <div className="mt-1 space-y-1 text-xs text-muted">
          <p>{r.explanation}</p>
          {r.evidence.filter((e) => e.snippet).slice(0, 3).map((e, i) => (
            <p key={i} className="italic">“{e.snippet}”</p>
          ))}
        </div>
      )}
    </li>
  );
}

function Results({ a, onDeleted }: { a: JobAnalysis; onDeleted: () => void }) {
  const qc = useQueryClient();
  const navigate = useNavigate();
  const toast = useToast();
  const res = a.result;
  const [accepted, setAccepted] = useState<Set<string>>(() => new Set(res.suggestions.map((s) => s.id)));
  const [showMethod, setShowMethod] = useState(false);
  const resumeOnly = a.resume_answers?.length ?? 0;
  const [useAnswers, setUseAnswers] = useState(true);
  useEffect(() => setAccepted(new Set(res.suggestions.map((s) => s.id))), [a.id, res.suggestions]);

  const refresh = useMutation({
    mutationFn: () => api.post<JobAnalysis>(`/job-match/${a.id}/refresh`),
    onSuccess: (d) => {
      qc.setQueryData(["job-match", a.id], d);
      qc.invalidateQueries({ queryKey: ["job-match", "list"] });
      toast("Match refreshed from your latest Career DNA.");
    },
    onError: (e) => toast(errorMessage(e), "error"),
  });
  const tailor = useMutation({
    mutationFn: () => api.post<{ resume_id: string; applied: string[]; answers_used: number; coverage: number; profile_coverage: number }>(
      `/job-match/${a.id}/tailor`, { accepted: [...accepted], use_answers: useAnswers }),
    onSuccess: (d) => {
      qc.invalidateQueries({ queryKey: ["resumes"] });
      qc.invalidateQueries({ queryKey: ["job-match"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      toast(`Tailored resume created with ${d.applied.length} suggestion${d.applied.length === 1 ? "" : "s"} applied`
        + `${d.answers_used ? ` and ${d.answers_used} resume-only answer${d.answers_used === 1 ? "" : "s"}` : ""}. `
        + `It shows ${d.coverage}% of this job's requirements (your whole Career DNA: ${d.profile_coverage}%).`);
      navigate(`/app/resumes/${d.resume_id}`);
    },
    onError: (e) => toast(errorMessage(e), "error"),
  });
  const remove = useMutation({
    mutationFn: () => api.delete(`/job-match/${a.id}`),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["job-match", "list"] }); onDeleted(); },
    onError: (e) => toast(errorMessage(e), "error"),
  });

  const decide = (id: string, accept: boolean) => setAccepted((cur) => {
    const n = new Set(cur);
    if (accept) n.add(id); else n.delete(id);
    return n;
  });
  const ringColor = res.coverage.score >= 70 ? "#059669" : res.coverage.score >= 40 ? "#D97706" : "#DC2626";

  return (
    <div className="space-y-5">
      <Card className="p-5">
        <div className="flex flex-wrap items-center gap-5">
          <ProgressRing value={res.coverage.score} color={ringColor} label={`Content coverage ${res.coverage.score}%`} />
          <div className="min-w-0 flex-1">
            <p className="text-xs font-medium uppercase tracking-wide text-muted">Content coverage indicator</p>
            <h2 className="mt-0.5 text-lg font-semibold">
              {a.title || "Untitled role"}{a.company && <span className="font-normal text-muted"> · {a.company}</span>}
              {a.country_code && <span className="ml-1.5" aria-hidden>{countryFlag(a.country_code)}</span>}
            </h2>
            <div className="mt-2 flex flex-wrap gap-2">
              {ORDER.map((s) => (
                <Badge key={s} tone={STATUS[s].tone}>{STATUS[s].icon}{res.counts[s] ?? 0} {STATUS[s].label.toLowerCase()}</Badge>
              ))}
              <Badge>{res.profile_facts.years_experience} yrs dated experience</Badge>
            </div>
            <PostingLink url={a.source_url} className="mt-2" />
            <button className="mt-3 inline-flex items-center gap-1 text-sm font-medium text-brand-700" onClick={() => setShowMethod(!showMethod)} aria-expanded={showMethod}>
              <Info className="h-4 w-4" aria-hidden /> How this is calculated
            </button>
            {showMethod && (
              <div className="mt-2 rounded-lg bg-slate-50 p-3 text-sm text-muted">
                <p>{res.coverage.method}</p>
                <p className="mt-1">Earned {res.coverage.earned} of {res.coverage.possible} points.</p>
                <p className="mt-1 font-medium text-ink">{res.coverage.label}</p>
              </div>
            )}
          </div>
          <div className="flex flex-wrap gap-2">
            <Button variant="secondary" icon={<RefreshCw className="h-4 w-4" />} loading={refresh.isPending} onClick={() => refresh.mutate()}
              title="Re-run after updating your Career DNA">Refresh</Button>
            <Button variant="ghost" icon={<Trash2 className="h-4 w-4" />} aria-label="Delete analysis"
              onClick={() => { if (confirm("Delete this analysis? Tailored resumes and applications made from it are kept.")) remove.mutate(); }} />
          </div>
        </div>
        {a.resume_id && (
          <p className="mt-4 text-sm text-muted">A tailored resume was created from this analysis.{" "}
            <Link className="font-medium text-brand-700" to={`/app/resumes/${a.resume_id}`}>Open it</Link></p>
        )}
      </Card>

      <div className="grid gap-4 lg:grid-cols-3">
        {ORDER.map((s) => {
          const items = res.requirements.filter((r) => r.status === s);
          return (
            <section key={s} className="rounded-xl bg-slate-50 p-3" aria-label={STATUS[s].label}>
              <h3 className={clsx("mb-3 flex items-center gap-1.5 px-1 text-sm font-semibold", STATUS[s].color)}>
                {STATUS[s].icon}{STATUS[s].label} <span className="font-normal text-muted">({items.length})</span>
              </h3>
              {items.length ? (
                <ul className="space-y-2">{items.map((r) => <RequirementCard key={r.id} r={r} />)}</ul>
              ) : <p className="px-1 text-sm text-muted">None.</p>}
            </section>
          );
        })}
      </div>

      <GapQuestions a={a} />

      <div className="grid gap-5 lg:grid-cols-2">
        <Card className="p-5">
          <h2 className="font-semibold">Recommended achievements</h2>
          <p className="mt-1 text-sm text-muted">Bullets from your Career DNA that speak most directly to this job.</p>
          {res.recommended_achievements.length ? (
            <ul className="mt-4 space-y-3">
              {res.recommended_achievements.map((r, i) => (
                <li key={i} className="border-l-2 border-brand-200 pl-3">
                  <p className="text-sm">{r.text}</p>
                  <p className="mt-0.5 text-xs text-muted">{r.role}{r.matched_terms.length > 0 && ` · matches ${r.matched_terms.join(", ")}`}</p>
                </li>
              ))}
            </ul>
          ) : <p className="mt-4 text-sm text-muted">No bullets relate clearly to this job yet. Add measurable achievements to your experience.</p>}
          {res.keywords.length > 0 && (
            <>
              <h3 className="mt-6 text-sm font-semibold">Keywords in the job description</h3>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {res.keywords.map((k) => (
                  <Badge key={k.term} tone={k.status === "evidenced" ? "green" : k.status === "claimed" ? "amber" : "slate"}>
                    {k.status === "evidenced" ? "✓" : k.status === "claimed" ? "~" : "–"} {k.term}
                  </Badge>
                ))}
              </div>
              <p className="mt-2 text-xs text-muted">✓ evidenced in your experience · ~ listed as a skill only · – not found. Only add keywords you can back up.</p>
            </>
          )}
        </Card>

        <Card className="flex flex-col p-5">
          <h2 className="font-semibold">Tailoring suggestions</h2>
          <p className="mt-1 text-sm text-muted">Accepted suggestions are applied to a <strong>new</strong> resume. Your Career DNA is never changed.</p>
          {res.suggestions.length ? (
            <ul className="mt-4 flex-1 space-y-2">
              {res.suggestions.map((s) => {
                const on = accepted.has(s.id);
                return (
                  <li key={s.id} className={clsx("rounded-lg border p-3", on ? "border-brand-200 bg-brand-50/40" : "border-line")}>
                    <div className="flex items-start gap-3">
                      <div className="min-w-0 flex-1">
                        <p className="text-sm font-medium">{s.title}</p>
                        <p className="mt-0.5 text-sm text-muted">{s.detail}</p>
                        <p className="mt-1 text-xs text-muted">Why: {s.why}</p>
                      </div>
                      <div className="flex shrink-0 overflow-hidden rounded-md border border-line text-xs" role="group" aria-label={`Decision for ${s.title}`}>
                        <button className={clsx("px-2 py-1", on && "bg-brand-600 text-white")} aria-pressed={on} onClick={() => decide(s.id, true)}>Accept</button>
                        <button className={clsx("px-2 py-1", !on && "bg-slate-200")} aria-pressed={!on} onClick={() => decide(s.id, false)}>Reject</button>
                      </div>
                    </div>
                  </li>
                );
              })}
            </ul>
          ) : <p className="mt-4 flex-1 text-sm text-muted">No changes suggested — your Career DNA already lines up well.</p>}
          {resumeOnly > 0 && (
            <label className="mt-4 flex items-start gap-2 text-sm">
              <input type="checkbox" className="mt-0.5 h-4 w-4" checked={useAnswers} onChange={(e) => setUseAnswers(e.target.checked)} />
              <span>Include my {resumeOnly} resume-only answer{resumeOnly === 1 ? "" : "s"} ({a.resume_answers!.map((x) => x.requirement).join(", ")})</span>
            </label>
          )}
          <Button className="mt-4 self-start" icon={<Wand2 className="h-4 w-4" />} loading={tailor.isPending} onClick={() => tailor.mutate()}>
            Create tailored resume{accepted.size ? ` (${accepted.size})` : ""}
          </Button>
        </Card>
      </div>
    </div>
  );
}

export function JobMatchPage() {
  const qc = useQueryClient();
  const [params, setParams] = useSearchParams();
  const selectedId = params.get("id");
  const list = useQuery({ queryKey: ["job-match", "list"], queryFn: () => api.get<JobAnalysisSummary[]>("/job-match") });
  const detail = useQuery({
    queryKey: ["job-match", selectedId], enabled: !!selectedId,
    queryFn: () => api.get<JobAnalysis>(`/job-match/${selectedId}`),
  });
  const [form, setForm] = useState({ jd_text: "", title: "", company: "", country_code: "", source_url: "" });
  const set = (k: keyof typeof form, v: string) => setForm((f) => ({ ...f, [k]: v }));

  const analyze = useMutation({
    mutationFn: () => api.post<JobAnalysis>("/job-match/analyze", form),
    onSuccess: (d) => {
      qc.setQueryData(["job-match", d.id], d);
      qc.invalidateQueries({ queryKey: ["job-match", "list"] });
      setParams({ id: d.id });
    },
  });
  const history = list.data ?? [];

  return (
    <div>
      <PageHeader icon={<FileSearch className="h-6 w-6" />} title="Job Match Studio"
        subtitle="Compare a job description with your Career DNA and tailor with evidence."
        actions={selectedId ? <Button variant="secondary" icon={<Sparkles className="h-4 w-4" />} onClick={() => setParams({})}>New analysis</Button> : undefined} />

      <div className="grid gap-5 xl:grid-cols-[1fr_280px]">
        <div className="min-w-0">
          {selectedId ? (
            detail.isLoading ? <PageLoader /> : detail.isError ? <Alert>{errorMessage(detail.error)}</Alert>
              : detail.data && <Results a={detail.data} onDeleted={() => setParams({})} />
          ) : (
            <Card className="p-5">
              <h2 className="font-semibold">Job description</h2>
              <p className="mt-1 text-sm text-muted">Paste the full posting. Analysis is rule-based and runs on Roleprint's own servers — no AI service is used.</p>
              <form className="mt-4 space-y-4" onSubmit={(e) => { e.preventDefault(); analyze.mutate(); }}>
                {analyze.error && <Alert>{errorMessage(analyze.error)}</Alert>}
                <TextareaField label="Job description text *" rows={12} maxLength={20000} value={form.jd_text} showCount
                  onChange={(e) => set("jd_text", e.target.value)} placeholder="Paste the job posting here…" />
                <div className="grid gap-4 sm:grid-cols-3">
                  <InputField label="Job title" maxLength={200} value={form.title} onChange={(e) => set("title", e.target.value)} />
                  <InputField label="Company" maxLength={200} value={form.company} onChange={(e) => set("company", e.target.value)} />
                  <SelectField label="Country" value={form.country_code} onChange={(e) => set("country_code", e.target.value)}
                    options={[{ value: "", label: "Not specific" }, ...COUNTRIES.map((c) => ({ value: c.code, label: `${c.flag} ${c.name}` }))]} />
                </div>
                <InputField label="Link to the job posting (optional)" type="url" maxLength={500} placeholder="https://…"
                  value={form.source_url} onChange={(e) => set("source_url", e.target.value)} />
                <Button type="submit" icon={<Sparkles className="h-4 w-4" />} loading={analyze.isPending} disabled={form.jd_text.trim().length < 40}>
                  Analyze match
                </Button>
                <p className="text-xs text-muted">
                  Roleprint never promises an "ATS score". Matching shows which requirements your real experience supports — and which it doesn't.
                </p>
              </form>
            </Card>
          )}
        </div>

        <aside>
          <Card className="p-4">
            <h2 className="flex items-center gap-2 text-sm font-semibold"><History className="h-4 w-4" aria-hidden /> Saved analyses</h2>
            {list.isLoading ? <PageLoader /> : history.length ? (
              <ul className="mt-3 space-y-1">
                {history.map((h) => (
                  <li key={h.id}>
                    <button onClick={() => setParams({ id: h.id })}
                      className={clsx("w-full rounded-lg px-2.5 py-2 text-left hover:bg-slate-50", h.id === selectedId && "bg-brand-50")}>
                      <span className="flex items-center justify-between gap-2">
                        <span className="truncate text-sm font-medium">{h.title || "Untitled role"}</span>
                        <span className="text-xs tabular-nums text-muted">{h.coverage}%</span>
                      </span>
                      <span className="block truncate text-xs text-muted">{[h.company, shortDate(h.created_at)].filter(Boolean).join(" · ")}</span>
                    </button>
                  </li>
                ))}
              </ul>
            ) : (
              <EmptyState icon={<FileSearch className="h-6 w-6" />} title="No analyses yet" body="Your saved job matches appear here." />
            )}
          </Card>
        </aside>
      </div>
    </div>
  );
}

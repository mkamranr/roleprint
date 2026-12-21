import { useMutation, useQuery } from "@tanstack/react-query";
import { Sparkles } from "lucide-react";
import { useMemo, useState } from "react";
import { Alert, Button, SelectField, useToast } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { countryFlag } from "@/lib/reference";
import type { AIRunResult, AITextSuggestion, JobAnalysisSummary, Resume, ResumeSection } from "@/lib/types";
import { AIGate, AskUser, DataPreviewButton, SuggestionReview, applyError, type ApprovedChange } from "@/features/ai/AIAssist";

type Mode = "summary" | "bullets" | "tailor" | "country";
type TextResult = { suggestions: AITextSuggestion[]; ask_user: string[] };
type SummaryResult = AITextSuggestion & { section_id: string; ask_user: string[] };
type CountryResult = { tips: { title: string; detail: string; section: string }[] };

const MODES: { value: Mode; label: string }[] = [
  { value: "summary", label: "Improve the professional summary" },
  { value: "bullets", label: "Improve bullets of one entry" },
  { value: "tailor", label: "Tailor wording to a saved job" },
  { value: "country", label: "Country conventions review" },
];

/** AI tab of the resume editor: request suggestions, review them, and apply only what the user approves. */
export function AIPanel({ resumeId, sections, targetCountry, flush, onApplied }: {
  resumeId: string;
  sections: ResumeSection[];
  targetCountry: string;
  flush: () => Promise<void>;
  onApplied: (r: Resume) => void;
}) {
  const toast = useToast();
  const [mode, setMode] = useState<Mode>("summary");
  const entries = useMemo(() => sections.filter((s) => s.type === "experience" || s.type === "projects")
    .flatMap((s) => s.items.filter((it) => it.bullets.length).map((it) => ({ s, it }))), [sections]);
  const [entry, setEntry] = useState("");
  const [jobId, setJobId] = useState("");
  const jobs = useQuery({ queryKey: ["job-match", "list"], queryFn: () => api.get<JobAnalysisSummary[]>("/job-match"), enabled: mode === "tailor" });
  const [result, setResult] = useState<{ mode: Mode; data: unknown } | null>(null);

  const chosenEntry = entries.find((e) => e.it.id === entry) ?? entries[0];
  const params: Record<string, unknown> = { resume_id: resumeId };
  if (mode === "bullets" && chosenEntry) Object.assign(params, { section_id: chosenEntry.s.id, item_id: chosenEntry.it.id });
  if (mode === "tailor") params.job_analysis_id = jobId || jobs.data?.[0]?.id;
  if (mode === "country" && targetCountry) params.country_code = targetCountry;
  const ready = mode === "bullets" ? !!chosenEntry : mode === "tailor" ? !!params.job_analysis_id : mode === "country" ? !!targetCountry : true;

  const run = useMutation({
    mutationFn: async () => {
      await flush(); // the server reads the saved resume, so save pending edits first
      return api.post<AIRunResult>(`/ai/actions/${mode}`, params);
    },
    onSuccess: (r) => setResult({ mode, data: r.result }),
    onError: () => setResult(null),
  });

  const apply = useMutation({
    mutationFn: async ({ changes, confirm }: { changes: ApprovedChange[]; confirm: boolean }) => {
      await flush();
      const current = await api.get<Resume>(`/resumes/${resumeId}`);
      return api.post<Resume>(`/ai/apply/resume/${resumeId}`, {
        lock_version: current.lock_version,
        action: result!.mode,
        confirm_flagged: confirm,
        changes: changes.map(({ suggestion: s, text }) => ({
          section_id: s.section_id, item_id: s.item_id ?? "", index: s.index ?? -1, original: s.original, text,
        })),
      });
    },
    onSuccess: (r) => {
      onApplied(r);
      setResult(null);
      toast("Suggestions applied and saved as a new version.");
    },
    onError: (e) => toast(applyError(e), "error"),
  });

  const onApply = (changes: ApprovedChange[], confirm: boolean) => apply.mutate({ changes, confirm });

  return (
    <AIGate>
      {() => (
        <div className="space-y-4">
          <p className="text-sm text-muted">Suggestions reword what's already in your resume. Nothing changes until you approve it, and each approval is saved as a new version you can restore.</p>
          <SelectField label="What would you like help with?" value={mode} onChange={(e) => { setMode(e.target.value as Mode); setResult(null); }} options={MODES} />
          {mode === "bullets" && (
            entries.length ? (
              <SelectField label="Entry" value={chosenEntry?.it.id ?? ""} onChange={(e) => setEntry(e.target.value)}
                options={entries.map(({ it }) => ({ value: it.id, label: [it.title, it.subtitle].filter(Boolean).join(" · ") }))} />
            ) : <Alert tone="blue">Add bullets to an experience or project entry first.</Alert>
          )}
          {mode === "tailor" && (
            jobs.data?.length ? (
              <SelectField label="Saved job analysis" value={params.job_analysis_id as string} onChange={(e) => setJobId(e.target.value)}
                options={jobs.data.map((j) => ({ value: j.id, label: [j.title || "Untitled role", j.company].filter(Boolean).join(" · ") + ` (${j.coverage}%)` }))} />
            ) : <Alert tone="blue">Analyze a job in Job Match Studio first. Only requirements your profile supports are used.</Alert>
          )}
          {mode === "country" && (targetCountry
            ? <p className="text-sm">Reviewing for {countryFlag(targetCountry)} <strong>{targetCountry}</strong>. Change the country in the Country tab.</p>
            : <Alert tone="blue">Choose a target country in the Country tab first.</Alert>)}
          <div className="flex flex-wrap items-center gap-3">
            <Button icon={<Sparkles className="h-4 w-4" />} disabled={!ready} loading={run.isPending} onClick={() => run.mutate()}>Get suggestions</Button>
            {ready && <DataPreviewButton action={mode} params={params} />}
          </div>
          {run.isPending && <p className="text-xs text-muted">Waiting for the model… local models can take a minute.</p>}
          {run.error && <Alert>{errorMessage(run.error)}</Alert>}

          {result?.mode === "summary" && (() => {
            const r = result.data as SummaryResult;
            return (
              <div className="space-y-3">
                <SuggestionReview suggestions={[r]} applying={apply.isPending} onApply={onApply} labelFor={() => "Professional summary"} />
                <AskUser questions={r.ask_user} />
              </div>
            );
          })()}
          {(result?.mode === "bullets" || result?.mode === "tailor") && (() => {
            const r = result.data as TextResult;
            return (
              <div className="space-y-3">
                <SuggestionReview suggestions={r.suggestions} applying={apply.isPending} onApply={onApply}
                  labelFor={(s) => s.item_label ?? `Bullet ${(s.index ?? 0) + 1}`} />
                <AskUser questions={r.ask_user} />
              </div>
            );
          })()}
          {result?.mode === "country" && (
            <ul className="space-y-2">
              {(result.data as CountryResult).tips.map((t, i) => (
                <li key={i} className="rounded-lg border border-line p-3 text-sm">
                  <p className="font-medium">{t.title}</p>
                  {t.detail && <p className="mt-0.5 text-muted">{t.detail}</p>}
                </li>
              ))}
              <li className="text-xs text-muted">Tips are advisory. Employer instructions always take precedence.</li>
            </ul>
          )}
        </div>
      )}
    </AIGate>
  );
}

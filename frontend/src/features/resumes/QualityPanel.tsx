import { useMutation, useQuery } from "@tanstack/react-query";
import { clsx } from "clsx";
import { CheckCircle2, CircleAlert, FileText, Info, RefreshCw, ScanText, TriangleAlert, XCircle } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Alert, Badge, Button, Modal, PageLoader, SelectField, Spinner } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import type { ExtractionResult, JobAnalysisSummary, QualityResult, QualityStatus } from "@/lib/types";

const STATUS: Record<QualityStatus, { label: string; icon: ReactNode; tone: string }> = {
  fail: { label: "Fix", icon: <XCircle className="h-4 w-4 text-red-600" aria-hidden />, tone: "red" },
  warn: { label: "Review", icon: <TriangleAlert className="h-4 w-4 text-amber-600" aria-hidden />, tone: "amber" },
  info: { label: "Tip", icon: <Info className="h-4 w-4 text-brand-600" aria-hidden />, tone: "blue" },
  pass: { label: "Pass", icon: <CheckCircle2 className="h-4 w-4 text-emerald-600" aria-hidden />, tone: "green" },
};
const RANK: Record<QualityStatus, number> = { fail: 0, warn: 1, info: 2, pass: 3 };

export function QualityPanel({
  resumeId, jobAnalysisId, flush, onSelectSection,
}: {
  resumeId: string;
  /** The job this resume was tailored for, compared with by default. */
  jobAnalysisId?: string | null;
  /** Saves pending edits so checks run on what the user sees. */
  flush: () => Promise<unknown>;
  onSelectSection: (sectionId: string) => void;
}) {
  const [jobId, setJobId] = useState(jobAnalysisId ?? "");
  const [plainOpen, setPlainOpen] = useState(false);
  const jobs = useQuery({ queryKey: ["job-match", "list"], queryFn: () => api.get<JobAnalysisSummary[]>("/job-match") });
  const q = useQuery({
    queryKey: ["quality", resumeId, jobId],
    queryFn: async () => {
      await flush();
      return api.get<QualityResult>(`/resumes/${resumeId}/quality${jobId ? `?job_analysis_id=${jobId}` : ""}`);
    },
    refetchOnWindowFocus: false,
  });
  const extraction = useMutation({
    mutationFn: async () => {
      await flush();
      return api.post<ExtractionResult>(`/resumes/${resumeId}/quality/extraction`, { format: "pdf" });
    },
  });
  const plain = useQuery({
    queryKey: ["plain-text", resumeId], enabled: plainOpen, gcTime: 0,
    queryFn: async () => {
      await flush();
      return api.get<string>(`/resumes/${resumeId}/plain-text`);
    },
  });

  return (
    <div className="space-y-5">
      <div className="flex items-end gap-2">
        <SelectField className="flex-1" label="Compare with job" value={jobId} onChange={(e) => setJobId(e.target.value)}
          options={[{ value: "", label: "No job selected" }, ...(jobs.data ?? []).map((j) => ({
            value: j.id, label: [j.title || "Untitled role", j.company].filter(Boolean).join(" · "),
          }))]} />
        <Button variant="secondary" size="sm" className="mb-0.5" icon={<RefreshCw className="h-4 w-4" />} loading={q.isFetching}
          onClick={() => q.refetch()} aria-label="Re-run checks" />
      </div>

      {q.isLoading ? <PageLoader /> : q.isError ? <Alert>{errorMessage(q.error)}</Alert> : q.data && (
        <>
          <div className="flex flex-wrap gap-1.5" aria-label="Summary">
            {(["fail", "warn", "info", "pass"] as const).map((s) => (
              <Badge key={s} tone={STATUS[s].tone}>{q.data.counts[s]} {STATUS[s].label.toLowerCase()}</Badge>
            ))}
          </div>
          {q.data.groups.map((g) => {
            const items = q.data.checks.filter((c) => c.group === g.key).sort((a, b) => RANK[a.status] - RANK[b.status]);
            return (
              <section key={g.key}>
                <h3 className="label">{g.label}</h3>
                <ul className="space-y-1.5">
                  {items.map((c, i) => {
                    const clickable = !!c.section_id && c.section_id !== "";
                    const body = (
                      <>
                        <span className="mt-0.5 shrink-0">{STATUS[c.status].icon}</span>
                        <span className="min-w-0 flex-1">
                          <span className="flex items-start justify-between gap-2">
                            <span className="text-sm font-medium">{c.title}</span>
                            <span className="shrink-0 text-[11px] font-medium uppercase tracking-wide text-muted">{STATUS[c.status].label}</span>
                          </span>
                          {c.message && <span className="mt-0.5 block break-words text-xs text-muted">{c.message}</span>}
                        </span>
                      </>
                    );
                    return (
                      <li key={`${c.key}-${i}`}>
                        {clickable ? (
                          <button onClick={() => onSelectSection(c.section_id)} title="Go to this section"
                            className="flex w-full gap-2 rounded-lg border border-line p-2.5 text-left hover:border-brand-200 hover:bg-brand-50/40">
                            {body}
                          </button>
                        ) : <div className="flex gap-2 rounded-lg border border-line p-2.5">{body}</div>}
                      </li>
                    );
                  })}
                </ul>
              </section>
            );
          })}
          <p className="text-xs text-muted">{q.data.note}</p>
        </>
      )}

      <hr className="border-line" />
      <section>
        <h3 className="label">Machine readability</h3>
        <p className="text-xs text-muted">Renders a PDF in memory and reads the text back, as a parser would. Nothing is saved.</p>
        <div className="mt-3 flex flex-wrap gap-2">
          <Button size="sm" variant="soft" icon={<ScanText className="h-4 w-4" />} loading={extraction.isPending} onClick={() => extraction.mutate()}>
            Run extraction check
          </Button>
          <Button size="sm" variant="secondary" icon={<FileText className="h-4 w-4" />} onClick={() => setPlainOpen(true)}>Plain-text preview</Button>
        </div>
        {extraction.error && <div className="mt-3"><Alert>{errorMessage(extraction.error)}</Alert></div>}
        {extraction.data && (
          <div className={clsx("mt-3 rounded-lg border p-3", extraction.data.passed ? "border-emerald-200 bg-emerald-50/50" : "border-amber-200 bg-amber-50/50")}>
            <p className="flex items-center gap-1.5 text-sm font-medium">
              {extraction.data.passed ? <CheckCircle2 className="h-4 w-4 text-emerald-600" aria-hidden /> : <CircleAlert className="h-4 w-4 text-amber-600" aria-hidden />}
              {extraction.data.passed ? "Text extraction check passed" : "Potential parsing risk detected"}
            </p>
            <ul className="mt-2 space-y-1">
              {extraction.data.checks.map((c) => (
                <li key={c.key} className="flex items-start gap-2 text-xs">
                  <span className="mt-px">{STATUS[c.status].icon}</span>
                  <span><span className="font-medium">{c.label}</span>{c.detail && <span className="text-muted"> — {c.detail}</span>}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </section>

      <Modal open={plainOpen} onClose={() => setPlainOpen(false)} title="Plain-text preview" wide>
        <p className="mb-3 text-sm text-muted">Roughly what an applicant tracking system extracts from your resume. Check that nothing is missing or out of order.</p>
        {plain.isLoading ? <div className="flex justify-center py-8"><Spinner /></div>
          : plain.isError ? <Alert>{errorMessage(plain.error)}</Alert>
            : <pre className="max-h-[60vh] overflow-auto whitespace-pre-wrap rounded-lg bg-slate-50 p-4 font-mono text-xs leading-relaxed">{plain.data}</pre>}
      </Modal>
    </div>
  );
}

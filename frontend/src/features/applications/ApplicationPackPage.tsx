import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, FilePen, FileSearch, FileText, History, MessageSquareText, Pin, Plus, Sparkles, TriangleAlert } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Alert, Badge, Button, Card, Modal, PageLoader, SelectField, TextareaField, useToast } from "@/components/ui";
import { AIGate, AIUnavailableNote, DataPreviewButton } from "@/features/ai/AIAssist";
import { NewCoverLetterModal } from "@/features/cover-letters/CoverLettersPage";
import { PostingLink } from "@/features/job-match/JobMatchPage";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { shortDate } from "@/lib/format";
import { APPLICATION_STATUS, countryFlag } from "@/lib/reference";
import type { AIRunResult, ApplicationPack, JobAnalysis, ResumeSummary } from "@/lib/types";

interface InterviewQ { question: string; why: string; prepare: string; kind: "strength" | "gap" | "general" }

/** AI interview questions for one job analysis (advisory only; nothing is saved). */
function InterviewPrepModal({ analysisId, onClose }: { analysisId: string; onClose: () => void }) {
  const [qs, setQs] = useState<InterviewQ[] | null>(null);
  const [running, setRunning] = useState(false);
  const [err, setErr] = useState("");
  const run = async () => {
    setRunning(true);
    setErr("");
    try {
      const r = await api.post<AIRunResult<{ questions: InterviewQ[] }>>("/ai/actions/interview", { job_analysis_id: analysisId });
      setQs(r.result.questions);
    } catch (e) {
      setErr(errorMessage(e));
    } finally {
      setRunning(false);
    }
  };
  const tone = { strength: "green", gap: "amber", general: "slate" } as const;
  return (
    <Modal open onClose={onClose} title="Interview preparation" wide footer={<Button variant="secondary" onClick={onClose}>Close</Button>}>
      <AIGate>
        {() => (
          <div className="space-y-4">
            <p className="text-sm text-muted">Likely questions based on this job's requirements and how your profile matches them. For gaps, prepare an honest answer — never claim experience you don't have.</p>
            <div className="flex flex-wrap items-center gap-3">
              <Button icon={<Sparkles className="h-4 w-4" />} loading={running} onClick={run}>{qs ? "Generate again" : "Generate questions"}</Button>
              <DataPreviewButton action="interview" params={{ job_analysis_id: analysisId }} />
            </div>
            {err && <Alert>{err}</Alert>}
            {qs && (
              <ol className="space-y-3">
                {qs.map((q, i) => (
                  <li key={i} className="rounded-lg border border-line p-3 text-sm">
                    <div className="flex items-start justify-between gap-2">
                      <p className="font-medium">{i + 1}. {q.question}</p>
                      <Badge tone={tone[q.kind]}>{q.kind}</Badge>
                    </div>
                    {q.why && <p className="mt-1 text-muted">Why they may ask: {q.why}</p>}
                    {q.prepare && <p className="mt-1">Prepare: {q.prepare}</p>}
                  </li>
                ))}
              </ol>
            )}
          </div>
        )}
      </AIGate>
    </Modal>
  );
}

export function ApplicationPackPage() {
  const { applicationId = "" } = useParams();
  const qc = useQueryClient();
  const toast = useToast();
  const navigate = useNavigate();
  const key = ["application-pack", applicationId];
  const pack = useQuery({ queryKey: key, queryFn: () => api.get<ApplicationPack>(`/applications/${applicationId}/pack`) });
  const resumes = useQuery({ queryKey: ["resumes", "active"], queryFn: () => api.get<ResumeSummary[]>("/resumes?status=active") });
  const [notes, setNotes] = useState<string | null>(null);
  const [newLetter, setNewLetter] = useState(false);
  const [showJd, setShowJd] = useState(false);
  const [prepFor, setPrepFor] = useState<string | null>(null);
  const { me } = useAuth();
  useEffect(() => { if (pack.data && notes === null) setNotes(pack.data.application.notes); }, [pack.data, notes]);

  const refresh = () => {
    qc.invalidateQueries({ queryKey: key });
    qc.invalidateQueries({ queryKey: ["applications"] });
    qc.invalidateQueries({ queryKey: ["dashboard"] });
  };
  const patch = useMutation({
    mutationFn: (body: Record<string, unknown>) => api.patch(`/applications/${applicationId}`, body),
    onSuccess: refresh,
    onError: (e) => toast(errorMessage(e), "error"),
  });
  const pin = useMutation({
    mutationFn: () => api.post(`/applications/${applicationId}/pin-version`),
    onSuccess: () => { refresh(); toast("Resume version pinned to this application."); },
    onError: (e) => toast(errorMessage(e), "error"),
  });
  const analyze = useMutation({
    mutationFn: () => api.post<JobAnalysis>("/job-match/analyze", { application_id: applicationId }),
    onSuccess: (d) => { qc.invalidateQueries({ queryKey: ["job-match", "list"] }); navigate(`/app/job-match?id=${d.id}`); },
    onError: (e) => toast(errorMessage(e), "error"),
  });

  if (pack.isError) return <Alert>{errorMessage(pack.error)}</Alert>;
  if (!pack.data) return <PageLoader />;
  const { application: a, resume, resume_version: version, cover_letters: letters, analyses, country } = pack.data;
  const st = APPLICATION_STATUS[a.status] ?? { label: a.status, tone: "slate" };

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-start gap-3">
        <Link to="/app/applications" className="rounded-lg p-2 text-muted hover:bg-slate-100" aria-label="Back to applications"><ArrowLeft className="h-5 w-5" /></Link>
        <div className="min-w-0 flex-1">
          <p className="text-xs font-medium uppercase tracking-wide text-muted">Application Pack</p>
          <h1 className="text-2xl font-bold tracking-tight">{a.role} <span className="font-normal text-muted">at {a.company}</span></h1>
          <div className="mt-2 flex flex-wrap items-center gap-2 text-sm text-muted">
            <Badge tone={st.tone}>{st.label}</Badge>
            {country && <span>{countryFlag(country.code)} {country.name} · {country.doc_label} on {country.paper}</span>}
            {a.applied_on && <span>· Applied {shortDate(a.applied_on)}</span>}
          </div>
        </div>
        <div className="w-48">
          <SelectField label="Status" value={a.status} onChange={(e) => patch.mutate({ status: e.target.value })}
            options={Object.entries(APPLICATION_STATUS).map(([value, s]) => ({ value, label: s.label }))} />
        </div>
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <div className="space-y-5 lg:col-span-2">
          <Card className="p-5">
            <h2 className="flex items-center gap-2 font-semibold"><FileText className="h-4 w-4 text-brand-600" aria-hidden /> Resume</h2>
            <div className="mt-3 grid gap-3 sm:grid-cols-[1fr_auto] sm:items-end">
              <SelectField label="Resume for this application" value={a.resume_id ?? ""} onChange={(e) => patch.mutate({ resume_id: e.target.value || null })}
                options={[{ value: "", label: "— None —" }, ...(resumes.data ?? []).map((r) => ({ value: r.id, label: r.title }))]} />
              {resume && <Link className="mb-2 text-sm font-medium text-brand-700" to={`/app/resumes/${resume.id}`}>Open in editor</Link>}
            </div>
            {resume && (
              <div className="mt-4 rounded-lg bg-slate-50 p-3 text-sm">
                {version ? (
                  <>
                    <p className="flex items-center gap-1.5"><Pin className="h-4 w-4 text-brand-600" aria-hidden />
                      Pinned: <strong>version {version.version_no}</strong> <span className="text-muted">· {shortDate(version.created_at)} · {version.template_slug}</span></p>
                    {pack.data.resume_changed_since_pin && (
                      <p className="mt-2 flex items-center gap-1.5 text-amber-700"><TriangleAlert className="h-4 w-4" aria-hidden />
                        The resume has changed since you pinned it. Re-pin if you sent the newer version.</p>
                    )}
                  </>
                ) : <p className="text-muted">No version pinned. Pin the exact version you send so you can see it later, even after more edits.</p>}
                <Button className="mt-3" size="sm" variant="soft" icon={<Pin className="h-4 w-4" />} loading={pin.isPending} onClick={() => pin.mutate()}>
                  {version ? "Re-pin current version" : "Pin current version"}
                </Button>
              </div>
            )}
          </Card>

          <Card className="p-5">
            <div className="flex items-center justify-between gap-2">
              <h2 className="flex items-center gap-2 font-semibold"><FilePen className="h-4 w-4 text-brand-600" aria-hidden /> Cover letters</h2>
              <Button size="sm" variant="soft" icon={<Plus className="h-4 w-4" />} onClick={() => setNewLetter(true)}>New</Button>
            </div>
            {letters.length ? (
              <ul className="mt-3 divide-y divide-line">
                {letters.map((l) => (
                  <li key={l.id} className="flex items-center justify-between gap-2 py-2.5">
                    <Link to={`/app/cover-letters/${l.id}`} className="truncate text-sm font-medium hover:text-brand-700">{l.title}</Link>
                    {l.placeholders > 0 ? <Badge tone="amber">{l.placeholders} to fill</Badge> : <Badge tone="green">Ready</Badge>}
                  </li>
                ))}
              </ul>
            ) : <p className="mt-3 text-sm text-muted">No cover letter yet.</p>}
          </Card>

          <Card className="p-5">
            <div className="flex items-center justify-between gap-2">
              <h2 className="flex items-center gap-2 font-semibold"><FileSearch className="h-4 w-4 text-brand-600" aria-hidden /> Job match</h2>
              {a.job_description && <Button size="sm" variant="soft" loading={analyze.isPending} onClick={() => analyze.mutate()}>{analyses.length ? "Re-analyze" : "Analyze match"}</Button>}
            </div>
            {!a.job_description && <p className="mt-3 text-sm text-muted">Add the job description to this application to analyze the match.</p>}
            {analyses.map((x) => (
              <div key={x.id} className="mt-3 rounded-lg border border-line p-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="flex flex-wrap items-center gap-3">
                    <Link to={`/app/job-match?id=${x.id}`} className="text-sm font-medium hover:text-brand-700">Analysis of {shortDate(x.created_at)}</Link>
                    <PostingLink url={x.source_url} />
                  </span>
                  <span className="flex items-center gap-3 text-sm">
                    <span><strong>{x.coverage}%</strong> <span className="text-muted">content coverage</span></span>
                    {me?.ai_available && (
                      <Button size="sm" variant="ghost" icon={<MessageSquareText className="h-4 w-4" />} onClick={() => setPrepFor(x.id)}>Interview prep</Button>
                    )}
                  </span>
                </div>
                {x.gaps.length > 0 && (
                  <div className="mt-2">
                    <p className="text-xs font-medium text-muted">Gaps to prepare for in interview</p>
                    <ul className="mt-1 list-inside list-disc text-sm">{x.gaps.map((g) => <li key={g}>{g}</li>)}</ul>
                  </div>
                )}
              </div>
            ))}
            {analyses.length > 0 && <AIUnavailableNote className="mt-3" />}
            {a.job_description && (
              <div className="mt-4">
                <button className="text-sm font-medium text-brand-700" aria-expanded={showJd} onClick={() => setShowJd(!showJd)}>
                  {showJd ? "Hide" : "Show"} job description snapshot
                </button>
                {showJd && <pre className="mt-2 max-h-80 overflow-auto whitespace-pre-wrap rounded-lg bg-slate-50 p-3 font-sans text-sm">{a.job_description}</pre>}
              </div>
            )}
          </Card>
        </div>

        <div className="space-y-5">
          <Card className="p-5">
            <h2 className="font-semibold">Notes</h2>
            <TextareaField className="mt-3" label="Private notes" rows={6} maxLength={5000} value={notes ?? ""} onChange={(e) => setNotes(e.target.value)}
              hint="Contacts, interview prep, follow-up dates." />
            <Button className="mt-3" size="sm" disabled={notes === a.notes} loading={patch.isPending} onClick={() => patch.mutate({ notes: notes ?? "" })}>Save notes</Button>
          </Card>
          <Card className="p-5">
            <h2 className="flex items-center gap-2 font-semibold"><History className="h-4 w-4 text-brand-600" aria-hidden /> Status history</h2>
            {a.status_history.length ? (
              <ol className="mt-3 space-y-3 border-l border-line pl-4">
                {[...a.status_history].reverse().map((h, i) => (
                  <li key={i} className="relative text-sm">
                    <span className="absolute -left-[21px] top-1.5 h-2 w-2 rounded-full bg-brand-600" aria-hidden />
                    <span className="font-medium">{APPLICATION_STATUS[h.status]?.label ?? h.status}</span>
                    <span className="block text-xs text-muted">{new Date(h.at).toLocaleString()}</span>
                  </li>
                ))}
              </ol>
            ) : <p className="mt-3 text-sm text-muted">Status changes will appear here.</p>}
          </Card>
        </div>
      </div>
      {prepFor && <InterviewPrepModal analysisId={prepFor} onClose={() => setPrepFor(null)} />}
      {newLetter && <NewCoverLetterModal open applicationId={applicationId} onClose={() => setNewLetter(false)} />}
    </div>
  );
}

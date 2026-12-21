import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FilePen, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Alert, Badge, Button, Card, EmptyState, Modal, PageHeader, PageLoader, SelectField, useToast } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { shortDate } from "@/lib/format";
import type { Application, CoverLetter, CoverLetterSummary, JobAnalysisSummary } from "@/lib/types";

export function NewCoverLetterModal({ open, onClose, applicationId }: { open: boolean; onClose: () => void; applicationId?: string }) {
  const navigate = useNavigate();
  const qc = useQueryClient();
  const apps = useQuery({ queryKey: ["applications"], queryFn: () => api.get<Application[]>("/applications"), enabled: open });
  const jobs = useQuery({ queryKey: ["job-match", "list"], queryFn: () => api.get<JobAnalysisSummary[]>("/job-match"), enabled: open });
  const [appId, setAppId] = useState(applicationId ?? "");
  const [jobId, setJobId] = useState("");
  const [mode, setMode] = useState<"starter" | "blank">("starter");
  const create = useMutation({
    mutationFn: () => api.post<CoverLetter>("/cover-letters", {
      application_id: appId || null, job_analysis_id: jobId || null, starter: mode === "starter",
    }),
    onSuccess: (c) => {
      qc.invalidateQueries({ queryKey: ["cover-letters"] });
      qc.invalidateQueries({ queryKey: ["application-pack"] });
      navigate(`/app/cover-letters/${c.id}`);
    },
  });
  const appJobs = (jobs.data ?? []).filter((j) => !appId || j.application_id === appId);

  return (
    <Modal open={open} onClose={onClose} title="New cover letter"
      footer={<>
        <Button variant="secondary" onClick={onClose}>Cancel</Button>
        <Button loading={create.isPending} onClick={() => create.mutate()}>Create</Button>
      </>}>
      <div className="space-y-4">
        {create.error && <Alert>{errorMessage(create.error)}</Alert>}
        <SelectField label="For application" value={appId} onChange={(e) => { setAppId(e.target.value); setJobId(""); }}
          options={[{ value: "", label: "Not linked to an application" }, ...(apps.data ?? []).map((a) => ({ value: a.id, label: `${a.role} · ${a.company}` }))]} />
        <SelectField label="Use job analysis" value={jobId} onChange={(e) => setJobId(e.target.value)}
          hint={appId ? "Defaults to the latest analysis of this application." : "Highlights achievements that match the job."}
          options={[{ value: "", label: appId ? "Latest for this application" : "None" },
            ...appJobs.map((j) => ({ value: j.id, label: [j.title || "Untitled role", j.company].filter(Boolean).join(" · ") }))]} />
        <fieldset>
          <legend className="label">Start from</legend>
          <div className="grid gap-2 sm:grid-cols-2">
            {([["starter", "Starter draft", "Built only from facts in your Career DNA, with clear placeholders for what only you can say."],
              ["blank", "Blank letter", "Header and sign-off filled in; you write the body."]] as const).map(([v, t, d]) => (
              <label key={v} className={`cursor-pointer rounded-lg border p-3 ${mode === v ? "border-brand-500 bg-brand-50" : "border-line"}`}>
                <input type="radio" name="mode" className="sr-only" checked={mode === v} onChange={() => setMode(v)} />
                <span className="block text-sm font-medium">{t}</span>
                <span className="mt-0.5 block text-xs text-muted">{d}</span>
              </label>
            ))}
          </div>
        </fieldset>
      </div>
    </Modal>
  );
}

export function CoverLettersPage() {
  const qc = useQueryClient();
  const toast = useToast();
  const [creating, setCreating] = useState(false);
  const list = useQuery({ queryKey: ["cover-letters"], queryFn: () => api.get<CoverLetterSummary[]>("/cover-letters") });
  const apps = useQuery({ queryKey: ["applications"], queryFn: () => api.get<Application[]>("/applications") });
  const remove = useMutation({
    mutationFn: (id: string) => api.delete(`/cover-letters/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["cover-letters"] }),
    onError: (e) => toast(errorMessage(e), "error"),
  });
  const appName = (id: string | null) => {
    const a = apps.data?.find((x) => x.id === id);
    return a ? `${a.role} · ${a.company}` : "";
  };

  return (
    <div>
      <PageHeader icon={<FilePen className="h-6 w-6" />} title="Cover Letters" subtitle="Letters grounded in your Career DNA, ready to pair with a tailored resume."
        actions={<Button icon={<Plus className="h-4 w-4" />} onClick={() => setCreating(true)}>New cover letter</Button>} />
      {list.isLoading ? <PageLoader /> : !list.data?.length ? (
        <EmptyState icon={<FilePen className="h-8 w-8" />} title="No cover letters yet"
          body="Start from a draft built only from your confirmed achievements, then add why you want the role."
          action={<Button icon={<Plus className="h-4 w-4" />} onClick={() => setCreating(true)}>Create your first cover letter</Button>} />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {list.data.map((c) => (
            <Card key={c.id} className="flex flex-col p-4">
              <Link to={`/app/cover-letters/${c.id}`} className="font-semibold hover:text-brand-700">{c.title}</Link>
              <p className="mt-1 text-sm text-muted">{appName(c.application_id) || "Not linked to an application"}</p>
              <div className="mt-3 flex flex-wrap gap-1.5">
                {c.placeholders > 0 ? <Badge tone="amber">{c.placeholders} placeholder{c.placeholders > 1 ? "s" : ""} to fill</Badge> : <Badge tone="green">Ready to export</Badge>}
                {c.country_code && <Badge>{c.country_code}</Badge>}
              </div>
              <div className="mt-auto flex items-center justify-between pt-4 text-xs text-muted">
                <span>Updated {shortDate(c.updated_at)}</span>
                <button className="rounded p-1.5 hover:bg-red-50 hover:text-red-600" aria-label={`Delete ${c.title}`}
                  onClick={() => { if (confirm(`Delete “${c.title}”?`)) remove.mutate(c.id); }}>
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>
            </Card>
          ))}
        </div>
      )}
      {creating && <NewCoverLetterModal open onClose={() => setCreating(false)} />}
    </div>
  );
}

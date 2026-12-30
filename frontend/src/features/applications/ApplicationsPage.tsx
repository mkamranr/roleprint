import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { clsx } from "clsx";
import { Briefcase, Columns3, FileSearch, List, Pencil, Plus, Trash2 } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { useState, type FormEvent } from "react";
import { Alert, Badge, Button, Card, EmptyState, InputField, Modal, PageHeader, PageLoader, SelectField, TextareaField, useToast } from "@/components/ui";
import { ApiError, api, errorMessage } from "@/lib/api";
import { shortDate } from "@/lib/format";
import { APPLICATION_STATUS, COUNTRIES, countryFlag } from "@/lib/reference";
import type { Application, JobAnalysis, ResumeSummary } from "@/lib/types";
import { ApplicationBoard } from "./ApplicationBoard";

type View = "board" | "list";
const VIEW_KEY = "rp.applications.view";

function savedView(): View {
  try { return localStorage.getItem(VIEW_KEY) === "list" ? "list" : "board"; } catch { return "board"; }
}

type Draft = Omit<Application, "id" | "created_at" | "updated_at">;

const EMPTY: Draft = {
  company: "", role: "", country_code: "", status: "planned", applied_on: "", resume_id: null, job_description: "", notes: "",
};

function toDraft(a: Application): Draft {
  return {
    company: a.company, role: a.role, country_code: a.country_code, status: a.status, applied_on: a.applied_on,
    resume_id: a.resume_id, job_description: a.job_description, notes: a.notes,
  };
}

function ApplicationModal({ app, onClose }: { app: Application | "new"; onClose: () => void }) {
  const qc = useQueryClient();
  const [v, setV] = useState<Draft>(() => (app === "new" ? EMPTY : toDraft(app)));
  const [errors, setErrors] = useState<Record<string, string>>({});
  const resumes = useQuery({ queryKey: ["resumes", "active"], queryFn: () => api.get<ResumeSummary[]>("/resumes?status=active") });

  const save = useMutation({
    mutationFn: () => (app === "new" ? api.post("/applications", v) : api.patch(`/applications/${app.id}`, v)),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["applications"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      onClose();
    },
    onError: (e) => setErrors(e instanceof ApiError ? e.fieldErrors() : {}),
  });
  const set = <K extends keyof Draft>(k: K, val: Draft[K]) => setV((cur) => ({ ...cur, [k]: val }));
  const submit = (e: FormEvent) => { e.preventDefault(); save.mutate(); };

  return (
    <Modal open onClose={onClose} title={app === "new" ? "Track an application" : "Edit application"} wide
      footer={<>
        <Button variant="secondary" onClick={onClose}>Cancel</Button>
        <Button type="submit" form="app-form" loading={save.isPending}>Save</Button>
      </>}>
      <form id="app-form" onSubmit={submit} className="grid gap-4 sm:grid-cols-2" noValidate>
        {save.error && <div className="sm:col-span-2"><Alert>{errorMessage(save.error)}</Alert></div>}
        <InputField label="Company *" value={v.company} maxLength={200} onChange={(e) => set("company", e.target.value)} error={errors.company} />
        <InputField label="Role *" value={v.role} maxLength={200} onChange={(e) => set("role", e.target.value)} error={errors.role} />
        <SelectField label="Status" value={v.status} onChange={(e) => set("status", e.target.value)}
          options={Object.entries(APPLICATION_STATUS).map(([value, s]) => ({ value, label: s.label }))} />
        <InputField label="Applied on" type="date" value={v.applied_on} onChange={(e) => set("applied_on", e.target.value)} error={errors.applied_on} />
        <SelectField label="Country" value={v.country_code} onChange={(e) => set("country_code", e.target.value)}
          options={[{ value: "", label: "—" }, ...COUNTRIES.map((c) => ({ value: c.code, label: `${c.flag} ${c.name}` }))]} />
        <SelectField label="Resume used" value={v.resume_id ?? ""} onChange={(e) => set("resume_id", e.target.value || null)}
          options={[{ value: "", label: "—" }, ...(resumes.data ?? []).map((r) => ({ value: r.id, label: r.title }))]} />
        <TextareaField className="sm:col-span-2" label="Job description" rows={5} maxLength={20000} value={v.job_description}
          hint="Paste it now — Job Match Studio will use it to compare against your Career DNA."
          onChange={(e) => set("job_description", e.target.value)} />
        <TextareaField className="sm:col-span-2" label="Notes" rows={3} maxLength={5000} value={v.notes} onChange={(e) => set("notes", e.target.value)} />
      </form>
    </Modal>
  );
}

export function ApplicationsPage() {
  const qc = useQueryClient();
  const { data, isLoading } = useQuery({ queryKey: ["applications"], queryFn: () => api.get<Application[]>("/applications") });
  const [editing, setEditing] = useState<Application | "new" | null>(null);
  const [filter, setFilter] = useState("all");
  const [view, setViewState] = useState<View>(savedView);
  const setView = (v: View) => {
    setViewState(v);
    try { localStorage.setItem(VIEW_KEY, v); } catch { /* private mode: the choice just isn't remembered */ }
  };

  const navigate = useNavigate();
  const toast = useToast();
  const analyze = useMutation({
    mutationFn: (id: string) => api.post<JobAnalysis>("/job-match/analyze", { application_id: id }),
    onSuccess: (d) => {
      qc.invalidateQueries({ queryKey: ["job-match", "list"] });
      navigate(`/app/job-match?id=${d.id}`);
    },
    onError: (e) => toast(errorMessage(e), "error"),
  });

  const remove = useMutation({
    mutationFn: (id: string) => api.delete(`/applications/${id}`),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["applications"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });

  if (isLoading) return <PageLoader />;
  const apps = (data ?? []).filter((a) => filter === "all" || a.status === filter);

  return (
    <div>
      <PageHeader icon={<Briefcase className="h-6 w-6" />} title="Applications" subtitle="Keep track of where you've applied and which resume you used."
        actions={<Button icon={<Plus className="h-4 w-4" />} onClick={() => setEditing("new")}>Track application</Button>} />

      {!data?.length ? (
        <EmptyState icon={<Briefcase className="h-8 w-8" />} title="No applications yet"
          body="Track each role you apply for, with the resume version you sent."
          action={<Button icon={<Plus className="h-4 w-4" />} onClick={() => setEditing("new")}>Track your first application</Button>} />
      ) : (
        <>
          <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
            <div role="group" aria-label="View" className="inline-flex rounded-lg border border-line bg-white p-0.5 text-sm">
              {([["board", "Board", Columns3], ["list", "List", List]] as const).map(([v, label, Icon]) => (
                <button key={v} type="button" aria-pressed={view === v} onClick={() => setView(v)}
                  className={clsx("inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 font-medium",
                    view === v ? "bg-brand-600 text-white" : "text-slate-600 hover:bg-slate-100")}>
                  <Icon className="h-4 w-4" aria-hidden /> {label}
                </button>
              ))}
            </div>
            {view === "list" && (
              <SelectField className="w-full max-w-xs" label="Filter by status" value={filter} onChange={(e) => setFilter(e.target.value)}
                options={[{ value: "all", label: "All statuses" }, ...Object.entries(APPLICATION_STATUS).map(([value, s]) => ({ value, label: s.label }))]} />
            )}
          </div>
          {view === "board" ? <ApplicationBoard apps={data} /> : <Card className="relative overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="border-b border-line text-left text-xs uppercase tracking-wide text-muted">
                <tr>
                  <th className="px-4 py-3 font-medium">Company</th>
                  <th className="px-4 py-3 font-medium">Role</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                  <th className="px-4 py-3 font-medium">Applied</th>
                  <th className="px-4 py-3"><span className="sr-only">Actions</span></th>
                </tr>
              </thead>
              <tbody>
                {apps.map((a) => {
                  const s = APPLICATION_STATUS[a.status] ?? { label: a.status, tone: "slate" };
                  return (
                    <tr key={a.id} className="border-b border-line last:border-0 hover:bg-slate-50">
                      <td className="px-4 py-3 font-medium">{a.country_code && <span className="mr-1.5" aria-hidden>{countryFlag(a.country_code)}</span>}<Link to={`/app/applications/${a.id}`} className="hover:text-brand-700 hover:underline">{a.company}</Link></td>
                      <td className="px-4 py-3"><Link to={`/app/applications/${a.id}`} className="hover:text-brand-700">{a.role}</Link></td>
                      <td className="px-4 py-3"><Badge tone={s.tone}>{s.label}</Badge></td>
                      <td className="px-4 py-3 text-muted">{a.applied_on ? shortDate(a.applied_on) : "—"}</td>
                      <td className="px-4 py-3">
                        <div className="flex justify-end gap-1">
                          {a.job_description && (
                            <Button size="sm" variant="soft" icon={<FileSearch className="h-4 w-4" />}
                              loading={analyze.isPending && analyze.variables === a.id} onClick={() => analyze.mutate(a.id)}>
                              Analyze match
                            </Button>
                          )}
                          <button className="rounded p-1.5 text-muted hover:bg-slate-100" onClick={() => setEditing(a)} aria-label={`Edit ${a.company}`}><Pencil className="h-4 w-4" /></button>
                          <button className="rounded p-1.5 text-muted hover:bg-red-50 hover:text-red-600" aria-label={`Delete ${a.company}`}
                            onClick={() => { if (confirm(`Delete the application for ${a.role} at ${a.company}?`)) remove.mutate(a.id); }}>
                            <Trash2 className="h-4 w-4" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
                {!apps.length && <tr><td colSpan={5} className="px-4 py-6 text-center text-muted">No applications with this status.</td></tr>}
              </tbody>
            </table>
          </Card>}
        </>
      )}
      {editing && <ApplicationModal app={editing} onClose={() => setEditing(null)} />}
    </div>
  );
}

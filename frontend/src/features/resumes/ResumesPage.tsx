import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { clsx } from "clsx";
import { Archive, ArchiveRestore, CloudUpload, Copy, FilePlus2, FileText, MoreVertical, Pencil, Trash2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Alert, Badge, Button, EmptyState, InputField, Modal, PageHeader, PageLoader, useToast } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { shortDate } from "@/lib/format";
import { countryFlag, countryName } from "@/lib/reference";
import type { Resume, ResumeSummary } from "@/lib/types";
import { CreateResumeModal, useTemplates } from "./CreateResumeModal";

function RowMenu({ r, onRename }: { r: ResumeSummary; onRename: () => void }) {
  const qc = useQueryClient();
  const toast = useToast();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const h = (e: MouseEvent) => ref.current && !ref.current.contains(e.target as Node) && setOpen(false);
    document.addEventListener("mousedown", h);
    return () => document.removeEventListener("mousedown", h);
  }, []);
  const refresh = () => {
    qc.invalidateQueries({ queryKey: ["resumes"] });
    qc.invalidateQueries({ queryKey: ["dashboard"] });
  };
  const run = async (fn: () => Promise<unknown>, msg: string) => {
    setOpen(false);
    try {
      await fn();
      refresh();
      toast(msg);
    } catch (e) {
      toast(errorMessage(e), "error");
    }
  };
  return (
    <div className="relative" ref={ref}>
      <button className="rounded-md p-1.5 text-muted hover:bg-slate-100" aria-label={`Actions for ${r.title}`} aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen((o) => !o)}>
        <MoreVertical className="h-4 w-4" />
      </button>
      {open && (
        <div role="menu" className="absolute right-0 z-20 mt-1 w-48 rounded-lg border border-line bg-white p-1 shadow-lg">
          <button role="menuitem" className="flex w-full items-center gap-2 rounded-md px-3 py-2 text-sm hover:bg-slate-50" onClick={() => { setOpen(false); onRename(); }}>
            <Pencil className="h-4 w-4" /> Rename
          </button>
          <button role="menuitem" className="flex w-full items-center gap-2 rounded-md px-3 py-2 text-sm hover:bg-slate-50" onClick={() => run(() => api.post(`/resumes/${r.id}/duplicate`, {}), "Resume duplicated")}>
            <Copy className="h-4 w-4" /> Duplicate
          </button>
          <button role="menuitem" className="flex w-full items-center gap-2 rounded-md px-3 py-2 text-sm hover:bg-slate-50"
            onClick={() => run(() => api.patch(`/resumes/${r.id}`, { lock_version: r.lock_version, status: r.status === "active" ? "archived" : "active" }), r.status === "active" ? "Archived" : "Restored")}>
            {r.status === "active" ? <><Archive className="h-4 w-4" /> Archive</> : <><ArchiveRestore className="h-4 w-4" /> Unarchive</>}
          </button>
          <button role="menuitem" className="flex w-full items-center gap-2 rounded-md px-3 py-2 text-sm text-red-600 hover:bg-red-50"
            onClick={() => confirm(`Permanently delete “${r.title}” and all its versions?`) && run(() => api.delete(`/resumes/${r.id}`), "Resume deleted")}>
            <Trash2 className="h-4 w-4" /> Delete
          </button>
        </div>
      )}
    </div>
  );
}

function RenameModal({ resume, onClose }: { resume: ResumeSummary | null; onClose: () => void }) {
  const qc = useQueryClient();
  const [title, setTitle] = useState("");
  useEffect(() => setTitle(resume?.title ?? ""), [resume]);
  const m = useMutation({
    mutationFn: () => api.patch<Resume>(`/resumes/${resume!.id}`, { lock_version: resume!.lock_version, title }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["resumes"] });
      onClose();
    },
  });
  return (
    <Modal open={!!resume} onClose={onClose} title="Rename resume"
      footer={<><Button variant="secondary" onClick={onClose}>Cancel</Button><Button loading={m.isPending} disabled={!title.trim()} onClick={() => m.mutate()}>Save</Button></>}>
      {m.error && <div className="mb-3"><Alert>{errorMessage(m.error)}</Alert></div>}
      <InputField label="Resume name" value={title} maxLength={200} onChange={(e) => setTitle(e.target.value)} />
    </Modal>
  );
}

export function ResumesPage() {
  const [params, setParams] = useSearchParams();
  const [tab, setTab] = useState<"active" | "archived">("active");
  const [creating, setCreating] = useState(false);
  const [renaming, setRenaming] = useState<ResumeSummary | null>(null);
  const templates = useTemplates();
  const q = useQuery({ queryKey: ["resumes", tab], queryFn: () => api.get<ResumeSummary[]>(`/resumes?status=${tab}`) });
  const importOpen = params.get("import") === "1";
  const templateName = (slug: string) => templates.data?.find((t) => t.slug === slug)?.name ?? slug;

  return (
    <div>
      <PageHeader
        icon={<FileText className="h-6 w-6" />}
        title="My Resumes"
        subtitle="Every version is built from your Career DNA and keeps its own history."
        actions={
          <>
            <Button variant="secondary" icon={<CloudUpload className="h-4 w-4" />} onClick={() => setParams({ import: "1" })}>Import</Button>
            <Button icon={<FilePlus2 className="h-4 w-4" />} onClick={() => setCreating(true)}>New resume</Button>
          </>
        }
      />
      <div className="mb-4 flex gap-1 rounded-lg bg-white p-1 text-sm shadow-[var(--shadow-card)] ring-1 ring-line w-fit" role="tablist">
        {(["active", "archived"] as const).map((t) => (
          <button key={t} role="tab" aria-selected={tab === t} onClick={() => setTab(t)}
            className={clsx("rounded-md px-4 py-1.5 font-medium capitalize", tab === t ? "bg-brand-50 text-brand-700" : "text-muted hover:text-ink")}>
            {t}
          </button>
        ))}
      </div>
      {q.isLoading ? (
        <PageLoader />
      ) : !q.data?.length ? (
        <EmptyState
          icon={<FileText className="h-8 w-8" />}
          title={tab === "active" ? "No resumes yet" : "No archived resumes"}
          body={tab === "active" ? "Create a resume from your Career DNA. You can make as many targeted versions as you need." : undefined}
          action={tab === "active" ? <Button onClick={() => setCreating(true)}>Create your first resume</Button> : undefined}
        />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {q.data.map((r) => (
            <div key={r.id} className="card flex flex-col p-5">
              <div className="flex items-start justify-between gap-2">
                <Link to={`/app/resumes/${r.id}`} className="flex min-w-0 items-start gap-3">
                  <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-brand-600"><FileText className="h-5 w-5" /></span>
                  <span className="min-w-0">
                    <span className="block truncate font-semibold hover:text-brand-700">{r.title}</span>
                    <span className="block truncate text-sm text-muted">{r.target_role || "General purpose"}</span>
                  </span>
                </Link>
                <RowMenu r={r} onRename={() => setRenaming(r)} />
              </div>
              <div className="mt-4 flex flex-wrap gap-1.5">
                {r.target_country && <Badge tone="blue">{countryFlag(r.target_country)} {countryName(r.target_country)}</Badge>}
                <Badge>{templateName(r.template_slug)}</Badge>
                <Badge>v{r.latest_version_no}</Badge>
              </div>
              <div className="mt-auto flex items-center justify-between pt-4 text-xs text-muted">
                <span>Updated {shortDate(r.updated_at)}</span>
                <Link to={`/app/resumes/${r.id}`} className="font-medium text-brand-700 hover:underline">Open editor</Link>
              </div>
            </div>
          ))}
        </div>
      )}
      <CreateResumeModal open={creating} onClose={() => setCreating(false)} />
      <RenameModal resume={renaming} onClose={() => setRenaming(null)} />
      <Modal open={importOpen} onClose={() => setParams({})} title="Import an existing resume"
        footer={<><Button variant="secondary" onClick={() => setParams({})}>Close</Button><Button onClick={() => { setParams({}); setCreating(true); }}>Create from Career DNA instead</Button></>}>
        <div className="space-y-3 text-sm">
          <Alert tone="blue">Resume import (DOCX, text-based PDF and TXT) is coming in the next release.</Alert>
          <p className="text-muted">
            When it arrives, Roleprint will extract your sections, show each detected value with a confidence indicator, and ask you to confirm uncertain
            dates, employers and titles before anything is saved to your Career DNA. Scanned (image-only) PDFs will be detected and explained.
          </p>
          <p className="text-muted">Until then, you can add your history in <Link to="/app/profile" className="font-medium text-brand-700">My Career Profile</Link> or import a Roleprint profile JSON from Settings.</p>
        </div>
      </Modal>
    </div>
  );
}

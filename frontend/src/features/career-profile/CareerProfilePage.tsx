import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BriefcaseBusiness, CheckCircle2, ChevronDown, ChevronUp, CircleUserRound, Info, Layers, MoreVertical, Pencil, Plus, Trash2, X } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { Alert, Badge, Button, Card, InputField, Modal, PageLoader, ProgressRing, TextareaField, useToast } from "@/components/ui";
import { ApiError, api, errorMessage } from "@/lib/api";
import { duration, fmtRange } from "@/lib/format";
import type { EntryKind, Experience, FullProfile, ProfileCore } from "@/lib/types";
import { EntryModal } from "./EntryModal";
import { KINDS } from "./entryConfig";

type AnyEntry = { id: string } & Record<string, unknown>;

function useProfile() {
  return useQuery({ queryKey: ["profile"], queryFn: () => api.get<FullProfile>("/profile") });
}

function EntryMenu({ kind, entry, index, list, onEdit }: { kind: EntryKind; entry: AnyEntry; index: number; list: AnyEntry[]; onEdit: () => void }) {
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
    qc.invalidateQueries({ queryKey: ["profile"] });
    qc.invalidateQueries({ queryKey: ["dashboard"] });
  };
  const reorder = async (dir: -1 | 1) => {
    setOpen(false);
    const ids = list.map((e) => e.id);
    const j = index + dir;
    [ids[index], ids[j]] = [ids[j]!, ids[index]!];
    try {
      await api.post(`/profile/${kind}/reorder`, { ids });
      refresh();
    } catch (e) {
      toast(errorMessage(e), "error");
    }
  };
  const remove = async () => {
    setOpen(false);
    if (!confirm("Delete this entry from your Career DNA? Existing resumes keep their own copy.")) return;
    try {
      await api.delete(`/profile/${kind}/${entry.id}`);
      refresh();
      toast("Entry deleted");
    } catch (e) {
      toast(errorMessage(e), "error");
    }
  };
  return (
    <div className="relative" ref={ref}>
      <button className="rounded-md p-1.5 text-muted hover:bg-slate-100" aria-label="Entry actions" aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen((o) => !o)}>
        <MoreVertical className="h-4 w-4" />
      </button>
      {open && (
        <div role="menu" className="absolute right-0 z-20 mt-1 w-40 rounded-lg border border-line bg-white p-1 shadow-lg">
          <button role="menuitem" className="flex w-full items-center gap-2 rounded-md px-3 py-2 text-sm hover:bg-slate-50" onClick={() => { setOpen(false); onEdit(); }}><Pencil className="h-4 w-4" /> Edit</button>
          {index > 0 && <button role="menuitem" className="flex w-full items-center gap-2 rounded-md px-3 py-2 text-sm hover:bg-slate-50" onClick={() => reorder(-1)}><ChevronUp className="h-4 w-4" /> Move up</button>}
          {index < list.length - 1 && <button role="menuitem" className="flex w-full items-center gap-2 rounded-md px-3 py-2 text-sm hover:bg-slate-50" onClick={() => reorder(1)}><ChevronDown className="h-4 w-4" /> Move down</button>}
          <button role="menuitem" className="flex w-full items-center gap-2 rounded-md px-3 py-2 text-sm text-red-600 hover:bg-red-50" onClick={remove}><Trash2 className="h-4 w-4" /> Delete</button>
        </div>
      )}
    </div>
  );
}

function SectionCard({ title, action, children }: { title: string; action?: ReactNode; children: ReactNode }) {
  return (
    <Card className="p-5">
      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-lg font-semibold">{title}</h2>
        {action}
      </div>
      {children}
    </Card>
  );
}

function ProfileCoreModal({ open, profile, onClose }: { open: boolean; profile: ProfileCore; onClose: () => void }) {
  const qc = useQueryClient();
  const [v, setV] = useState(profile);
  const [errs, setErrs] = useState<Record<string, string>>({});
  useEffect(() => { if (open) { setV(profile); setErrs({}); } }, [open, profile]);
  const m = useMutation({
    mutationFn: () => {
      // eslint-disable-next-line @typescript-eslint/no-unused-vars
      const { updated_at, ...body } = v;
      return api.patch<FullProfile>("/profile", body);
    },
    onSuccess: (data) => {
      qc.setQueryData(["profile"], data);
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      onClose();
    },
    onError: (e) => setErrs(e instanceof ApiError ? e.fieldErrors() : {}),
  });
  const set = (k: keyof ProfileCore, val: string) => setV((c) => ({ ...c, [k]: val }));
  const submit = (e: FormEvent) => { e.preventDefault(); m.mutate(); };
  return (
    <Modal open={open} onClose={onClose} title="Edit profile & summary" wide
      footer={<><Button variant="secondary" onClick={onClose}>Cancel</Button><Button type="submit" form="core-form" loading={m.isPending}>Save</Button></>}>
      <form id="core-form" onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        {m.error && <div className="sm:col-span-2"><Alert>{errorMessage(m.error)}</Alert></div>}
        <InputField label="Full name" value={v.full_name} maxLength={200} onChange={(e) => set("full_name", e.target.value)} error={errs.full_name} />
        <InputField label="Professional headline" placeholder="e.g. Senior AI Engineer" value={v.headline} maxLength={200} onChange={(e) => set("headline", e.target.value)} error={errs.headline} />
        <TextareaField className="sm:col-span-2" label="Professional summary" rows={5} maxLength={3000} showCount value={v.summary} onChange={(e) => set("summary", e.target.value)} error={errs.summary}
          hint="2–4 sentences: your focus, experience level and the value you bring. Only claims you can back up." />
        <InputField label="Email" type="email" value={v.email} maxLength={320} onChange={(e) => set("email", e.target.value)} error={errs.email} />
        <InputField label="Phone" value={v.phone} maxLength={60} onChange={(e) => set("phone", e.target.value)} error={errs.phone} />
        <InputField label="Location" placeholder="City, Country" value={v.location} maxLength={200} onChange={(e) => set("location", e.target.value)} error={errs.location} />
        <InputField label="LinkedIn" placeholder="linkedin.com/in/…" value={v.linkedin} maxLength={500} onChange={(e) => set("linkedin", e.target.value)} error={errs.linkedin} />
        <InputField label="GitHub" placeholder="github.com/…" value={v.github} maxLength={500} onChange={(e) => set("github", e.target.value)} error={errs.github} />
        <InputField label="Portfolio / website" value={v.website} maxLength={500} onChange={(e) => set("website", e.target.value)} error={errs.website} />
        <p className="text-xs text-muted sm:col-span-2">
          Roleprint never asks for date of birth, photo, marital status or nationality by default. Add such details only if a specific employer or market requires them.
        </p>
      </form>
    </Modal>
  );
}

function ExperienceCard({ e, index, list, onEdit }: { e: Experience; index: number; list: Experience[]; onEdit: () => void }) {
  return (
    <div className="flex gap-4 rounded-xl border border-line p-4">
      <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-brand-600">
        <Layers className="h-5 w-5" />
      </span>
      <div className="min-w-0 flex-1">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <p className="font-semibold">{e.title}</p>
            <p className="text-sm text-slate-700">{e.employer}{e.location && <span className="text-muted"> · {e.location}</span>}</p>
            <p className="text-xs text-muted">
              {fmtRange(e.start_date, e.end_date, e.is_current) || "Dates not set"}
              {e.start_date && <> · {duration(e.start_date, e.end_date, e.is_current)}</>}
            </p>
          </div>
          <div className="flex items-center gap-1">
            {e.is_current && <Badge tone="green">Current</Badge>}
            <EntryMenu kind="experiences" entry={e as unknown as AnyEntry} index={index} list={list as unknown as AnyEntry[]} onEdit={onEdit} />
          </div>
        </div>
        {e.bullets.length > 0 && (
          <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-slate-700">
            {e.bullets.map((b, i) => (
              <li key={b.id ?? i}>
                {b.text}
                {(b.metric || b.evidence_note) && (
                  <span className="ml-1 inline-flex items-center gap-1 align-middle text-xs text-emerald-700" title={b.evidence_note || undefined}>
                    <CheckCircle2 className="h-3 w-3" aria-hidden /> evidence noted
                  </span>
                )}
              </li>
            ))}
          </ul>
        )}
        {e.technologies.length > 0 && (
          <div className="mt-2 flex flex-wrap gap-1.5">{e.technologies.map((t) => <span key={t} className="chip">{t}</span>)}</div>
        )}
      </div>
    </div>
  );
}

function CompactRow({ label, children, onEdit }: { label: string; children: ReactNode; onEdit: () => void }) {
  return (
    <div className="flex flex-wrap items-start gap-x-6 gap-y-2 border-t border-line py-3.5 first:border-t-0">
      <p className="w-28 shrink-0 text-sm font-semibold">{label}</p>
      <div className="min-w-0 flex-1 text-sm">{children}</div>
      <Button size="sm" variant="secondary" onClick={onEdit}>Edit</Button>
    </div>
  );
}

/** "Remove several": pick entries with checkboxes and delete them in one request (skills and languages). */
function useBulkRemove(kind: "skills" | "languages") {
  const qc = useQueryClient();
  const toast = useToast();
  const [selecting, setSelecting] = useState(false);
  const [picked, setPicked] = useState<Set<string>>(new Set());
  const noun = KINDS[kind].noun;
  const run = useMutation({
    mutationFn: () => api.post<{ removed: number }>(`/profile/${kind}/delete-selected`, { ids: [...picked] }),
    onSuccess: (d) => {
      qc.invalidateQueries({ queryKey: ["profile"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      toast(`Removed ${d.removed} ${noun}${d.removed === 1 ? "" : "s"}.`);
      setPicked(new Set());
      setSelecting(false);
    },
    onError: (e) => toast(errorMessage(e), "error"),
  });
  const toggle = (id: string) => setPicked((cur) => {
    const n = new Set(cur);
    if (n.has(id)) n.delete(id); else n.add(id);
    return n;
  });
  const stop = () => { setSelecting(false); setPicked(new Set()); };
  const remove = () => {
    if (confirm(`Remove ${picked.size} ${noun}${picked.size === 1 ? "" : "s"} from your Career DNA? Existing resumes keep their own copy.`)) run.mutate();
  };
  const bar = selecting ? (
    <span className="flex items-center gap-1.5">
      <Button size="sm" variant="danger" disabled={!picked.size} loading={run.isPending} onClick={remove}>Remove {picked.size || ""} selected</Button>
      <Button size="sm" variant="ghost" onClick={stop}>Cancel</Button>
    </span>
  ) : (
    <Button size="sm" variant="ghost" icon={<Trash2 className="h-4 w-4" />} onClick={() => setSelecting(true)}>Remove several</Button>
  );
  const box = (id: string, label: string) => selecting && (
    <input type="checkbox" className="h-4 w-4" checked={picked.has(id)} onChange={() => toggle(id)} aria-label={`Select ${label}`} />
  );
  return { selecting, bar, box };
}

function GenericList({ kind, list, onEdit, onAdd }: { kind: EntryKind; list: AnyEntry[]; onEdit: (e: AnyEntry) => void; onAdd: () => void }) {
  const def = KINDS[kind];
  const bulk = useBulkRemove(kind === "languages" ? "languages" : "skills");
  const canBulk = kind === "languages" && list.length > 1;
  return (
    <SectionCard title={def.title} action={
      <span className="flex items-center gap-1">
        {canBulk && bulk.bar}
        {!bulk.selecting && <Button size="sm" variant="ghost" icon={<Plus className="h-4 w-4" />} onClick={onAdd}>Add</Button>}
      </span>
    }>
      {list.length === 0 ? (
        <p className="text-sm text-muted">No {def.title.toLowerCase()} yet.</p>
      ) : (
        <ul className="divide-y divide-line">
          {list.map((e, i) => {
            const dates = fmtRange(String(e.start_date ?? e.issue_date ?? ""), String(e.end_date ?? e.date ?? ""));
            return (
              <li key={e.id} className="flex items-center gap-3 py-2.5">
                {canBulk && bulk.box(e.id, String(def.primary(e)))}
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium">{def.primary(e)}</p>
                  <p className="truncate text-xs text-muted">{[def.secondary(e), dates].filter(Boolean).join(" · ")}</p>
                </div>
                {!(canBulk && bulk.selecting) && <EntryMenu kind={kind} entry={e} index={i} list={list} onEdit={() => onEdit(e)} />}
              </li>
            );
          })}
        </ul>
      )}
    </SectionCard>
  );
}

function SkillsManager({ open, profile, onClose, onEdit }: { open: boolean; profile: FullProfile; onClose: () => void; onEdit: (e: AnyEntry | null) => void }) {
  const qc = useQueryClient();
  const toast = useToast();
  const remove = async (id: string) => {
    try {
      await api.delete(`/profile/skills/${id}`);
      qc.invalidateQueries({ queryKey: ["profile"] });
    } catch (e) {
      toast(errorMessage(e), "error");
    }
  };
  const bulk = useBulkRemove("skills");
  return (
    <Modal open={open} onClose={onClose} title="Skills" footer={<><Button variant="secondary" onClick={onClose}>Done</Button><Button icon={<Plus className="h-4 w-4" />} onClick={() => onEdit(null)}>Add skill</Button></>}>
      {profile.skills.length === 0 ? <p className="text-sm text-muted">No skills yet.</p> : (
        <>
        {profile.skills.length > 1 && <div className="mb-2 flex justify-end">{bulk.bar}</div>}
        <ul className="divide-y divide-line">
          {profile.skills.map((s) => {
            const evidence = s.evidence_experience_ids.length + s.evidence_project_ids.length;
            return (
              <li key={s.id} className="flex items-center gap-2 py-2">
                {bulk.box(s.id, s.name)}
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-medium">{s.name} {s.proficiency && <span className="text-xs font-normal capitalize text-muted">· {s.proficiency}</span>}</p>
                  <p className="text-xs text-muted">{s.category || "Uncategorised"} · {evidence ? `${evidence} evidence link${evidence > 1 ? "s" : ""}` : "no evidence linked"}</p>
                </div>
                {!bulk.selecting && <>
                  <button className="rounded p-1.5 text-muted hover:bg-slate-100" aria-label={`Edit ${s.name}`} onClick={() => onEdit(s as unknown as AnyEntry)}><Pencil className="h-4 w-4" /></button>
                  <button className="rounded p-1.5 text-muted hover:bg-red-50 hover:text-red-600" aria-label={`Delete ${s.name}`} onClick={() => remove(s.id)}><X className="h-4 w-4" /></button>
                </>}
              </li>
            );
          })}
        </ul>
        </>
      )}
    </Modal>
  );
}

export function CareerProfilePage() {
  const { data, isLoading } = useProfile();
  const [coreOpen, setCoreOpen] = useState(false);
  const [skillsOpen, setSkillsOpen] = useState(false);
  const [editing, setEditing] = useState<{ kind: EntryKind; entry: AnyEntry | null } | null>(null);
  const [bannerHidden, setBannerHidden] = useState(false);
  if (isLoading || !data) return <PageLoader />;

  const p = data.profile;
  const score = data.completeness.score;
  const pending = data.completeness.checks.filter((c) => !c.done);
  const open = (kind: EntryKind, entry: AnyEntry | null = null) => setEditing({ kind, entry });
  const list = (k: EntryKind) => data[k] as unknown as AnyEntry[];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <span className="flex h-14 w-14 items-center justify-center rounded-full bg-brand-50 text-brand-600"><CircleUserRound className="h-7 w-7" /></span>
          <div>
            <h1 className="text-2xl font-bold tracking-tight">My Career Profile</h1>
            <p className="text-sm text-muted">Your Career DNA — the single source of truth for every resume.</p>
          </div>
        </div>
        <div className="flex items-center gap-3">
          <ProgressRing value={score} size={72} stroke={7} label={`Profile ${score}% complete`} />
          <p className="text-sm font-medium leading-tight">Profile<br />Complete</p>
        </div>
      </div>

      {!bannerHidden && (score >= 80 ? (
        <div className="flex items-center gap-3 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900" role="status">
          <CheckCircle2 className="h-5 w-5 text-emerald-600" aria-hidden />
          <span className="flex-1 font-medium">Your profile is complete and ready to use.</span>
          <button className="rounded p-1 hover:bg-emerald-100" onClick={() => setBannerHidden(true)} aria-label="Dismiss"><X className="h-4 w-4" /></button>
        </div>
      ) : (
        <div className="rounded-xl border border-brand-100 bg-brand-50/60 px-4 py-3 text-sm" role="status">
          <p className="flex items-center gap-2 font-medium text-brand-900"><Info className="h-4 w-4" /> Next steps to strengthen your profile</p>
          <ul className="mt-1.5 list-disc space-y-0.5 pl-6 text-slate-700">{pending.slice(0, 4).map((c) => <li key={c.key}>{c.hint}</li>)}</ul>
        </div>
      ))}

      <SectionCard title="Professional Summary" action={<Button size="sm" variant="secondary" onClick={() => setCoreOpen(true)}>Edit</Button>}>
        <div className="mb-3 flex flex-wrap gap-x-4 gap-y-1 text-sm text-muted">
          <span className="font-medium text-ink">{p.full_name || "Add your name"}</span>
          {p.headline && <span>{p.headline}</span>}
          {p.email && <span>{p.email}</span>}
          {p.phone && <span>{p.phone}</span>}
          {p.location && <span>{p.location}</span>}
        </div>
        {p.summary ? <p className="whitespace-pre-line text-sm leading-relaxed text-slate-700">{p.summary}</p>
          : <p className="text-sm text-muted">No summary yet. A short summary helps every resume you create.</p>}
      </SectionCard>

      <SectionCard title="Experience" action={<button className="text-sm font-medium text-brand-700 hover:underline" onClick={() => open("experiences")}>Add Experience</button>}>
        {data.experiences.length === 0 ? (
          <div className="flex flex-col items-center rounded-xl border border-dashed border-line py-8 text-center">
            <BriefcaseBusiness className="h-7 w-7 text-brand-600" />
            <p className="mt-2 font-medium">Add your first role</p>
            <p className="text-sm text-muted">Include what you personally achieved — you'll reuse it in every resume.</p>
            <Button size="sm" className="mt-3" onClick={() => open("experiences")}>Add experience</Button>
          </div>
        ) : (
          <div className="space-y-3">
            {data.experiences.map((e, i) => <ExperienceCard key={e.id} e={e} index={i} list={data.experiences} onEdit={() => open("experiences", e as unknown as AnyEntry)} />)}
          </div>
        )}
      </SectionCard>

      <Card className="px-5 py-2">
        <CompactRow label="Skills" onEdit={() => setSkillsOpen(true)}>
          {data.skills.length ? <div className="flex flex-wrap gap-1.5">{data.skills.map((s) => <span key={s.id} className="chip">{s.name}</span>)}</div> : <span className="text-muted">No skills yet</span>}
        </CompactRow>
        <CompactRow label="Education" onEdit={() => (data.education[0] ? open("education", data.education[0] as unknown as AnyEntry) : open("education"))}>
          {data.education.length ? data.education.map((e) => (
            <p key={e.id}>{[e.qualification, e.field_of_study].filter(Boolean).join(" ")}{e.institution && `, ${e.institution}`} <span className="text-muted">{fmtRange(e.start_date, e.end_date)}</span></p>
          )) : <span className="text-muted">No education yet</span>}
        </CompactRow>
        <CompactRow label="Projects" onEdit={() => (data.projects[0] ? open("projects", data.projects[0] as unknown as AnyEntry) : open("projects"))}>
          {data.projects.length ? data.projects.map((x) => x.name).join(", ") : <span className="text-muted">No projects yet</span>}
        </CompactRow>
      </Card>

      <div className="grid gap-5 lg:grid-cols-2">
        <GenericList kind="education" list={list("education")} onAdd={() => open("education")} onEdit={(e) => open("education", e)} />
        <GenericList kind="projects" list={list("projects")} onAdd={() => open("projects")} onEdit={(e) => open("projects", e)} />
        <GenericList kind="certifications" list={list("certifications")} onAdd={() => open("certifications")} onEdit={(e) => open("certifications", e)} />
        <GenericList kind="languages" list={list("languages")} onAdd={() => open("languages")} onEdit={(e) => open("languages", e)} />
        <GenericList kind="awards" list={list("awards")} onAdd={() => open("awards")} onEdit={(e) => open("awards", e)} />
        <GenericList kind="volunteering" list={list("volunteering")} onAdd={() => open("volunteering")} onEdit={(e) => open("volunteering", e)} />
        <GenericList kind="publications" list={list("publications")} onAdd={() => open("publications")} onEdit={(e) => open("publications", e)} />
      </div>

      <ProfileCoreModal open={coreOpen} profile={p} onClose={() => setCoreOpen(false)} />
      <SkillsManager open={skillsOpen && !editing} profile={data} onClose={() => setSkillsOpen(false)} onEdit={(e) => setEditing({ kind: "skills", entry: e })} />
      {editing && <EntryModal kind={editing.kind} entry={editing.entry} profile={data} onClose={() => setEditing(null)} />}
    </div>
  );
}

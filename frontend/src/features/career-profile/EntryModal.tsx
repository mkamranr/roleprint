import { useMutation, useQueryClient } from "@tanstack/react-query";
import { clsx } from "clsx";
import { ChevronDown, ChevronUp, Lightbulb, Plus, Trash2 } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { Alert, Button, InputField, Modal, SelectField, TagInput, TextareaField } from "@/components/ui";
import { ApiError, api, errorMessage } from "@/lib/api";
import type { Bullet, FullProfile } from "@/lib/types";
import { KINDS, type KindDef } from "./entryConfig";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type Values = Record<string, any>;

/** Evidence-first achievement builder: text, plus optional metric and evidence note. */
function BulletsEditor({ bullets, onChange }: { bullets: Bullet[]; onChange: (b: Bullet[]) => void }) {
  const [open, setOpen] = useState<number | null>(null);
  const set = (i: number, patch: Partial<Bullet>) => onChange(bullets.map((b, j) => (j === i ? { ...b, ...patch } : b)));
  const move = (i: number, d: -1 | 1) => {
    const j = i + d;
    if (j < 0 || j >= bullets.length) return;
    const out = [...bullets];
    [out[i], out[j]] = [out[j]!, out[i]!];
    onChange(out);
  };
  return (
    <div>
      <p className="label">Achievements</p>
      <div className="mb-2 flex gap-2 rounded-lg bg-brand-50/60 p-3 text-xs text-brand-900">
        <Lightbulb className="h-4 w-4 shrink-0 text-brand-600" aria-hidden />
        <span>
          A helpful shape is <b>Action + Scope + Method + Result</b>: what you personally did, how big it was, how you did it, and what changed.
          If you don't have a number, describe scale, quality or time saved — never invent metrics.
        </span>
      </div>
      <ul className="space-y-2">
        {bullets.map((b, i) => (
          <li key={i} className="rounded-lg border border-line p-2">
            <div className="flex items-start gap-1">
              <textarea
                aria-label={`Achievement ${i + 1}`}
                className="input min-h-[44px] flex-1 resize-y"
                rows={2}
                maxLength={600}
                value={b.text}
                placeholder="e.g. Rebuilt the onboarding flow with the design team, cutting support tickets by a third."
                onChange={(e) => set(i, { text: e.target.value })}
              />
              <div className="flex flex-col">
                <button type="button" className="rounded p-1 text-muted hover:bg-slate-100 disabled:opacity-30" disabled={i === 0} onClick={() => move(i, -1)} aria-label="Move up"><ChevronUp className="h-4 w-4" /></button>
                <button type="button" className="rounded p-1 text-muted hover:bg-slate-100 disabled:opacity-30" disabled={i === bullets.length - 1} onClick={() => move(i, 1)} aria-label="Move down"><ChevronDown className="h-4 w-4" /></button>
              </div>
              <button type="button" className="rounded p-1 text-muted hover:bg-red-50 hover:text-red-600" onClick={() => onChange(bullets.filter((_, j) => j !== i))} aria-label="Remove achievement">
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
            <button type="button" className="mt-1 text-xs font-medium text-brand-700 hover:underline" onClick={() => setOpen(open === i ? null : i)} aria-expanded={open === i}>
              {open === i ? "Hide" : b.metric || b.evidence_note ? "Edit" : "Add"} result & evidence
            </button>
            {open === i && (
              <div className="mt-2 grid gap-2 sm:grid-cols-2">
                <InputField label="Measurable result (if known)" placeholder="e.g. 35% faster" value={b.metric} maxLength={200} onChange={(e) => set(i, { metric: e.target.value })} />
                <InputField label="Evidence / how you'd explain it" placeholder="e.g. Jira dashboard, release notes" value={b.evidence_note} maxLength={1000} onChange={(e) => set(i, { evidence_note: e.target.value })} />
              </div>
            )}
          </li>
        ))}
      </ul>
      {bullets.length < 30 && (
        <Button type="button" size="sm" variant="ghost" className="mt-2" icon={<Plus className="h-4 w-4" />}
          onClick={() => { onChange([...bullets, { text: "", metric: "", evidence_note: "" }]); setOpen(null); }}>
          Add achievement
        </Button>
      )}
    </div>
  );
}

function EvidencePicker({ profile, values, onChange }: { profile: FullProfile; values: Values; onChange: (v: Values) => void }) {
  const toggle = (key: "evidence_experience_ids" | "evidence_project_ids", id: string) => {
    const cur: string[] = values[key] ?? [];
    onChange({ ...values, [key]: cur.includes(id) ? cur.filter((x) => x !== id) : [...cur, id] });
  };
  if (!profile.experiences.length && !profile.projects.length) return null;
  return (
    <fieldset>
      <legend className="label">Where did you use this skill?</legend>
      <p className="mb-2 text-xs text-muted">Linking evidence helps Roleprint tell supported skills from unsupported claims.</p>
      <div className="max-h-44 space-y-1 overflow-y-auto rounded-lg border border-line p-2">
        {profile.experiences.map((e) => (
          <label key={e.id} className="flex items-center gap-2 rounded px-1 py-1 text-sm hover:bg-slate-50">
            <input type="checkbox" className="h-4 w-4" checked={(values.evidence_experience_ids ?? []).includes(e.id)} onChange={() => toggle("evidence_experience_ids", e.id)} />
            {e.title} <span className="text-muted">· {e.employer}</span>
          </label>
        ))}
        {profile.projects.map((p) => (
          <label key={p.id} className="flex items-center gap-2 rounded px-1 py-1 text-sm hover:bg-slate-50">
            <input type="checkbox" className="h-4 w-4" checked={(values.evidence_project_ids ?? []).includes(p.id)} onChange={() => toggle("evidence_project_ids", p.id)} />
            {p.name} <span className="text-muted">· project</span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}

export function EntryModal({
  kind,
  entry,
  profile,
  onClose,
}: {
  kind: KindDef["kind"] | null;
  entry: Values | null;
  profile: FullProfile;
  onClose: () => void;
}) {
  const qc = useQueryClient();
  const def = kind ? KINDS[kind] : null;
  const [values, setValues] = useState<Values>({});
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  useEffect(() => {
    if (!def) return;
    const base: Values = { ...def.empty };
    if (entry) for (const k of Object.keys(def.empty)) base[k] = entry[k] ?? def.empty[k];
    if (kind === "experiences") base.bullets = (entry?.bullets ?? []).map((b: Bullet) => ({ text: b.text, metric: b.metric, evidence_note: b.evidence_note }));
    setValues(base);
    setFieldErrors({});
  }, [def, entry, kind]);

  const save = useMutation({
    mutationFn: () => {
      const body: Values = {};
      for (const k of Object.keys(def!.empty)) body[k] = values[k];
      if (kind === "experiences") body.bullets = (values.bullets as Bullet[]).filter((b) => b.text.trim());
      return entry ? api.patch(`/profile/${kind}/${entry.id}`, body) : api.post(`/profile/${kind}`, body);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["profile"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      onClose();
    },
    onError: (e) => setFieldErrors(e instanceof ApiError ? e.fieldErrors() : {}),
  });
  const remove = useMutation({
    mutationFn: () => api.delete(`/profile/${kind}/${entry!.id}`),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["profile"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      onClose();
    },
  });

  if (!def) return null;
  const submit = (e: FormEvent) => {
    e.preventDefault();
    save.mutate();
  };
  const set = (k: string, v: unknown) => setValues((cur) => ({ ...cur, [k]: v }));

  return (
    <Modal
      open
      onClose={onClose}
      title={`${entry ? "Edit" : "Add"} ${def.noun}`}
      wide={kind === "experiences"}
      footer={
        <>
          {entry && (
            <Button variant="ghost" className="mr-auto text-red-600 hover:bg-red-50" icon={<Trash2 className="h-4 w-4" />} loading={remove.isPending}
              onClick={() => { if (confirm(`Delete this ${def.noun} from your Career DNA? Existing resumes keep their own copy.`)) remove.mutate(); }}>
              Delete
            </Button>
          )}
          <Button variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" form="entry-form" loading={save.isPending}>Save</Button>
        </>
      }
    >
      <form id="entry-form" onSubmit={submit} className="grid grid-cols-2 gap-4" noValidate>
        {(save.error || remove.error) && <div className="col-span-2"><Alert>{errorMessage(save.error ?? remove.error)}</Alert></div>}
        {def.fields.map((f) => {
          const cls = clsx(f.half ? "col-span-2 sm:col-span-1" : "col-span-2");
          const err = fieldErrors[f.key] || (f.key === "end_date" ? fieldErrors[""] : undefined);
          if (f.type === "checkbox")
            return (
              <label key={f.key} className={clsx(cls, "flex items-center gap-2 text-sm")}>
                <input type="checkbox" className="h-4 w-4" checked={!!values[f.key]} onChange={(e) => set(f.key, e.target.checked)} />
                {f.label}
              </label>
            );
          if (f.type === "textarea")
            return <TextareaField key={f.key} className={cls} label={f.label} hint={f.hint} value={values[f.key] ?? ""} maxLength={f.maxLength} onChange={(e) => set(f.key, e.target.value)} error={err} rows={3} />;
          if (f.type === "tags")
            return <div key={f.key} className={cls}><TagInput label={f.label} value={values[f.key] ?? []} onChange={(v) => set(f.key, v)} /></div>;
          if (f.type === "select")
            return <SelectField key={f.key} className={cls} label={f.label} value={values[f.key] ?? ""} options={f.options ?? []} onChange={(e) => set(f.key, e.target.value)} error={err} />;
          const disabled = f.key === "end_date" && kind === "experiences" && values.is_current;
          return (
            <InputField
              key={f.key}
              className={cls}
              label={f.label + (f.required ? " *" : "")}
              required={f.required}
              type={f.type === "url" ? "url" : "text"}
              placeholder={disabled ? "Present" : f.placeholder ?? (f.type === "date" ? "YYYY-MM" : undefined)}
              maxLength={f.type === "date" ? 7 : f.maxLength}
              disabled={disabled}
              value={disabled ? "" : values[f.key] ?? ""}
              onChange={(e) => set(f.key, e.target.value)}
              error={err}
              hint={f.hint}
            />
          );
        })}
        {kind === "experiences" && (
          <div className="col-span-2">
            <BulletsEditor bullets={values.bullets ?? []} onChange={(b) => set("bullets", b)} />
          </div>
        )}
        {kind === "skills" && (
          <div className="col-span-2">
            <EvidencePicker profile={profile} values={values} onChange={setValues} />
          </div>
        )}
      </form>
    </Modal>
  );
}

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { clsx } from "clsx";
import { ArrowLeftRight, CloudUpload, FileText, Info, Trash2, UploadCloud } from "lucide-react";
import { useMemo, useRef, useState, type DragEvent, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { Alert, Badge, Button, Card, PageHeader, Spinner, useToast } from "@/components/ui";
import { ApiError, api, errorMessage } from "@/lib/api";
import { shortDate } from "@/lib/format";
import type { Confidence, FullProfile, ImportConfirmResult, ImportDetail, ImportEntry, ImportSummary, ParsedResume } from "@/lib/types";

/* ------------------------------------------------------------------ review model */
type EntryKindKey = "experiences" | "education" | "projects" | "certifications" | "languages" | "awards" | "publications" | "volunteering";

interface FieldSpec { key: string; label: string; half?: boolean; placeholder?: string }

const ENTRY_KINDS: { key: EntryKindKey; title: string; noun: string; required: string[]; fields: FieldSpec[] }[] = [
  {
    key: "experiences", title: "Experience", noun: "role", required: ["title", "employer"],
    fields: [
      { key: "title", label: "Job title", half: true }, { key: "employer", label: "Employer", half: true },
      { key: "location", label: "Location", half: true },
      { key: "start_date", label: "Start (YYYY-MM)", half: true, placeholder: "2021-02" },
      { key: "end_date", label: "End (YYYY-MM)", half: true, placeholder: "blank if current" },
    ],
  },
  {
    key: "education", title: "Education", noun: "qualification", required: ["institution"],
    fields: [
      { key: "institution", label: "Institution", half: true }, { key: "qualification", label: "Qualification", half: true },
      { key: "field_of_study", label: "Field of study", half: true },
      { key: "start_date", label: "Start", half: true }, { key: "end_date", label: "End", half: true },
    ],
  },
  { key: "projects", title: "Projects", noun: "project", required: ["name"], fields: [{ key: "name", label: "Name", half: true }, { key: "role", label: "Role", half: true }, { key: "description", label: "Description" }] },
  { key: "certifications", title: "Certifications", noun: "certification", required: ["name"], fields: [{ key: "name", label: "Name", half: true }, { key: "issuer", label: "Issuer", half: true }, { key: "issue_date", label: "Issued", half: true }] },
  { key: "languages", title: "Languages", noun: "language", required: ["name"], fields: [{ key: "name", label: "Language", half: true }, { key: "proficiency", label: "Proficiency", half: true }] },
  { key: "awards", title: "Awards", noun: "award", required: ["title"], fields: [{ key: "title", label: "Award" }, { key: "date", label: "Date", half: true }] },
  { key: "publications", title: "Publications", noun: "publication", required: ["title"], fields: [{ key: "title", label: "Title" }, { key: "date", label: "Date", half: true }] },
  { key: "volunteering", title: "Volunteering", noun: "role", required: ["role"], fields: [{ key: "role", label: "Role", half: true }, { key: "organization", label: "Organization", half: true }, { key: "start_date", label: "Start", half: true }, { key: "end_date", label: "End", half: true }] },
];

const PROFILE_FIELDS: { key: string; label: string }[] = [
  { key: "full_name", label: "Full name" }, { key: "headline", label: "Headline" }, { key: "email", label: "Email" },
  { key: "phone", label: "Phone" }, { key: "location", label: "Location" }, { key: "linkedin", label: "LinkedIn" },
  { key: "github", label: "GitHub" }, { key: "website", label: "Website" }, { key: "summary", label: "Summary" },
];

interface ReviewEntry extends ImportEntry { checked: boolean }
interface ReviewField { value: string; confidence: Confidence; source: string; checked: boolean }
interface Review {
  profile: Record<string, ReviewField>;
  entries: Record<EntryKindKey, ReviewEntry[]>;
  skills: ReviewEntry[];
}

function currentProfileValue(profile: FullProfile | undefined, key: string): string {
  const v = (profile?.profile as unknown as Record<string, unknown> | undefined)?.[key];
  return typeof v === "string" ? v : "";
}

function buildReview(parsed: ParsedResume, current?: FullProfile): Review {
  const profile: Record<string, ReviewField> = {};
  for (const { key } of PROFILE_FIELDS) {
    const c = parsed.profile[key];
    if (!c) continue;
    // Uncertain values, or values that would replace something already in the profile, start unticked.
    profile[key] = { value: String(c.value ?? ""), confidence: c.confidence, source: c.source, checked: c.confidence === "high" && !currentProfileValue(current, key) };
  }
  const entries = {} as Record<EntryKindKey, ReviewEntry[]>;
  for (const k of ENTRY_KINDS) {
    entries[k.key] = (parsed[k.key] ?? []).map((e) => ({
      ...e,
      values: k.key === "experiences" ? { ...e.values, bullets_text: (e.values.bullets ?? []).join("\n") } : { ...e.values },
      checked: e.confidence === "high",
    }));
  }
  return { profile, entries, skills: (parsed.skills ?? []).map((s) => ({ ...s, checked: s.confidence === "high" })) };
}

function toPayload(r: Review) {
  const data: Record<string, unknown> = {};
  data.profile = Object.fromEntries(Object.entries(r.profile).filter(([, f]) => f.checked && f.value.trim()).map(([k, f]) => [k, f.value.trim()]));
  for (const k of ENTRY_KINDS) {
    data[k.key] = r.entries[k.key].filter((e) => e.checked).map((e) => {
      const v = { ...e.values };
      if (k.key === "experiences") {
        v.bullets = String(v.bullets_text ?? "").split("\n").map((t: string) => t.trim()).filter(Boolean).map((text: string) => ({ text: text.slice(0, 600) }));
        delete v.bullets_text;
        if (v.is_current) v.end_date = "";
      }
      return v;
    });
  }
  data.skills = r.skills.filter((s) => s.checked).map((s) => s.values);
  return data;
}

function missingRequired(r: Review): string[] {
  const out: string[] = [];
  for (const k of ENTRY_KINDS) {
    r.entries[k.key].forEach((e, i) => {
      if (e.checked && k.required.some((f) => !String(e.values[f] ?? "").trim())) out.push(`${k.title} #${i + 1}`);
    });
  }
  return out;
}

/* ------------------------------------------------------------------ small pieces */
function ConfidenceBadge({ c }: { c: Confidence }) {
  const map = { high: ["green", "High confidence"], medium: ["amber", "Please check"], low: ["red", "Uncertain"] } as const;
  return <Badge tone={map[c][0]}>{map[c][1]}</Badge>;
}

function Source({ text }: { text: string }) {
  if (!text) return null;
  return <p className="mt-1 truncate text-xs text-muted" title={text}>From your file: “{text}”</p>;
}

function Section({ title, count, children }: { title: string; count: number; children: ReactNode }) {
  if (!count) return null;
  return (
    <Card className="p-5">
      <h2 className="mb-3 font-semibold">{title} <span className="text-sm font-normal text-muted">({count} found)</span></h2>
      <div className="space-y-3">{children}</div>
    </Card>
  );
}

/* ------------------------------------------------------------------ page */
export function ImportPage() {
  const qc = useQueryClient();
  const toast = useToast();
  const navigate = useNavigate();
  const fileRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);
  const [imp, setImp] = useState<ImportDetail | null>(null);
  const [review, setReview] = useState<Review | null>(null);
  const [mode, setMode] = useState<"merge" | "replace">("merge");
  const [confirmError, setConfirmError] = useState<string[]>([]);

  const profileQ = useQuery({ queryKey: ["profile"], queryFn: () => api.get<FullProfile>("/profile") });
  const history = useQuery({ queryKey: ["imports"], queryFn: () => api.get<ImportSummary[]>("/imports") });

  const startReview = (d: ImportDetail) => {
    setImp(d);
    setReview(buildReview(d.parsed, profileQ.data));
    setConfirmError([]);
    window.scrollTo({ top: 0 });
  };

  const upload = useMutation({
    mutationFn: (file: File) => api.upload<ImportDetail>("/imports", file),
    onSuccess: (d) => {
      startReview(d);
      qc.invalidateQueries({ queryKey: ["imports"] });
    },
  });

  const open = async (id: string) => {
    try {
      startReview(await api.get<ImportDetail>(`/imports/${id}`));
    } catch (e) {
      toast(errorMessage(e), "error");
    }
  };

  const remove = useMutation({
    mutationFn: (id: string) => api.delete(`/imports/${id}`),
    onSuccess: (_d, id) => {
      qc.invalidateQueries({ queryKey: ["imports"] });
      if (imp?.id === id) { setImp(null); setReview(null); }
      toast("Import and original file deleted");
    },
    onError: (e) => toast(errorMessage(e), "error"),
  });

  const save = useMutation({
    mutationFn: () => api.post<ImportConfirmResult>(`/imports/${imp!.id}/confirm`, { mode, data: toPayload(review!) }),
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ["profile"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      qc.invalidateQueries({ queryKey: ["imports"] });
      const added = res.added ? Object.values(res.added).reduce((a, b) => a + b, 0) : 0;
      const skipped = res.skipped ? Object.values(res.skipped).reduce((a, b) => a + b, 0) : 0;
      toast(res.mode === "replace" ? "Career DNA replaced with your reviewed import" : `Added ${added} entries${skipped ? `, skipped ${skipped} duplicates` : ""}`);
      navigate("/app/profile");
    },
    onError: (e) => {
      if (e instanceof ApiError && Array.isArray(e.details) && e.details.length) {
        setConfirmError(e.details.map((d) => `${d.loc.filter((p) => p !== "body" && p !== "data").join(" › ")}: ${d.msg.replace(/^Value error, /, "")}`));
      } else setConfirmError([errorMessage(e)]);
    },
  });

  const missing = useMemo(() => (review ? missingRequired(review) : []), [review]);
  const selectedCount = useMemo(() => {
    if (!review) return 0;
    return Object.values(review.profile).filter((f) => f.checked).length
      + ENTRY_KINDS.reduce((n, k) => n + review.entries[k.key].filter((e) => e.checked).length, 0)
      + review.skills.filter((s) => s.checked).length;
  }, [review]);

  const onDrop = (e: DragEvent) => {
    e.preventDefault();
    setDragging(false);
    const f = e.dataTransfer.files?.[0];
    if (f) upload.mutate(f);
  };

  const setEntry = (kind: EntryKindKey, i: number, patch: { checked?: boolean; values?: Record<string, unknown> }) =>
    setReview((r) => r && {
      ...r,
      entries: {
        ...r.entries,
        [kind]: r.entries[kind].map((e, j) => (j === i ? { ...e, checked: patch.checked ?? e.checked, values: patch.values ? { ...e.values, ...patch.values } : e.values } : e)),
      },
    });

  /* ---------------- upload step */
  if (!imp || !review) {
    return (
      <div>
        <PageHeader icon={<CloudUpload className="h-6 w-6" />} title="Import a resume" subtitle="Bring in an existing resume. You review everything before it reaches your Career DNA." />
        <div
          onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          className={clsx("card flex flex-col items-center justify-center border-2 border-dashed px-6 py-14 text-center transition-colors",
            dragging ? "border-brand-500 bg-brand-50" : "border-line")}
        >
          {upload.isPending ? (
            <><Spinner className="h-8 w-8" /><p className="mt-3 text-sm text-muted">Reading your file…</p></>
          ) : (
            <>
              <UploadCloud className="h-10 w-10 text-brand-600" aria-hidden />
              <p className="mt-3 font-semibold">Drag and drop your resume here</p>
              <p className="mt-1 text-sm text-muted">DOCX, text-based PDF or TXT · up to 5 MB · PDFs: first 10 pages</p>
              <Button className="mt-4" onClick={() => fileRef.current?.click()}>Choose a file</Button>
              <input ref={fileRef} type="file" className="hidden" aria-label="Resume file"
                accept=".docx,.pdf,.txt,application/pdf,text/plain,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                onChange={(e) => { const f = e.target.files?.[0]; if (f) upload.mutate(f); e.target.value = ""; }} />
            </>
          )}
        </div>
        {upload.error && <div className="mt-4"><Alert>{errorMessage(upload.error)}</Alert></div>}
        <p className="mt-4 flex gap-2 text-xs text-muted"><Info className="h-4 w-4 shrink-0" aria-hidden />
          Your file is stored privately and only used to pre-fill your profile. Scanned (image-only) PDFs can't be read yet. You can delete the original at any time.</p>

        {!!history.data?.length && (
          <Card className="mt-6 p-5">
            <h2 className="mb-3 font-semibold">Previous imports</h2>
            <ul className="divide-y divide-line">
              {history.data.map((h) => (
                <li key={h.id} className="flex items-center justify-between gap-3 py-2.5 text-sm">
                  <span className="flex min-w-0 items-center gap-2">
                    <FileText className="h-4 w-4 shrink-0 text-muted" aria-hidden />
                    <span className="truncate">{h.filename}</span>
                    <Badge tone={h.status === "confirmed" ? "green" : "blue"}>{h.status === "confirmed" ? "Applied" : "Awaiting review"}</Badge>
                    <span className="text-xs text-muted">{shortDate(h.created_at)}</span>
                  </span>
                  <span className="flex gap-1">
                    {h.status === "parsed" && <Button size="sm" variant="soft" onClick={() => open(h.id)}>Review</Button>}
                    <button className="rounded p-1.5 text-muted hover:bg-red-50 hover:text-red-600" aria-label={`Delete ${h.filename}`}
                      onClick={() => { if (window.confirm(`Delete "${h.filename}" and its stored original?`)) remove.mutate(h.id); }}>
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </span>
                </li>
              ))}
            </ul>
          </Card>
        )}
      </div>
    );
  }

  /* ---------------- review step */
  const p = imp.parsed;
  return (
    <div className="pb-28">
      <PageHeader icon={<CloudUpload className="h-6 w-6" />} title="Review your import" subtitle={`${imp.filename} · tick what to keep and correct anything that looks wrong.`}
        actions={<Button variant="secondary" onClick={() => { setImp(null); setReview(null); }}>Upload a different file</Button>} />

      <div className="space-y-4">
        <Alert tone="blue">
          Items marked <b>High confidence</b> are pre-selected. Anything marked <b>Please check</b> or <b>Uncertain</b> stays unselected until you review it — nothing is saved until you confirm.
        </Alert>
        {p.warnings.map((w) => <Alert key={w} tone="amber">{w}</Alert>)}

        {Object.keys(review.profile).length > 0 && (
          <Card className="p-5">
            <h2 className="mb-3 font-semibold">Contact & profile</h2>
            <div className="space-y-3">
              {PROFILE_FIELDS.filter((f) => review.profile[f.key]).map((f) => {
                const field = review.profile[f.key]!;
                const current = currentProfileValue(profileQ.data, f.key);
                const set = (patch: Partial<ReviewField>) => setReview((r) => r && { ...r, profile: { ...r.profile, [f.key]: { ...field, ...patch } } });
                return (
                  <div key={f.key} className="grid gap-2 sm:grid-cols-[auto_9rem_1fr] sm:items-start">
                    <input type="checkbox" className="mt-3 h-4 w-4" aria-label={`Keep ${f.label}`} checked={field.checked} onChange={(e) => set({ checked: e.target.checked })} />
                    <div className="pt-2.5 text-sm font-medium">{f.label}</div>
                    <div>
                      <div className="flex items-center gap-2">
                        {f.key === "summary"
                          ? <textarea className="input min-h-[80px] flex-1" aria-label={f.label} value={field.value} onChange={(e) => set({ value: e.target.value, checked: true })} />
                          : <input className="input flex-1" aria-label={f.label} value={field.value} onChange={(e) => set({ value: e.target.value, checked: true })} />}
                        <ConfidenceBadge c={field.confidence} />
                      </div>
                      {current && current !== field.value && <p className="mt-1 text-xs text-amber-700">Currently in your profile: “{current.slice(0, 120)}” — ticking replaces it.</p>}
                      <Source text={field.source} />
                    </div>
                  </div>
                );
              })}
            </div>
          </Card>
        )}

        {ENTRY_KINDS.map((k) => (
          <Section key={k.key} title={k.title} count={review.entries[k.key].length}>
            {review.entries[k.key].map((e, i) => (
              <div key={i} className={clsx("rounded-lg border p-3", e.checked ? "border-brand-200 bg-brand-50/30" : "border-line")}>
                <div className="flex flex-wrap items-center gap-2">
                  <label className="flex items-center gap-2 text-sm font-medium">
                    <input type="checkbox" className="h-4 w-4" checked={e.checked} onChange={(ev) => setEntry(k.key, i, { checked: ev.target.checked })} />
                    Keep this {k.noun}
                  </label>
                  <ConfidenceBadge c={e.confidence} />
                  {k.key === "experiences" && (
                    <Button size="sm" variant="ghost" icon={<ArrowLeftRight className="h-3.5 w-3.5" />}
                      onClick={() => setEntry(k.key, i, { values: { title: e.values.employer, employer: e.values.title }, checked: true })}>
                      Swap title & employer
                    </Button>
                  )}
                </div>
                {e.notes.map((n) => <p key={n} className="mt-1 text-xs text-amber-700">{n}</p>)}
                <div className="mt-2 grid grid-cols-2 gap-2">
                  {k.fields.map((f) => (
                    <label key={f.key} className={clsx("text-xs text-muted", f.half ? "col-span-2 sm:col-span-1" : "col-span-2")}>
                      {f.label}
                      <input className="input mt-0.5" value={e.values[f.key] ?? ""} placeholder={f.placeholder}
                        disabled={f.key === "end_date" && !!e.values.is_current}
                        onChange={(ev) => setEntry(k.key, i, { values: { [f.key]: ev.target.value }, checked: true })} />
                    </label>
                  ))}
                  {k.key === "experiences" && (
                    <>
                      <label className="col-span-2 flex items-center gap-2 text-xs text-muted">
                        <input type="checkbox" className="h-4 w-4" checked={!!e.values.is_current} onChange={(ev) => setEntry(k.key, i, { values: { is_current: ev.target.checked } })} />
                        I currently work here
                      </label>
                      <label className="col-span-2 text-xs text-muted">
                        Achievements (one per line)
                        <textarea className="input mt-0.5 min-h-[80px]" value={e.values.bullets_text ?? ""}
                          onChange={(ev) => setEntry(k.key, i, { values: { bullets_text: ev.target.value }, checked: true })} />
                      </label>
                    </>
                  )}
                </div>
                <Source text={e.source} />
              </div>
            ))}
          </Section>
        ))}

        {review.skills.length > 0 && (
          <Card className="p-5">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="font-semibold">Skills <span className="text-sm font-normal text-muted">({review.skills.length} found)</span></h2>
              <span className="flex gap-3 text-sm">
                <button className="font-medium text-brand-700 hover:underline" onClick={() => setReview((r) => r && { ...r, skills: r.skills.map((s) => ({ ...s, checked: true })) })}>Select all</button>
                <button className="font-medium text-brand-700 hover:underline" onClick={() => setReview((r) => r && { ...r, skills: r.skills.map((s) => ({ ...s, checked: false })) })}>Clear</button>
              </span>
            </div>
            <div className="flex flex-wrap gap-2">
              {review.skills.map((s, i) => (
                <label key={i} className={clsx("flex cursor-pointer items-center gap-1.5 rounded-full border px-3 py-1 text-sm", s.checked ? "border-brand-300 bg-brand-50 text-brand-800" : "border-line text-slate-600")}>
                  <input type="checkbox" className="h-3.5 w-3.5" checked={s.checked}
                    onChange={(ev) => setReview((r) => r && { ...r, skills: r.skills.map((x, j) => (j === i ? { ...x, checked: ev.target.checked } : x)) })} />
                  {s.values.name}
                </label>
              ))}
            </div>
            <p className="mt-3 text-xs text-muted">After importing, link each skill to the roles or projects where you used it — that's what makes it evidence.</p>
          </Card>
        )}

        {p.unassigned.length > 0 && (
          <Card className="p-5">
            <details>
              <summary className="cursor-pointer font-semibold">Text we couldn't place ({p.unassigned.length} lines)</summary>
              <p className="mt-2 text-xs text-muted">Copy anything useful into your profile manually afterwards.</p>
              <pre className="mt-2 max-h-64 overflow-auto whitespace-pre-wrap rounded-lg bg-slate-50 p-3 text-xs">{p.unassigned.join("\n")}</pre>
            </details>
          </Card>
        )}
      </div>

      <div className="fixed inset-x-0 bottom-0 z-30 border-t border-line bg-white/95 backdrop-blur lg:left-64">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-6 py-3">
          <fieldset className="flex flex-wrap items-center gap-4 text-sm">
            <legend className="sr-only">How to apply</legend>
            <label className="flex items-center gap-2"><input type="radio" name="mode" checked={mode === "merge"} onChange={() => setMode("merge")} /> Add to my Career DNA</label>
            <label className="flex items-center gap-2"><input type="radio" name="mode" checked={mode === "replace"} onChange={() => setMode("replace")} /> Replace my Career DNA</label>
          </fieldset>
          <div className="flex items-center gap-3">
            {mode === "replace" && <span className="text-xs text-red-700">Replaces all existing entries (resumes are not changed).</span>}
            <span className="text-sm text-muted">{selectedCount} selected</span>
            <Button loading={save.isPending} disabled={!selectedCount || missing.length > 0}
              onClick={() => { setConfirmError([]); if (mode !== "replace" || window.confirm("Replace your entire Career DNA with the selected items?")) save.mutate(); }}>
              Save to Career DNA
            </Button>
          </div>
        </div>
        {(missing.length > 0 || confirmError.length > 0) && (
          <div className="mx-auto max-w-6xl px-6 pb-3 text-xs text-red-700" role="alert">
            {missing.length > 0 && <p>Complete the required fields for: {missing.join(", ")}.</p>}
            {confirmError.map((m) => <p key={m}>{m}</p>)}
          </div>
        )}
      </div>
    </div>
  );
}

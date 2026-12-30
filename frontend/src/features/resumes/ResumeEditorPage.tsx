import { useQuery, useQueryClient } from "@tanstack/react-query";
import { clsx } from "clsx";
import {
  AlertTriangle,
  ArrowLeft,
  Check,
  ChevronDown,
  ChevronUp,
  CircleAlert,
  Eye,
  EyeOff,
  FileDown,
  GripVertical,
  History,
  Lightbulb,
  Loader2,
  Minus,
  Plus,
  Redo2,
  Trash2,
  Undo2,
  UserRound,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { Link, useParams } from "react-router-dom";
import { Alert, Badge, Button, Modal, PageLoader, SelectField, useToast } from "@/components/ui";
import { ApiError, api, errorMessage } from "@/lib/api";
import { COUNTRIES, countryFlag } from "@/lib/reference";
import type { ExportResult, Resume, ResumeContent, ResumeJobMatch, ResumeStyle, SectionType, Template } from "@/lib/types";
import { CountryPanel } from "./CountryPanel";
import { QualityPanel } from "./QualityPanel";
import { AIPanel } from "./AIPanel";
import { useTemplates } from "./CreateResumeModal";
import { ExportModal } from "./ExportModal";
import { HeaderEditor, SectionEditor } from "./SectionEditor";
import { VersionsModal } from "./VersionsModal";
import { DEFAULT_TITLES, contentProblem, newSection, sectionHints } from "./editorConfig";
import { ResumePreview } from "./preview/ResumePreview";

interface Draft {
  title: string;
  target_role: string;
  target_country: string;
  template_slug: string;
  content: ResumeContent;
  style: ResumeStyle;
}

type SaveStatus = "saved" | "dirty" | "saving" | "error" | "conflict" | "invalid";

const HEADER_ID = "__header";
const ACCENTS = ["#1D4ED8", "#2563EB", "#0F766E", "#7C3AED", "#B45309", "#DB2777", "#334155", "#111827"];

function toDraft(r: Resume): Draft {
  return {
    title: r.title,
    target_role: r.target_role,
    target_country: r.target_country,
    template_slug: r.template_slug,
    content: r.content,
    style: r.style ?? {},
  };
}

function move<T>(arr: T[], i: number, dir: -1 | 1): T[] {
  const j = i + dir;
  if (j < 0 || j >= arr.length) return arr;
  const out = [...arr];
  [out[i], out[j]] = [out[j]!, out[i]!];
  return out;
}

/** Autosaving editor state with optimistic locking and an in-session undo/redo history. */
function useResumeDraft(resume: Resume | undefined) {
  const [draft, setDraft] = useState<Draft | null>(null);
  const [status, setStatus] = useState<SaveStatus>("saved");
  const [error, setError] = useState("");
  const [savedAt, setSavedAt] = useState<Date | null>(null);
  // How much of its job a tailored resume shows; the server recalculates it on every save.
  const [jobMatch, setJobMatch] = useState<ResumeJobMatch | null>(null);
  const lock = useRef(0);
  const rev = useRef(0);
  const draftRef = useRef<Draft | null>(null);
  const past = useRef<Draft[]>([]);
  const future = useRef<Draft[]>([]);
  const lastPush = useRef(0);
  const [, force] = useState(0);
  const saving = useRef<Promise<void> | null>(null);

  const reset = useCallback((r: Resume) => {
    const d = toDraft(r);
    lock.current = r.lock_version;
    setJobMatch(r.job_match ?? null);
    draftRef.current = d;
    past.current = [];
    future.current = [];
    setDraft(d);
    setStatus("saved");
    setError("");
  }, []);

  useEffect(() => {
    if (resume && draftRef.current === null) reset(resume);
  }, [resume, reset]);

  const update = useCallback((fn: (d: Draft) => Draft) => {
    const cur = draftRef.current;
    if (!cur) return;
    const next = fn(cur);
    const now = Date.now();
    if (now - lastPush.current > 800) {
      past.current = [...past.current.slice(-49), cur];
      future.current = [];
      lastPush.current = now;
    }
    draftRef.current = next;
    rev.current += 1;
    setDraft(next);
    setStatus("dirty");
  }, []);

  const save = useCallback(async (): Promise<void> => {
    const d = draftRef.current;
    if (!resume || !d) return;
    const problem = contentProblem(d.content);
    if (problem) {
      setStatus("invalid");
      setError(problem);
      return;
    }
    const startRev = rev.current;
    setStatus("saving");
    try {
      const r = await api.patch<Resume>(`/resumes/${resume.id}`, {
        lock_version: lock.current,
        title: d.title.trim() || "Untitled resume",
        target_role: d.target_role,
        target_country: d.target_country,
        template_slug: d.template_slug,
        content: d.content,
        style: d.style,
      });
      lock.current = r.lock_version;
      if (r.job_match !== undefined) setJobMatch(r.job_match);
      setSavedAt(new Date());
      setError("");
      setStatus(rev.current === startRev ? "saved" : "dirty");
    } catch (e) {
      if (e instanceof ApiError && e.code === "edit_conflict") setStatus("conflict");
      else setStatus("error");
      setError(errorMessage(e));
    }
  }, [resume]);

  const flush = useCallback(async () => {
    if (saving.current) await saving.current;
    if (status === "dirty" || status === "error") {
      saving.current = save();
      await saving.current;
      saving.current = null;
    }
  }, [save, status]);

  // Debounced autosave.
  useEffect(() => {
    if (status !== "dirty") return;
    const t = setTimeout(() => {
      saving.current = save().finally(() => (saving.current = null));
    }, 1200);
    return () => clearTimeout(t);
  }, [status, draft, save]);

  // Warn before leaving with unsaved changes.
  useEffect(() => {
    const handler = (e: BeforeUnloadEvent) => {
      if (status === "dirty" || status === "saving" || status === "invalid") e.preventDefault();
    };
    window.addEventListener("beforeunload", handler);
    return () => window.removeEventListener("beforeunload", handler);
  }, [status]);

  const undo = () => {
    const prev = past.current.pop();
    if (!prev || !draftRef.current) return;
    future.current.push(draftRef.current);
    draftRef.current = prev;
    rev.current += 1;
    lastPush.current = 0;
    setDraft(prev);
    setStatus("dirty");
    force((x) => x + 1);
  };
  const redo = () => {
    const next = future.current.pop();
    if (!next || !draftRef.current) return;
    past.current.push(draftRef.current);
    draftRef.current = next;
    rev.current += 1;
    setDraft(next);
    setStatus("dirty");
    force((x) => x + 1);
  };

  return {
    draft, status, error, savedAt, jobMatch, update, save, flush, reset, undo, redo,
    canUndo: past.current.length > 0, canRedo: future.current.length > 0,
    setLock: (v: number) => (lock.current = v),
  };
}

function SaveIndicator({ status, savedAt }: { status: SaveStatus; savedAt: Date | null }) {
  const map: Record<SaveStatus, { icon: ReactNode; text: string; cls: string }> = {
    saved: { icon: <Check className="h-3.5 w-3.5" />, text: savedAt ? "Saved just now" : "All changes saved", cls: "text-emerald-700 bg-emerald-50" },
    dirty: { icon: <span className="h-2 w-2 rounded-full bg-amber-500" />, text: "Unsaved changes", cls: "text-amber-700 bg-amber-50" },
    saving: { icon: <Loader2 className="h-3.5 w-3.5 animate-spin" />, text: "Saving…", cls: "text-slate-600 bg-slate-100" },
    error: { icon: <CircleAlert className="h-3.5 w-3.5" />, text: "Couldn't save", cls: "text-red-700 bg-red-50" },
    conflict: { icon: <AlertTriangle className="h-3.5 w-3.5" />, text: "Edit conflict", cls: "text-red-700 bg-red-50" },
    invalid: { icon: <CircleAlert className="h-3.5 w-3.5" />, text: "Fix errors to save", cls: "text-amber-800 bg-amber-50" },
  };
  const m = map[status];
  return (
    <span role="status" aria-live="polite" className={clsx("inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium", m.cls)}>
      {m.icon}
      {m.text}
    </span>
  );
}

export function ResumeEditorPage() {
  const { resumeId = "" } = useParams();
  const qc = useQueryClient();
  const toast = useToast();
  const resumeQ = useQuery({ queryKey: ["resume", resumeId], queryFn: () => api.get<Resume>(`/resumes/${resumeId}`) });
  const templatesQ = useTemplates();
  const ed = useResumeDraft(resumeQ.data);
  const [selected, setSelected] = useState<string>("summary");
  const [rightTab, setRightTab] = useState<"content" | "design" | "country" | "quality" | "ai">("content");
  const [mobileTab, setMobileTab] = useState<"sections" | "edit" | "preview">("edit");
  // Preview zoom: fits the available width until the user picks a zoom level manually.
  const [userZoom, setUserZoom] = useState<number | null>(null);
  const [fitZoom, setFitZoom] = useState(0.8);
  const zoom = userZoom ?? fitZoom;
  const resizeObs = useRef<ResizeObserver | null>(null);
  const previewScrollRef = useCallback((el: HTMLDivElement | null) => {
    resizeObs.current?.disconnect();
    if (!el) return;
    const ro = new ResizeObserver(([entry]) => {
      const w = entry?.contentRect.width ?? 0;
      if (w > 0) setFitZoom(Math.max(0.4, Math.min(1, Math.floor((w / 794) * 100) / 100)));
    });
    ro.observe(el);
    resizeObs.current = ro;
  }, []);
  const changeZoom = (d: number) => setUserZoom(Math.max(0.4, Math.min(1.4, +(zoom + d).toFixed(2))));
  const [exporting, setExporting] = useState<"pdf" | "docx" | null>(null);
  const [exportResult, setExportResult] = useState<ExportResult | null>(null);
  const [exportMenu, setExportMenu] = useState(false);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [previewOpen, setPreviewOpen] = useState(false);
  const [addOpen, setAddOpen] = useState(false);

  const template: Template | undefined = useMemo(
    () => templatesQ.data?.find((t) => t.slug === ed.draft?.template_slug),
    [templatesQ.data, ed.draft?.template_slug],
  );

  // Keyboard undo/redo outside text fields (text fields keep their native undo).
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement;
      if (["INPUT", "TEXTAREA", "SELECT"].includes(el.tagName)) return;
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") {
        e.preventDefault();
        if (e.shiftKey) ed.redo();
        else ed.undo();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [ed]);

  if (resumeQ.isError) {
    return (
      <div className="p-8">
        <Alert>{errorMessage(resumeQ.error)}</Alert>
        <Link to="/app/resumes" className="mt-4 inline-block text-sm font-medium text-brand-700">Back to My Resumes</Link>
      </div>
    );
  }
  if (!ed.draft || !template) return <PageLoader />;
  const draft = ed.draft;
  const sections = draft.content.sections;
  const current = sections.find((s) => s.id === selected);

  const setSections = (fn: (s: typeof sections) => typeof sections) =>
    ed.update((d) => ({ ...d, content: { ...d.content, sections: fn(d.content.sections) } }));

  const doExport = async (fmt: "pdf" | "docx") => {
    setExportMenu(false);
    setExporting(fmt);
    try {
      await ed.flush();
      const r = await api.post<ExportResult>(`/resumes/${resumeId}/export`, { format: fmt });
      setExportResult(r);
      qc.invalidateQueries({ queryKey: ["resume", resumeId, "versions"] });
    } catch (e) {
      toast(errorMessage(e), "error");
    } finally {
      setExporting(null);
    }
  };

  const reloadLatest = async () => {
    const r = await qc.fetchQuery({ queryKey: ["resume", resumeId], queryFn: () => api.get<Resume>(`/resumes/${resumeId}`) });
    ed.reset(r);
    toast("Loaded the latest saved version", "info");
  };

  const keepMine = async () => {
    const r = await api.get<Resume>(`/resumes/${resumeId}`);
    ed.setLock(r.lock_version);
    await ed.save();
  };

  const missingTypes = (Object.keys(DEFAULT_TITLES) as SectionType[]).filter(
    (t) => t === "custom" || !sections.some((s) => s.type === t),
  );

  /* ---------------------------------------------------------------- panels */
  const sectionsPanel = (
    <div className="p-4">
      <h2 className="mb-3 text-sm font-semibold text-ink">Sections</h2>
      <ul className="space-y-1" aria-label="Resume sections">
        <li>
          <button
            onClick={() => { setSelected(HEADER_ID); setMobileTab("edit"); }}
            className={clsx("flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-sm", selected === HEADER_ID ? "bg-brand-50 font-semibold text-brand-700" : "hover:bg-slate-50")}
          >
            <UserRound className="h-4 w-4 text-muted" aria-hidden /> Contact details
          </button>
        </li>
        {sections.map((s, i) => (
          <li key={s.id} className={clsx("group flex items-center rounded-lg", selected === s.id ? "bg-brand-50" : "hover:bg-slate-50")}>
            <GripVertical className="ml-1 h-4 w-4 shrink-0 text-slate-300" aria-hidden />
            <button
              onClick={() => { setSelected(s.id); setMobileTab("edit"); }}
              className={clsx("min-w-0 flex-1 truncate px-1.5 py-2 text-left text-sm", selected === s.id ? "font-semibold text-brand-700" : "text-ink", !s.visible && "text-muted line-through")}
            >
              {s.title}
            </button>
            <div className="flex items-center pr-1 opacity-100 lg:opacity-0 lg:group-focus-within:opacity-100 lg:group-hover:opacity-100">
              <button className="rounded p-1 text-muted hover:bg-white disabled:opacity-30" aria-label={`Move ${s.title} up`} disabled={i === 0} onClick={() => setSections((x) => move(x, i, -1))}>
                <ChevronUp className="h-4 w-4" />
              </button>
              <button className="rounded p-1 text-muted hover:bg-white disabled:opacity-30" aria-label={`Move ${s.title} down`} disabled={i === sections.length - 1} onClick={() => setSections((x) => move(x, i, 1))}>
                <ChevronDown className="h-4 w-4" />
              </button>
              <button className="rounded p-1 text-muted hover:bg-white" aria-label={s.visible ? `Hide ${s.title}` : `Show ${s.title}`}
                onClick={() => setSections((x) => x.map((y) => (y.id === s.id ? { ...y, visible: !y.visible } : y)))}>
                {s.visible ? <Eye className="h-4 w-4" /> : <EyeOff className="h-4 w-4" />}
              </button>
              <button className="rounded p-1 text-muted hover:bg-red-50 hover:text-red-600" aria-label={`Remove ${s.title}`}
                onClick={() => {
                  if (confirm(`Remove “${s.title}” from this resume? Your Career DNA is not affected.`)) {
                    setSections((x) => x.filter((y) => y.id !== s.id));
                    if (selected === s.id) setSelected(HEADER_ID);
                  }
                }}>
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          </li>
        ))}
      </ul>
      <div className="relative mt-3">
        <Button variant="secondary" className="w-full border-dashed" icon={<Plus className="h-4 w-4" />} onClick={() => setAddOpen((o) => !o)} aria-expanded={addOpen}>
          Add Section
        </Button>
        {addOpen && (
          <ul className="absolute z-20 mt-1 w-full rounded-lg border border-line bg-white p-1 shadow-lg">
            {missingTypes.map((t) => (
              <li key={t}>
                <button className="w-full rounded-md px-3 py-2 text-left text-sm hover:bg-slate-50"
                  onClick={() => {
                    const sec = newSection(t, sections);
                    setSections((x) => [...x, sec]);
                    setSelected(sec.id);
                    setAddOpen(false);
                  }}>
                  {DEFAULT_TITLES[t]}
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
      <p className="mt-4 text-xs leading-relaxed text-muted">Hidden sections stay saved but are left out of the preview and exports.</p>
    </div>
  );

  const hints = selected === HEADER_ID ? [] : sectionHints(current);
  const contentPanel = (
    <div className="space-y-5">
      <div>
        <h2 className="mb-3 text-sm font-semibold">{selected === HEADER_ID ? "Contact details" : "Section settings"}</h2>
        {selected === HEADER_ID ? (
          <HeaderEditor header={draft.content.header} onChange={(h) => ed.update((d) => ({ ...d, content: { ...d.content, header: h } }))} />
        ) : current ? (
          <SectionEditor key={current.id} section={current} onChange={(n) => setSections((x) => x.map((y) => (y.id === n.id ? n : y)))} />
        ) : (
          <p className="text-sm text-muted">Select a section to edit.</p>
        )}
      </div>
      {selected === HEADER_ID && (
        <Alert tone="blue">Contact details are placed in the document body (not a page header) so applicant tracking systems can read them.</Alert>
      )}
      {selected !== HEADER_ID && (
        <div className="rounded-xl border border-line bg-slate-50/70 p-4">
          <p className="mb-2 flex items-center gap-2 text-sm font-semibold"><Lightbulb className="h-4 w-4 text-spark-500" /> Writing suggestions</p>
          {hints.length === 0 ? (
            <p className="text-sm text-muted">No issues found in this section.</p>
          ) : (
            <ul className="space-y-2">
              {hints.map((h, i) => (
                <li key={i} className="flex gap-2 text-sm">
                  {h.tone === "warn" ? <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" aria-label="Warning" /> : <Lightbulb className="mt-0.5 h-4 w-4 shrink-0 text-brand-600" aria-label="Tip" />}
                  <span>{h.text}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );

  const designPanel = (
    <div className="space-y-5">
      <div>
        <h2 className="mb-2 text-sm font-semibold">Template</h2>
        <ul className="space-y-1.5">
          {templatesQ.data?.map((t) => (
            <li key={t.slug}>
              <button
                onClick={() => ed.update((d) => ({ ...d, template_slug: t.slug }))}
                aria-pressed={t.slug === draft.template_slug}
                className={clsx("flex w-full items-center justify-between gap-2 rounded-lg border px-3 py-2 text-left text-sm",
                  t.slug === draft.template_slug ? "border-brand-500 bg-brand-50" : "border-line hover:border-brand-200")}
              >
                <span>
                  <span className="font-medium">{t.name}</span>
                  <span className="block text-xs text-muted">{t.recommended_use}</span>
                </span>
                <Badge tone={t.ats_level === "strong" ? "green" : t.ats_level === "moderate" ? "amber" : "red"}>
                  {t.ats_level === "strong" ? "ATS-oriented" : t.ats_level === "moderate" ? "Moderate ATS" : "Lower ATS"}
                </Badge>
              </button>
            </li>
          ))}
        </ul>
        <p className="mt-2 text-xs text-muted">{template.ats_note}</p>
      </div>
      <div>
        <p className="label">Accent colour</p>
        <div className="flex flex-wrap gap-2">
          {ACCENTS.map((c) => {
            const active = (draft.style.accent ?? template.style.accent).toLowerCase() === c.toLowerCase();
            return (
              <button key={c} aria-label={`Accent ${c}`} aria-pressed={active} onClick={() => ed.update((d) => ({ ...d, style: { ...d.style, accent: c } }))}
                className={clsx("h-7 w-7 rounded-full border-2", active ? "border-ink" : "border-white ring-1 ring-line")} style={{ background: c }} />
            );
          })}
        </div>
      </div>
      <div className="grid grid-cols-2 gap-3">
        <SelectField label="Font" value={draft.style.font ?? template.style.font}
          onChange={(e) => ed.update((d) => ({ ...d, style: { ...d.style, font: e.target.value as "sans" | "serif" } }))}
          options={[{ value: "sans", label: "Sans-serif" }, { value: "serif", label: "Serif" }]} />
        <SelectField label="Density" value={draft.style.density ?? template.style.density}
          onChange={(e) => ed.update((d) => ({ ...d, style: { ...d.style, density: e.target.value as ResumeStyle["density"] } }))}
          options={[{ value: "compact", label: "Compact" }, { value: "normal", label: "Normal" }, { value: "spacious", label: "Spacious" }]} />
      </div>
      <Button variant="ghost" size="sm" onClick={() => ed.update((d) => ({ ...d, style: {} }))}>Reset to template defaults</Button>
      <hr className="border-line" />
      <div className="grid grid-cols-1 gap-3">
        <SelectField label="Target country" value={draft.target_country}
          onChange={(e) => ed.update((d) => ({ ...d, target_country: e.target.value }))}
          options={[{ value: "", label: "Not specific" }, ...COUNTRIES.map((c) => ({ value: c.code, label: `${c.flag} ${c.name}` }))]}
          hint="US and Canada exports use Letter paper; other countries use A4." />
        <label className="block">
          <span className="label">Target role</span>
          <input className="input" value={draft.target_role} maxLength={200} onChange={(e) => ed.update((d) => ({ ...d, target_role: e.target.value }))} />
        </label>
      </div>
    </div>
  );

  const rightPanel = (
    <div className="p-4">
      <div className="mb-4 flex rounded-lg bg-slate-100 p-1 text-sm" role="tablist">
        {(["content", "design", "country", "quality", "ai"] as const).map((t) => (
          <button key={t} role="tab" aria-selected={rightTab === t} onClick={() => setRightTab(t)}
            className={clsx("flex-1 rounded-md py-1.5 font-medium capitalize", rightTab === t ? "bg-white shadow-sm" : "text-muted")}>
            {t === "ai" ? "AI" : t}
          </button>
        ))}
      </div>
      {rightTab === "content" ? contentPanel : rightTab === "design" ? designPanel : rightTab === "ai" ? (
        <AIPanel resumeId={resumeId} sections={sections} targetCountry={draft.target_country} flush={ed.flush}
          onApplied={(r) => { ed.reset(r); qc.setQueryData(["resume", resumeId], r); qc.invalidateQueries({ queryKey: ["resume", resumeId, "versions"] }); }} />
      ) : rightTab === "quality" ? (
        <QualityPanel resumeId={resumeId} jobAnalysisId={resumeQ.data?.job_analysis_id} flush={ed.flush}
          onSelectSection={(id) => { setSelected(id === "header" ? HEADER_ID : id); setRightTab("content"); }} />
      ) : (
        <CountryPanel country={draft.target_country} sections={sections}
          onCountry={(code) => ed.update((d) => ({ ...d, target_country: code }))}
          onReorder={(next) => { setSections(() => next); toast("Section order updated for this country."); }} />
      )}
    </div>
  );

  const preview = (
    <div className="flex h-full flex-col">
      <div className="no-print flex items-center justify-center gap-2 py-3 text-sm text-muted">
        <button className="rounded p-1 hover:bg-white" aria-label="Zoom out" onClick={() => changeZoom(-0.1)}><Minus className="h-4 w-4" /></button>
        <button className="w-12 rounded text-center tabular-nums hover:bg-white" title="Fit to width" onClick={() => setUserZoom(null)}>{Math.round(zoom * 100)}%</button>
        <button className="rounded p-1 hover:bg-white" aria-label="Zoom in" onClick={() => changeZoom(0.1)}><Plus className="h-4 w-4" /></button>
      </div>
      <div ref={previewScrollRef} className="flex-1 overflow-auto px-4 pb-8" tabIndex={0} role="region" aria-label="Resume preview">
        <div className="mx-auto w-fit shadow-[0_4px_24px_rgba(15,23,42,0.10)]" style={{ zoom }}>
          <ResumePreview content={draft.content} template={template.style} overrides={draft.style} selectedId={selected}
            onSelect={(id) => { setSelected(id); setRightTab("content"); }} />
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex h-[calc(100vh-4rem)] flex-col">
      {/* Top bar */}
      <div className="flex flex-wrap items-center gap-2 border-b border-line bg-white px-3 py-2.5 sm:px-4">
        <Link to="/app/resumes" className="rounded-md p-1.5 text-muted hover:bg-slate-100" aria-label="Back to My Resumes">
          <ArrowLeft className="h-5 w-5" />
        </Link>
        <div className="min-w-0 flex-1">
          <input aria-label="Resume name" className="w-full max-w-md truncate rounded-md border border-transparent px-1.5 py-0.5 text-base font-semibold hover:border-line focus:border-brand-500 focus:outline-none"
            value={draft.title} maxLength={200} onChange={(e) => ed.update((d) => ({ ...d, title: e.target.value }))} />
          <p className="px-1.5 text-xs text-muted">
            {draft.target_role || "General"} · {countryFlag(draft.target_country)} {COUNTRIES.find((c) => c.code === draft.target_country)?.name ?? "Any country"} · {template.name}
          </p>
        </div>
        {ed.jobMatch && (
          <Link to={`/app/job-match?id=${ed.jobMatch.analysis_id}`} className="hidden md:inline-flex"
            title={`This version shows ${ed.jobMatch.coverage}% of the requirements of ${ed.jobMatch.title || "the job"}`
              + `${ed.jobMatch.company ? ` at ${ed.jobMatch.company}` : ""}. Your whole Career DNA covers ${ed.jobMatch.profile_coverage}%.`}>
            <Badge tone={ed.jobMatch.coverage >= 70 ? "green" : ed.jobMatch.coverage >= 45 ? "amber" : "red"}>
              Job match {ed.jobMatch.coverage}%
            </Badge>
          </Link>
        )}
        <SaveIndicator status={ed.status} savedAt={ed.savedAt} />
        <div className="flex items-center">
          <button className="rounded-md p-2 text-slate-600 hover:bg-slate-100 disabled:opacity-30" onClick={ed.undo} disabled={!ed.canUndo} aria-label="Undo" title="Undo (Ctrl+Z)"><Undo2 className="h-4 w-4" /></button>
          <button className="rounded-md p-2 text-slate-600 hover:bg-slate-100 disabled:opacity-30" onClick={ed.redo} disabled={!ed.canRedo} aria-label="Redo" title="Redo (Ctrl+Shift+Z)"><Redo2 className="h-4 w-4" /></button>
        </div>
        <Button variant="secondary" size="sm" icon={<History className="h-4 w-4" />} onClick={() => setHistoryOpen(true)}>
          <span className="hidden sm:inline">History</span>
        </Button>
        <Button variant="secondary" size="sm" icon={<Eye className="h-4 w-4" />} onClick={() => setPreviewOpen(true)}>
          <span className="hidden sm:inline">Preview</span>
        </Button>
        <div className="relative">
          <Button size="sm" icon={<FileDown className="h-4 w-4" />} loading={!!exporting} onClick={() => setExportMenu((o) => !o)} aria-haspopup="menu" aria-expanded={exportMenu}>
            Export <ChevronDown className="h-3.5 w-3.5" />
          </Button>
          {exportMenu && (
            <div role="menu" className="absolute right-0 z-30 mt-1 w-56 rounded-lg border border-line bg-white p-1 shadow-lg">
              <button role="menuitem" className="w-full rounded-md px-3 py-2 text-left text-sm hover:bg-slate-50" onClick={() => doExport("pdf")}>
                <span className="font-medium">PDF</span><span className="block text-xs text-muted">Text-based, for sending and uploading</span>
              </button>
              <button role="menuitem" className="w-full rounded-md px-3 py-2 text-left text-sm hover:bg-slate-50" onClick={() => doExport("docx")}>
                <span className="font-medium">Word (DOCX)</span><span className="block text-xs text-muted">When you or an employer needs to edit</span>
              </button>
            </div>
          )}
        </div>
      </div>

      {(ed.status === "conflict" || ed.status === "error" || ed.status === "invalid") && (
        <div className="border-b border-line bg-white px-4 py-2">
          <Alert tone={ed.status === "invalid" ? "amber" : "red"}>
            <div className="flex flex-wrap items-center gap-3">
              <span className="flex-1">{ed.error}</span>
              {ed.status === "conflict" && (
                <>
                  <Button size="sm" variant="secondary" onClick={reloadLatest}>Load latest</Button>
                  <Button size="sm" variant="danger" onClick={keepMine}>Keep my changes</Button>
                </>
              )}
              {ed.status === "error" && <Button size="sm" variant="secondary" onClick={() => ed.save()}>Retry</Button>}
            </div>
          </Alert>
        </div>
      )}

      {/* Mobile tabs */}
      <div className="flex border-b border-line bg-white lg:hidden" role="tablist">
        {(["sections", "edit", "preview"] as const).map((t) => (
          <button key={t} role="tab" aria-selected={mobileTab === t} onClick={() => setMobileTab(t)}
            className={clsx("flex-1 py-2.5 text-sm font-medium capitalize", mobileTab === t ? "border-b-2 border-brand-600 text-brand-700" : "text-muted")}>
            {t}
          </button>
        ))}
      </div>

      <div className="flex min-h-0 flex-1">
        <aside className={clsx("w-full overflow-y-auto border-r border-line bg-white lg:block lg:w-64 lg:shrink-0", mobileTab === "sections" ? "block" : "hidden")}>
          {sectionsPanel}
        </aside>
        <section className={clsx("min-w-0 flex-1 bg-[#EEF2F8] lg:block", mobileTab === "preview" ? "block" : "hidden")} aria-label="Live preview">
          {preview}
        </section>
        <aside className={clsx("w-full overflow-y-auto border-l border-line bg-white lg:block lg:w-[360px] lg:shrink-0", mobileTab === "edit" ? "block" : "hidden")}>
          {rightPanel}
        </aside>
      </div>

      <VersionsModal
        resumeId={resumeId}
        open={historyOpen}
        onClose={() => setHistoryOpen(false)}
        beforeAction={ed.flush}
        onRestored={(r) => {
          ed.reset(r);
          qc.setQueryData(["resume", resumeId], r);
          toast("Version restored as a new version");
        }}
      />
      <ExportModal result={exportResult} onClose={() => setExportResult(null)} atsNote={template.ats_note} />
      <Modal open={previewOpen} onClose={() => setPreviewOpen(false)} title="Preview" wide>
        <div className="overflow-auto bg-[#EEF2F8] p-4">
          <div className="mx-auto w-fit shadow-lg" style={{ zoom: 0.85 }}>
            <ResumePreview content={draft.content} template={template.style} overrides={draft.style} />
          </div>
        </div>
      </Modal>
    </div>
  );
}

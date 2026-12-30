import { useQuery, useQueryClient } from "@tanstack/react-query";
import { clsx } from "clsx";
import { ArrowDown, ArrowLeft, ArrowUp, Check, FileDown, Loader2, Plus, Quote, Sparkles, Trash2, TriangleAlert } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Alert, Button, Card, InputField, Modal, PageLoader, SelectField, useToast } from "@/components/ui";
import { ApiError, api, download, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { AIRunResult, AITextSuggestion, CoverLetter, CoverLetterContent } from "@/lib/types";
import { AIGate, AIUnavailableNote, AskUser, DataPreviewButton, SuggestionReview, applyError, type ApprovedChange } from "@/features/ai/AIAssist";
import { useTemplates } from "@/features/resumes/CreateResumeModal";

const PLACEHOLDER = /\[[^\]\n]{3,}\]/g;
type Status = "saved" | "dirty" | "saving" | "error" | "conflict";
interface Draft { title: string; template_slug: string; content: CoverLetterContent }

function countPlaceholders(c: CoverLetterContent): number {
  return [...c.paragraphs, c.greeting, c.closing].reduce((n, t) => n + (t.match(PLACEHOLDER)?.length ?? 0), 0);
}

function Preview({ c, accent, serif }: { c: CoverLetterContent; accent: string; serif: boolean }) {
  const contact = [c.sender.email, c.sender.phone, c.sender.location].filter(Boolean).join("  |  ");
  const rec = [c.recipient.name, c.recipient.title, c.recipient.company, c.recipient.location].filter(Boolean);
  return (
    <div className={clsx("mx-auto min-h-[900px] w-full max-w-[680px] bg-white px-12 py-10 text-[13px] leading-relaxed text-ink shadow-[0_4px_24px_rgba(15,23,42,0.10)]",
      serif ? "font-serif" : "font-sans")}>
      {c.sender.full_name && <p className="text-2xl font-bold">{c.sender.full_name}</p>}
      {contact && <p className="text-xs text-muted">{contact}</p>}
      <hr className="mb-5 mt-3 border-t-[1.5px]" style={{ borderColor: accent }} />
      {c.date && <p className="mb-3">{c.date}</p>}
      {rec.length > 0 && <div className="mb-3">{rec.map((l, i) => <p key={i}>{l}</p>)}</div>}
      {c.greeting && <p className="mb-3">{c.greeting}</p>}
      {c.paragraphs.map((p, i) => (
        <p key={i} className="mb-3 whitespace-pre-wrap">
          {p.split(/(\[[^\]\n]{3,}\])/g).map((part, j) => /^\[[^\]\n]{3,}\]$/.test(part)
            ? <mark key={j} className="rounded bg-amber-100 px-0.5 text-amber-900">{part}</mark> : part)}
        </p>
      ))}
      {c.closing && <p className="mt-4">{c.closing}</p>}
      {c.signature && <p className="mt-8 font-semibold">{c.signature}</p>}
    </div>
  );
}

/** Ask the configured model to improve paragraph wording; nothing changes until the user approves. */
function LetterAIModal({ letterId, onClose, onApplied }: { letterId: string; onClose: () => void; onApplied: (r: CoverLetter) => void }) {
  const toast = useToast();
  const [result, setResult] = useState<{ suggestions: AITextSuggestion[]; ask_user: string[] } | null>(null);
  const [running, setRunning] = useState(false);
  const [err, setErr] = useState("");
  const [applying, setApplying] = useState(false);
  const run = async () => {
    setRunning(true); setErr("");
    try {
      const r = await api.post<AIRunResult<{ suggestions: AITextSuggestion[]; ask_user: string[] }>>("/ai/actions/cover_letter", { cover_letter_id: letterId });
      setResult(r.result);
    } catch (e) { setErr(errorMessage(e)); } finally { setRunning(false); }
  };
  const apply = async (changes: ApprovedChange[], confirm: boolean) => {
    setApplying(true);
    try {
      const current = await api.get<CoverLetter>(`/cover-letters/${letterId}`);
      const r = await api.post<CoverLetter>(`/ai/apply/cover-letter/${letterId}`, {
        lock_version: current.lock_version, confirm_flagged: confirm,
        changes: changes.map(({ suggestion: s, text }) => ({ index: s.index, original: s.original, text })),
      });
      onApplied(r);
      toast("Suggestions applied.");
      onClose();
    } catch (e) { toast(applyError(e), "error"); } finally { setApplying(false); }
  };
  return (
    <Modal open onClose={onClose} title="Improve wording with AI" wide footer={<Button variant="secondary" onClick={onClose}>Close</Button>}>
      <AIGate>
        {() => (
          <div className="space-y-4">
            <p className="text-sm text-muted">The assistant rewords your paragraphs using only facts already in the letter and your Career DNA. [Placeholders] are kept for you to fill in.</p>
            <div className="flex flex-wrap items-center gap-3">
              <Button icon={<Sparkles className="h-4 w-4" />} loading={running} onClick={run}>{result ? "Try again" : "Get suggestions"}</Button>
              <DataPreviewButton action="cover_letter" params={{ cover_letter_id: letterId }} />
            </div>
            {err && <Alert>{err}</Alert>}
            {result && (
              <>
                <SuggestionReview suggestions={result.suggestions} applying={applying} onApply={apply} labelFor={(s) => `Paragraph ${(s.index ?? 0) + 1}`} />
                <AskUser questions={result.ask_user} />
              </>
            )}
          </div>
        )}
      </AIGate>
    </Modal>
  );
}

export function CoverLetterEditorPage() {
  const { letterId = "" } = useParams();
  const { me } = useAuth();
  const [aiOpen, setAiOpen] = useState(false);
  const qc = useQueryClient();
  const toast = useToast();
  const q = useQuery({ queryKey: ["cover-letter", letterId], queryFn: () => api.get<CoverLetter>(`/cover-letters/${letterId}`) });
  const templates = useTemplates();
  const [draft, setDraft] = useState<Draft | null>(null);
  const [status, setStatus] = useState<Status>("saved");
  const [error, setError] = useState("");
  const [exporting, setExporting] = useState<"pdf" | "docx" | null>(null);
  const lock = useRef(0);
  const rev = useRef(0);
  const draftRef = useRef<Draft | null>(null);
  const saving = useRef<Promise<void> | null>(null);

  useEffect(() => {
    if (!q.data || draftRef.current) return;
    const d = { title: q.data.title, template_slug: q.data.template_slug, content: q.data.content };
    lock.current = q.data.lock_version;
    draftRef.current = d;
    setDraft(d);
  }, [q.data]);

  const update = (fn: (d: Draft) => Draft) => {
    if (!draftRef.current) return;
    draftRef.current = fn(draftRef.current);
    rev.current += 1;
    setDraft(draftRef.current);
    setStatus("dirty");
  };
  const setContent = (fn: (c: CoverLetterContent) => CoverLetterContent) => update((d) => ({ ...d, content: fn(d.content) }));

  const save = useCallback(async () => {
    const d = draftRef.current;
    if (!d) return;
    const startRev = rev.current;
    setStatus("saving");
    try {
      const r = await api.patch<CoverLetter>(`/cover-letters/${letterId}`, {
        lock_version: lock.current, title: d.title.trim() || "Cover letter", template_slug: d.template_slug, content: d.content,
      });
      lock.current = r.lock_version;
      qc.setQueryData(["cover-letter", letterId], r);
      qc.invalidateQueries({ queryKey: ["cover-letters"] });
      setError("");
      setStatus(rev.current === startRev ? "saved" : "dirty");
    } catch (e) {
      setStatus(e instanceof ApiError && e.code === "edit_conflict" ? "conflict" : "error");
      setError(errorMessage(e));
    }
  }, [letterId, qc]);

  useEffect(() => {
    if (status !== "dirty") return;
    const t = setTimeout(() => { saving.current = save().finally(() => (saving.current = null)); }, 1000);
    return () => clearTimeout(t);
  }, [status, draft, save]);

  useEffect(() => {
    const handler = (e: BeforeUnloadEvent) => { if (status === "dirty" || status === "saving") e.preventDefault(); };
    window.addEventListener("beforeunload", handler);
    return () => window.removeEventListener("beforeunload", handler);
  }, [status]);

  const flushLetter = async () => {
    if (saving.current) await saving.current;
    if (status === "dirty" || status === "error") await save();
  };
  const loadFromServer = (r: CoverLetter) => {
    const d = { title: r.title, template_slug: r.template_slug, content: r.content };
    lock.current = r.lock_version;
    draftRef.current = d;
    rev.current += 1;
    setDraft(d);
    setStatus("saved");
    qc.setQueryData(["cover-letter", letterId], r);
    qc.invalidateQueries({ queryKey: ["cover-letters"] });
  };

  const doExport = async (fmt: "pdf" | "docx") => {
    setExporting(fmt);
    try {
      if (saving.current) await saving.current;
      if (status === "dirty" || status === "error") await save();
      await download(`/cover-letters/${letterId}/export/${fmt}`, `cover_letter.${fmt}`);
    } catch (e) {
      toast(errorMessage(e), "error");
    } finally {
      setExporting(null);
    }
  };

  if (q.isError) return <div className="p-8"><Alert>{errorMessage(q.error)}</Alert></div>;
  if (!draft || !q.data) return <PageLoader />;
  const c = draft.content;
  const placeholders = countPlaceholders(c);
  const tpl = templates.data?.find((t) => t.slug === draft.template_slug);
  const sources = q.data.sources;

  const field = (label: string, value: string, onChange: (v: string) => void, max = 200) => (
    <InputField label={label} value={value} maxLength={max} onChange={(e) => onChange(e.target.value)} />
  );
  const move = (i: number, d: -1 | 1) => setContent((x) => {
    const p = [...x.paragraphs];
    [p[i], p[i + d]] = [p[i + d]!, p[i]!];
    return { ...x, paragraphs: p };
  });

  return (
    <div>
      <div className="mb-5 flex flex-wrap items-center gap-3">
        <Link to="/app/cover-letters" className="rounded-lg p-2 text-muted hover:bg-slate-100" aria-label="Back to cover letters"><ArrowLeft className="h-5 w-5" /></Link>
        <input className="min-w-0 flex-1 rounded-lg border border-transparent bg-transparent px-2 py-1 text-xl font-bold hover:border-line focus:border-brand-500 focus:outline-none"
          aria-label="Cover letter title" value={draft.title} maxLength={200} onChange={(e) => update((d) => ({ ...d, title: e.target.value }))} />
        <span className={clsx("inline-flex items-center gap-1 text-sm", status === "error" || status === "conflict" ? "text-red-600" : "text-muted")} role="status">
          {status === "saving" ? <><Loader2 className="h-4 w-4 animate-spin" aria-hidden /> Saving…</>
            : status === "saved" ? <><Check className="h-4 w-4 text-emerald-600" aria-hidden /> All changes saved</>
              : status === "dirty" ? "Unsaved changes" : status === "conflict" ? "Edited elsewhere — reload" : "Save failed"}
        </span>
        {me?.ai_available && (
          <Button variant="soft" icon={<Sparkles className="h-4 w-4" />} onClick={async () => { await flushLetter(); setAiOpen(true); }}>Improve with AI</Button>
        )}
        <Button variant="secondary" icon={<FileDown className="h-4 w-4" />} loading={exporting === "docx"} disabled={!!exporting} onClick={() => doExport("docx")}>DOCX</Button>
        <Button icon={<FileDown className="h-4 w-4" />} loading={exporting === "pdf"} disabled={!!exporting} onClick={() => doExport("pdf")}>Export PDF</Button>
      </div>

      <AIUnavailableNote className="mb-4" />
      {error && <div className="mb-4"><Alert>{error}</Alert></div>}
      {placeholders > 0 && (
        <div className="mb-4"><Alert tone="amber">
          <span className="inline-flex items-center gap-1.5 font-medium"><TriangleAlert className="h-4 w-4" aria-hidden />{placeholders} placeholder{placeholders > 1 ? "s" : ""} to replace</span>
          {" "}— text in [square brackets] is for you to write in your own words. Export is available once they're replaced.
        </Alert></div>
      )}

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
        <div className="space-y-5">
          <Card className="grid gap-3 p-5 sm:grid-cols-2">
            <h2 className="font-semibold sm:col-span-2">Your details</h2>
            {field("Full name", c.sender.full_name, (v) => setContent((x) => ({ ...x, sender: { ...x.sender, full_name: v } })))}
            {field("Email", c.sender.email, (v) => setContent((x) => ({ ...x, sender: { ...x.sender, email: v } })), 320)}
            {field("Phone", c.sender.phone, (v) => setContent((x) => ({ ...x, sender: { ...x.sender, phone: v } })), 60)}
            {field("Location", c.sender.location, (v) => setContent((x) => ({ ...x, sender: { ...x.sender, location: v } })))}
            <SelectField label="Style" value={draft.template_slug} onChange={(e) => update((d) => ({ ...d, template_slug: e.target.value }))}
              hint="Matches the fonts and accent colour of a resume template."
              options={(templates.data ?? []).map((t) => ({ value: t.slug, label: t.name }))} />
            {field("Date", c.date, (v) => setContent((x) => ({ ...x, date: v })), 40)}
          </Card>

          <Card className="grid gap-3 p-5 sm:grid-cols-2">
            <h2 className="font-semibold sm:col-span-2">Recipient</h2>
            {field("Name (if known)", c.recipient.name, (v) => setContent((x) => ({ ...x, recipient: { ...x.recipient, name: v } })))}
            {field("Title", c.recipient.title, (v) => setContent((x) => ({ ...x, recipient: { ...x.recipient, title: v } })))}
            {field("Company", c.recipient.company, (v) => setContent((x) => ({ ...x, recipient: { ...x.recipient, company: v } })))}
            {field("Address / location", c.recipient.location, (v) => setContent((x) => ({ ...x, recipient: { ...x.recipient, location: v } })), 300)}
          </Card>

          <Card className="space-y-3 p-5">
            <h2 className="font-semibold">Letter</h2>
            {field("Greeting", c.greeting, (v) => setContent((x) => ({ ...x, greeting: v })))}
            {c.paragraphs.map((p, i) => {
              const hasPh = new RegExp(PLACEHOLDER.source).test(p);
              return (
                <div key={i} className={clsx("rounded-lg border p-2", hasPh ? "border-amber-300 bg-amber-50/40" : "border-line")}>
                  <div className="mb-1 flex items-center justify-between">
                    <span className="text-xs font-medium text-muted">Paragraph {i + 1}{hasPh && " · contains a placeholder"}</span>
                    <span className="flex gap-0.5">
                      <button className="rounded p-1 text-muted hover:bg-slate-100 disabled:opacity-30" disabled={i === 0} aria-label={`Move paragraph ${i + 1} up`} onClick={() => move(i, -1)}><ArrowUp className="h-3.5 w-3.5" /></button>
                      <button className="rounded p-1 text-muted hover:bg-slate-100 disabled:opacity-30" disabled={i === c.paragraphs.length - 1} aria-label={`Move paragraph ${i + 1} down`} onClick={() => move(i, 1)}><ArrowDown className="h-3.5 w-3.5" /></button>
                      <button className="rounded p-1 text-muted hover:bg-red-50 hover:text-red-600" aria-label={`Delete paragraph ${i + 1}`}
                        onClick={() => setContent((x) => ({ ...x, paragraphs: x.paragraphs.filter((_, j) => j !== i) }))}><Trash2 className="h-3.5 w-3.5" /></button>
                    </span>
                  </div>
                  <textarea className="input min-h-[96px] w-full resize-y" aria-label={`Paragraph ${i + 1}`} maxLength={3000} value={p}
                    onChange={(e) => setContent((x) => ({ ...x, paragraphs: x.paragraphs.map((q2, j) => (j === i ? e.target.value : q2)) }))} />
                </div>
              );
            })}
            <Button variant="soft" size="sm" icon={<Plus className="h-4 w-4" />} disabled={c.paragraphs.length >= 10}
              onClick={() => setContent((x) => ({ ...x, paragraphs: [...x.paragraphs, ""] }))}>Add paragraph</Button>
            <div className="grid gap-3 sm:grid-cols-2">
              {field("Closing", c.closing, (v) => setContent((x) => ({ ...x, closing: v })), 100)}
              {field("Signature", c.signature, (v) => setContent((x) => ({ ...x, signature: v })))}
            </div>
          </Card>

          {sources.length > 0 && (
            <Card className="p-5">
              <h2 className="flex items-center gap-2 font-semibold"><Quote className="h-4 w-4 text-brand-600" aria-hidden /> Facts used in the starter draft</h2>
              <p className="mt-1 text-sm text-muted">Every factual sentence came from your Career DNA. Nothing was invented.</p>
              <ul className="mt-3 space-y-2">
                {sources.map((s, i) => (
                  <li key={i} className="border-l-2 border-brand-200 pl-3 text-sm">
                    <span className="text-xs font-medium text-muted">{s.label}</span>
                    <span className="block">{s.text}</span>
                  </li>
                ))}
              </ul>
            </Card>
          )}
        </div>

        <section aria-label="Preview" className="rounded-xl bg-[#EEF2F8] p-4 xl:sticky xl:top-4 xl:self-start">
          <Preview c={c} accent={tpl?.style.accent ?? "#1D4ED8"} serif={tpl?.style.font === "serif"} />
        </section>
      </div>
      {aiOpen && <LetterAIModal letterId={letterId} onClose={() => setAiOpen(false)} onApplied={loadFromServer} />}
    </div>
  );
}

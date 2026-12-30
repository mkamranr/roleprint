import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bot, Eye, Info, ShieldCheck, TriangleAlert } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { Alert, Badge, Button, Modal, useToast } from "@/components/ui";
import { ApiError, api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { AIAction, AIPreview, AIStatus, AITextSuggestion } from "@/lib/types";

export const AI_STATUS_KEY = ["ai", "status"] as const;

export function useAIStatus(enabled = true) {
  return useQuery({ queryKey: AI_STATUS_KEY, queryFn: () => api.get<AIStatus>("/ai/status"), enabled, staleTime: 30_000 });
}

/** Explains what will be shared and records consent for the selected provider. */
export function ConsentCard({ status }: { status: AIStatus }) {
  const qc = useQueryClient();
  const toast = useToast();
  const consent = useMutation({
    mutationFn: () => api.post<AIStatus>("/ai/consent", { provider_ref: status.selected!.ref }),
    onSuccess: (s) => qc.setQueryData(AI_STATUS_KEY, s),
    onError: (e) => toast(errorMessage(e), "error"),
  });
  const sel = status.selected!;
  return (
    <div className="rounded-lg border border-brand-100 bg-brand-50/60 p-4 text-sm">
      <p className="flex items-center gap-2 font-semibold"><ShieldCheck className="h-4 w-4 text-brand-600" aria-hidden /> Before you use AI</p>
      <p className="mt-2">When you ask for a suggestion, Roleprint sends only the text needed for that task to <strong>{sel.label}</strong>
        {" "}(<span className="font-mono text-xs">{sel.model}</span> at <span className="font-mono text-xs">{sel.base_url.replace(/^https?:\/\//, "")}</span>).</p>
      <ul className="mt-2 list-inside list-disc space-y-0.5 text-muted">
        <li>{status.redact_contact ? "Your name, email, phone and location are removed first." : "Contact details are not removed (you can change this in Settings)."}</li>
        <li>You can see exactly what will be sent before each request.</li>
        <li>Suggestions never change anything until you approve them.</li>
        <li>Roleprint stores usage counts only — never the prompt or the reply.</li>
      </ul>
      <Button className="mt-3" size="sm" loading={consent.isPending} onClick={() => consent.mutate()}>I agree — use {sel.label}</Button>
    </div>
  );
}

/** Renders children only when AI is available, enabled, configured and consented; otherwise explains what's missing. */
export function AIGate({ children, compact }: { children: (status: AIStatus) => ReactNode; compact?: boolean }) {
  const st = useAIStatus();
  if (st.isLoading) return <p className="text-sm text-muted">Checking AI settings…</p>;
  if (st.isError || !st.data) return <Alert>{errorMessage(st.error)}</Alert>;
  const s = st.data;
  if (!s.available) return <Alert tone="blue">{s.reason || "AI assistance is turned off on this installation. Everything else works without it."}</Alert>;
  if (!s.enabled || !s.selected) {
    return (
      <div className="rounded-lg border border-line p-4 text-sm">
        <p className="flex items-center gap-2 font-semibold"><Bot className="h-4 w-4 text-brand-600" aria-hidden /> AI assistance is optional</p>
        <p className="mt-1 text-muted">{s.reason || "Turn it on in Settings to get wording suggestions you can review and approve."}</p>
        <Link to="/app/settings#ai" className="mt-2 inline-block font-medium text-brand-700">Open AI settings</Link>
      </div>
    );
  }
  if (!s.consented) return <ConsentCard status={s} />;
  return (
    <>
      {!compact && (
        <p className="mb-3 flex flex-wrap items-center gap-1.5 text-xs text-muted">
          <Bot className="h-3.5 w-3.5" aria-hidden /> {s.selected.label} · <span className="font-mono">{s.selected.model}</span>
          <span>· {s.used_today}/{s.daily_limit} today</span>
        </p>
      )}
      {children(s)}
    </>
  );
}

/**
 * Shown where an AI button would be when AI is off for the whole installation (the button is hidden then), so
 * administrators can see why and where to turn it on. Other users see nothing: they cannot change it, and the
 * rest of Roleprint works without AI.
 */
export function AIUnavailableNote({ className }: { className?: string }) {
  const { me } = useAuth();
  const isAdmin = me?.user.role === "admin";
  const st = useAIStatus(isAdmin && !me?.ai_available);
  if (!isAdmin || me?.ai_available || !st.data?.reason) return null;
  return (
    <p className={`flex items-start gap-1.5 text-xs text-muted ${className ?? ""}`}>
      <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden />
      <span>AI suggestions are not available. {st.data.reason} <Link to="/app/admin" className="font-medium text-brand-700">Admin Console</Link></span>
    </p>
  );
}

/** "What will be sent" — fetches the exact payload for an action without calling the provider. */
export function DataPreviewButton({ action, params }: { action: AIAction; params: Record<string, unknown> }) {
  const [open, setOpen] = useState(false);
  const q = useQuery({
    queryKey: ["ai", "preview", action, params],
    queryFn: () => api.post<AIPreview>(`/ai/preview/${action}`, params),
    enabled: open,
    staleTime: 0,
  });
  return (
    <>
      <button type="button" className="inline-flex items-center gap-1 text-xs font-medium text-brand-700" onClick={() => setOpen(true)}>
        <Eye className="h-3.5 w-3.5" aria-hidden /> What will be sent?
      </button>
      <Modal open={open} onClose={() => setOpen(false)} title="What will be sent" wide
        footer={<Button variant="secondary" onClick={() => setOpen(false)}>Close</Button>}>
        {q.isError ? <Alert>{errorMessage(q.error)}</Alert> : !q.data ? <p className="text-sm text-muted">Loading…</p> : (
          <div className="space-y-3 text-sm">
            <p>This is the complete data for this request{q.data.provider ? <> to <strong>{q.data.provider.label}</strong> ({q.data.provider.model})</> : null}, plus fixed instructions telling the model to use only these facts.</p>
            {q.data.redacted && <Badge tone="green">Contact details removed</Badge>}
            <pre className="max-h-[50vh] overflow-auto rounded-lg bg-slate-50 p-3 text-xs">{JSON.stringify(q.data.data, null, 2)}</pre>
          </div>
        )}
      </Modal>
    </>
  );
}

export function AskUser({ questions }: { questions?: string[] }) {
  if (!questions?.length) return null;
  return (
    <div className="rounded-lg bg-slate-50 p-3 text-sm">
      <p className="font-medium">The assistant needs facts only you know</p>
      <ul className="mt-1 list-inside list-disc text-muted">{questions.map((q) => <li key={q}>{q}</li>)}</ul>
      <p className="mt-1 text-xs text-muted">Add the answers yourself if they are true — the assistant never makes them up.</p>
    </div>
  );
}

export interface ApprovedChange { suggestion: AITextSuggestion; text: string }

/**
 * Before/after review. Each suggestion can be accepted, edited or ignored. Suggestions with factuality flags
 * start unchecked and need an explicit "these details are true" confirmation before they can be saved.
 */
export function SuggestionReview({ suggestions, onApply, applying, labelFor }: {
  suggestions: AITextSuggestion[];
  onApply: (changes: ApprovedChange[], confirmFlagged: boolean) => Promise<void> | void;
  applying: boolean;
  labelFor?: (s: AITextSuggestion) => string;
}) {
  const [state, setState] = useState(() => suggestions.map((s) => ({ on: s.flags.length === 0, text: s.text })));
  const [confirm, setConfirm] = useState(false);
  useEffect(() => { setState(suggestions.map((s) => ({ on: s.flags.length === 0, text: s.text }))); setConfirm(false); }, [suggestions]);
  if (!suggestions.length) return <p className="text-sm text-muted">No changes suggested — your wording already looks good.</p>;
  const chosen = suggestions.map((s, i) => ({ s, ...state[i]! })).filter((x) => x.on && x.text.trim());
  const needsConfirm = chosen.some((x) => x.s.flags.length > 0 || x.text !== x.s.text);
  return (
    <div className="space-y-3">
      {suggestions.map((s, i) => {
        const st = state[i]!;
        return (
          <div key={i} className={`rounded-lg border p-3 text-sm ${st.on ? "border-brand-300 bg-white" : "border-line bg-slate-50/50"}`}>
            <label className="flex items-start gap-2">
              <input type="checkbox" className="mt-0.5 h-4 w-4" checked={st.on}
                onChange={(e) => setState(state.map((x, j) => (j === i ? { ...x, on: e.target.checked } : x)))} />
              <span className="font-medium">{labelFor?.(s) ?? `Suggestion ${i + 1}`}</span>
            </label>
            <p className="mt-2 text-xs font-medium uppercase tracking-wide text-muted">Current</p>
            <p className="text-muted line-through decoration-slate-300">{s.original || <em>(empty)</em>}</p>
            <p className="mt-2 text-xs font-medium uppercase tracking-wide text-muted">Suggested — edit if needed</p>
            <textarea className="input mt-1 min-h-[72px] w-full text-sm" value={st.text} aria-label={`Suggested text ${i + 1}`}
              onChange={(e) => setState(state.map((x, j) => (j === i ? { ...x, text: e.target.value } : x)))} />
            {s.requirement && <p className="mt-1 text-xs text-muted">Addresses: {s.requirement}</p>}
            {s.rationale && <p className="mt-1 text-xs text-muted">Why: {s.rationale}</p>}
            {s.flags.length > 0 && (
              <div className="mt-2 rounded-md bg-amber-50 p-2 text-xs text-amber-900">
                {s.flags.map((f) => <p key={f} className="flex gap-1.5"><TriangleAlert className="h-3.5 w-3.5 shrink-0" aria-hidden />{f}</p>)}
              </div>
            )}
          </div>
        );
      })}
      {needsConfirm && (
        <label className="flex items-start gap-2 rounded-lg bg-amber-50 p-3 text-sm text-amber-900">
          <input type="checkbox" className="mt-0.5 h-4 w-4" checked={confirm} onChange={(e) => setConfirm(e.target.checked)} />
          I've checked the selected text: every number, skill and claim in it is true and I can back it up.
        </label>
      )}
      <Button disabled={!chosen.length || (needsConfirm && !confirm)} loading={applying}
        onClick={() => onApply(chosen.map((x) => ({ suggestion: x.s, text: x.text.trim() })), confirm)}>
        Apply {chosen.length || ""} selected
      </Button>
    </div>
  );
}

/** Map server-side "unconfirmed_facts" responses to a readable message. */
export function applyError(e: unknown): string {
  if (e instanceof ApiError && e.code === "unconfirmed_facts") return "Some edited text adds details that aren't in your Career DNA. Tick the confirmation box if they're true.";
  return errorMessage(e);
}

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Pencil, Plug, Plus, Trash2, XCircle } from "lucide-react";
import { useState } from "react";
import { Alert, Badge, Button, InputField, Modal, SelectField, useToast } from "@/components/ui";
import { ApiError, api, errorMessage } from "@/lib/api";
import type { AIKind, AIPreset, AIProvider, AIReasoning, AITestResult } from "@/lib/types";
import { AI_STATUS_KEY } from "./AIAssist";

interface FormState {
  label: string;
  kind: AIKind;
  base_url: string;
  model: string;
  api_key: string;
  timeout_seconds: number;
  max_output_tokens: number;
  temperature: number;
  json_mode: boolean;
  reasoning: AIReasoning;
  enabled: boolean;
}

const EMPTY: FormState = {
  label: "", kind: "openai_compatible", base_url: "", model: "", api_key: "", timeout_seconds: 60,
  max_output_tokens: 1500, temperature: 0.2, json_mode: true, reasoning: "auto", enabled: true,
};

const REASONING_OPTIONS: { value: AIReasoning; label: string }[] = [
  { value: "auto", label: "Automatic (recommended)" },
  { value: "off", label: "Off / as little as possible" },
  { value: "low", label: "On — low" },
  { value: "medium", label: "On — medium" },
  { value: "high", label: "On — high (slowest)" },
];

function ProviderModal({ basePath, presets, editing, onClose, privateNote }: {
  basePath: string; presets: AIPreset[]; editing: AIProvider | null; onClose: () => void; privateNote: string;
}) {
  const qc = useQueryClient();
  const [preset, setPreset] = useState("");
  const [f, setF] = useState<FormState>(editing ? { ...EMPTY, ...editing, api_key: "" } : EMPTY);
  const [clearKey, setClearKey] = useState(false);
  const hint = presets.find((p) => p.key === preset)?.model_hint ?? "";
  const save = useMutation({
    mutationFn: () => {
      const body: Record<string, unknown> = { ...f };
      if (editing && !f.api_key && !clearKey) delete body.api_key; // keep the stored key
      if (clearKey) body.api_key = "";
      return editing ? api.patch<AIProvider>(`${basePath}/${editing.id}`, body) : api.post<AIProvider>(basePath, body);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["ai"] });
      qc.invalidateQueries({ queryKey: [basePath] });
      onClose();
    },
  });
  const fe = save.error instanceof ApiError ? save.error.fieldErrors() : {};
  const applyPreset = (key: string) => {
    setPreset(key);
    const p = presets.find((x) => x.key === key);
    if (p) setF({ ...f, label: f.label || p.label, kind: p.kind, base_url: p.base_url, json_mode: p.json_mode });
  };
  return (
    <Modal open onClose={onClose} title={editing ? `Edit ${editing.label}` : "Add an AI provider"} wide
      footer={<>
        <Button variant="secondary" onClick={onClose}>Cancel</Button>
        <Button loading={save.isPending} onClick={() => save.mutate()}>Save provider</Button>
      </>}>
      <div className="space-y-4">
        {save.error && !Object.keys(fe).length && <Alert>{errorMessage(save.error)}</Alert>}
        {!editing && (
          <SelectField label="Start from a preset" value={preset} onChange={(e) => applyPreset(e.target.value)}
            hint="Presets only fill in the form — you can change every field."
            options={[{ value: "", label: "Custom" }, ...presets.map((p) => ({ value: p.key, label: p.label + (p.local ? "" : " (API key)") }))]} />
        )}
        <div className="grid gap-4 sm:grid-cols-2">
          <InputField label="Name" value={f.label} maxLength={80} error={fe.label} onChange={(e) => setF({ ...f, label: e.target.value })} />
          <SelectField label="API type" value={f.kind} onChange={(e) => setF({ ...f, kind: e.target.value as AIKind })}
            options={[{ value: "openai_compatible", label: "OpenAI-compatible (Chat Completions)" }, { value: "anthropic", label: "Anthropic Messages API" }]} />
          <InputField className="sm:col-span-2" label="Base URL" value={f.base_url} placeholder="https://openrouter.ai/api/v1" error={fe.base_url}
            hint={`${f.kind === "anthropic" ? "For Anthropic: https://api.anthropic.com." : "The URL that ends before /chat/completions, for example https://api.openai.com/v1 or https://openrouter.ai/api/v1."} ${privateNote}`}
            onChange={(e) => setF({ ...f, base_url: e.target.value })} />
          <InputField label="Model" value={f.model} placeholder={hint || "model identifier"} error={fe.model}
            hint="For OpenRouter, the model id as shown there: vendor/model-name (e.g. openai/gpt-4o-mini)."
            onChange={(e) => setF({ ...f, model: e.target.value })} />
          <InputField label="API key" type="password" autoComplete="off" value={f.api_key} error={fe.api_key}
            placeholder={editing?.has_key ? `Saved (${editing.key_hint}) — leave blank to keep` : "Not needed for most local models"}
            onChange={(e) => { setF({ ...f, api_key: e.target.value }); setClearKey(false); }} />
          <SelectField label="Reasoning / thinking" value={f.reasoning} options={REASONING_OPTIONS} error={fe.reasoning}
            hint="For reasoning models (Claude, OpenAI o-series and GPT-5, DeepSeek-R1, Qwen…). Automatic asks for a low level where the endpoint supports it (Anthropic, OpenAI, OpenRouter) and leaves room for thinking. If requests time out, choose Off. Higher levels can give better suggestions but are slower and cost more. Plain models ignore this."
            onChange={(e) => setF({ ...f, reasoning: e.target.value as AIReasoning })} />
          <InputField label="Timeout (seconds)" type="number" min={5} max={300} value={f.timeout_seconds} error={fe.timeout_seconds}
            hint="Up to 300. Reasoning models may need 90–180 s; local models on a CPU 120 s or more." onChange={(e) => setF({ ...f, timeout_seconds: Number(e.target.value) })} />
          <InputField label="Max output tokens" type="number" min={100} max={8000} value={f.max_output_tokens} error={fe.max_output_tokens}
            onChange={(e) => setF({ ...f, max_output_tokens: Number(e.target.value) })} />
          <InputField label="Temperature" type="number" step={0.1} min={0} max={1.5} value={f.temperature} error={fe.temperature}
            hint="Lower is more literal. 0.2 is a good default." onChange={(e) => setF({ ...f, temperature: Number(e.target.value) })} />
        </div>
        <div className="space-y-2 text-sm">
          {f.kind === "openai_compatible" && (
            <label className="flex items-center gap-2"><input type="checkbox" className="h-4 w-4" checked={f.json_mode} onChange={(e) => setF({ ...f, json_mode: e.target.checked })} />
              Request JSON mode (falls back automatically if the server doesn't support it)</label>
          )}
          <label className="flex items-center gap-2"><input type="checkbox" className="h-4 w-4" checked={f.enabled} onChange={(e) => setF({ ...f, enabled: e.target.checked })} />
            {basePath.startsWith("/admin") ? "Enabled — offer this provider to users" : "Enabled"}</label>
          {editing?.has_key && (
            <label className="flex items-center gap-2"><input type="checkbox" className="h-4 w-4" checked={clearKey} onChange={(e) => { setClearKey(e.target.checked); setF({ ...f, api_key: "" }); }} /> Remove the saved API key</label>
          )}
        </div>
        <p className="text-xs text-muted">API keys are encrypted on the server and never shown again or sent to your browser.</p>
      </div>
    </Modal>
  );
}

function TestResult({ result }: { result: AITestResult }) {
  return (
    <div className="mt-1 text-xs" role="status">
      <p className={`flex items-center gap-1 font-medium ${result.ok ? "text-emerald-700" : "text-red-700"}`}>
        {result.ok ? <CheckCircle2 className="h-3.5 w-3.5 shrink-0" aria-hidden /> : <XCircle className="h-3.5 w-3.5 shrink-0" aria-hidden />}{result.message}
      </p>
      {result.details?.length ? (
        <ul className="ml-5 mt-1 list-disc space-y-0.5 text-muted">{result.details.map((d) => <li key={d} className="break-words">{d}</li>)}</ul>
      ) : null}
    </div>
  );
}

/** List, add, edit, test and delete providers at an endpoint ("/ai/providers" for personal, "/admin/ai/providers" for shared). */
export function ProviderManager({ basePath, presets, emptyText, privateNote }: {
  basePath: string; presets: AIPreset[]; emptyText: string; privateNote: string;
}) {
  const qc = useQueryClient();
  const toast = useToast();
  const list = useQuery({ queryKey: [basePath], queryFn: () => api.get<AIProvider[]>(basePath) });
  const [editing, setEditing] = useState<AIProvider | null | "new">(null);
  const [results, setResults] = useState<Record<string, AITestResult>>({});
  const test = useMutation({
    mutationFn: (id: string) => api.post<AITestResult>(`${basePath}/${id}/test`),
    onSuccess: (r, id) => setResults((prev) => ({ ...prev, [id]: r })),
    onError: (e, id) => setResults((prev) => ({ ...prev, [id]: { ok: false, message: errorMessage(e) } })),
  });
  const remove = useMutation({
    mutationFn: (id: string) => api.delete(`${basePath}/${id}`),
    onSuccess: () => { qc.invalidateQueries({ queryKey: [basePath] }); qc.invalidateQueries({ queryKey: AI_STATUS_KEY }); },
    onError: (e) => toast(errorMessage(e), "error"),
  });
  return (
    <div>
      {list.isError && <Alert>{errorMessage(list.error)}</Alert>}
      {list.data?.length ? (
        <ul className="divide-y divide-line rounded-lg border border-line">
          {list.data.map((p) => (
            <li key={p.id} className="p-3 text-sm">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-medium">{p.label}</span>
                {!p.enabled && <Badge>Disabled</Badge>}
                {p.reasoning && p.reasoning !== "auto" && <Badge>Reasoning: {p.reasoning}</Badge>}
                <Badge tone="blue">{p.kind === "anthropic" ? "Anthropic" : "OpenAI-compatible"}</Badge>
                <span className="ml-auto flex gap-1">
                  <Button size="sm" variant="ghost" icon={<Plug className="h-4 w-4" />} loading={test.isPending && test.variables === p.id} onClick={() => test.mutate(p.id)}>Test</Button>
                  <button className="rounded p-1.5 text-muted hover:bg-slate-100" aria-label={`Edit ${p.label}`} onClick={() => setEditing(p)}><Pencil className="h-4 w-4" /></button>
                  <button className="rounded p-1.5 text-muted hover:bg-red-50 hover:text-red-600" aria-label={`Delete ${p.label}`}
                    onClick={() => { if (confirm(`Delete “${p.label}”?`)) remove.mutate(p.id); }}><Trash2 className="h-4 w-4" /></button>
                </span>
              </div>
              <p className="mt-0.5 font-mono text-xs text-muted">{p.model} · {p.base_url}{p.has_key ? ` · key ${p.key_hint}` : " · no key"}</p>
              {results[p.id] && <TestResult result={results[p.id]!} />}
            </li>
          ))}
        </ul>
      ) : list.isLoading ? null : <p className="text-sm text-muted">{emptyText}</p>}
      <Button className="mt-3" size="sm" variant="soft" icon={<Plus className="h-4 w-4" />} onClick={() => setEditing("new")}>Add provider</Button>
      {editing && (
        <ProviderModal basePath={basePath} presets={presets} editing={editing === "new" ? null : editing}
          privateNote={privateNote} onClose={() => setEditing(null)} />
      )}
    </div>
  );
}

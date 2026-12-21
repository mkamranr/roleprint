import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, BarChart3, Bot, ScrollText, ShieldCheck } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { Navigate } from "react-router-dom";
import { Alert, Badge, Button, Card, InputField, PageHeader, PageLoader, SelectField, useToast } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { AIPolicy, AIStatus } from "@/lib/types";
import { ProviderManager } from "@/features/ai/ProviderManager";

interface Diagnostics {
  app_version: string;
  python_version: string;
  environment: string;
  database: { ok: boolean; engine: string };
  migration: string;
  storage_writable: boolean;
  queue: { enabled: boolean };
  smtp_configured: boolean;
  ai_enabled: boolean;
  users: number;
}
interface AuditRow { id: string; action: string; entity_type: string; meta: Record<string, unknown> | null; created_at: string }
interface Analytics { enabled: boolean; days: number; since: string; totals: Record<string, number>; by_day: Record<string, Record<string, number>> }
interface Usage { today: { action: string; status: string; requests: number; input_tokens: number; output_tokens: number }[]; total_today: number }

function Panel({ icon, title, children }: { icon: ReactNode; title: string; children: ReactNode }) {
  return (
    <Card className="p-5">
      <h2 className="mb-4 flex items-center gap-2 font-semibold">{icon}{title}</h2>
      {children}
    </Card>
  );
}

function AIPolicyPanel() {
  const qc = useQueryClient();
  const toast = useToast();
  const policy = useQuery({ queryKey: ["admin", "ai-policy"], queryFn: () => api.get<AIPolicy>("/admin/ai/policy") });
  const status = useQuery({ queryKey: ["ai", "status"], queryFn: () => api.get<AIStatus>("/ai/status") });
  const usage = useQuery({ queryKey: ["admin", "ai-usage"], queryFn: () => api.get<Usage>("/admin/ai/usage") });
  const [limits, setLimits] = useState({ user_daily_limit: 0, global_daily_limit: 0 });
  useEffect(() => {
    if (policy.data) setLimits({ user_daily_limit: policy.data.user_daily_limit, global_daily_limit: policy.data.global_daily_limit });
  }, [policy.data]);
  const save = useMutation({
    mutationFn: (body: Partial<AIPolicy>) => api.patch<AIPolicy>("/admin/ai/policy", body),
    onSuccess: (p) => {
      qc.setQueryData(["admin", "ai-policy"], p);
      qc.invalidateQueries({ queryKey: ["ai"] });
      qc.invalidateQueries({ queryKey: ["me"] });
      toast("AI policy saved");
    },
    onError: (e) => toast(errorMessage(e), "error"),
  });
  if (!policy.data) return policy.isError ? <Alert>{errorMessage(policy.error)}</Alert> : <PageLoader />;
  const p = policy.data;
  return (
    <div className="space-y-5 text-sm">
      {!p.installation_enabled && (
        <Alert tone="amber">AI is switched off for this installation (<code>AI_ENABLED=false</code>). Set it to <code>true</code> in the environment and restart to allow AI; the settings below take effect then.</Alert>
      )}
      <div className="space-y-2">
        <label className="flex items-center gap-2"><input type="checkbox" className="h-4 w-4" checked={p.enabled} onChange={(e) => save.mutate({ enabled: e.target.checked })} />
          Offer AI assistance to users</label>
        <label className="flex items-center gap-2"><input type="checkbox" className="h-4 w-4" checked={p.allow_user_providers} onChange={(e) => save.mutate({ allow_user_providers: e.target.checked })} />
          Let users add their own providers (local models or their own API keys)</label>
        <p className="text-xs text-muted">Personal providers on local/private addresses: <strong>{p.allow_private_endpoints ? "allowed" : "blocked"}</strong> (<code>AI_ALLOW_PRIVATE_ENDPOINTS</code>). Shared providers may always use local addresses.</p>
      </div>
      <div className="grid gap-3 sm:grid-cols-[1fr_1fr_auto] sm:items-end">
        <InputField label="Requests per user per day" type="number" min={0} value={limits.user_daily_limit}
          onChange={(e) => setLimits({ ...limits, user_daily_limit: Number(e.target.value) })} />
        <InputField label="Requests per day (whole installation)" type="number" min={0} value={limits.global_daily_limit}
          onChange={(e) => setLimits({ ...limits, global_daily_limit: Number(e.target.value) })} />
        <Button className="mb-0.5" variant="secondary" loading={save.isPending} onClick={() => save.mutate(limits)}>Save limits</Button>
      </div>
      <div>
        <p className="mb-1 font-medium">Shared providers</p>
        <p className="mb-3 text-muted">Offered to every user. Keys are encrypted with <code>APP_ENCRYPTION_KEY</code> and never shown again.</p>
        <ProviderManager basePath="/admin/ai/providers" presets={status.data?.presets ?? []} emptyText="No shared provider yet."
          privateNote="Shared providers may use local addresses, e.g. http://host.docker.internal:11434/v1 for Ollama on the Docker host." />
      </div>
      <div>
        <p className="mb-2 font-medium">Usage today ({usage.data?.total_today ?? 0} requests)</p>
        {usage.data?.today.length ? (
          <table className="w-full text-left text-xs">
            <thead className="text-muted"><tr><th className="py-1">Action</th><th>Status</th><th>Requests</th><th>Tokens in / out</th></tr></thead>
            <tbody>{usage.data.today.map((u) => (
              <tr key={u.action + u.status} className="border-t border-line">
                <td className="py-1">{u.action}</td><td>{u.status}</td><td>{u.requests}</td><td>{u.input_tokens} / {u.output_tokens}</td>
              </tr>
            ))}</tbody>
          </table>
        ) : <p className="text-xs text-muted">No AI requests today.</p>}
      </div>
    </div>
  );
}

const EVENT_LABELS: Record<string, string> = {
  "auth.register": "Accounts created",
  "account.deleted": "Accounts deleted",
  "import.created": "Resumes uploaded for import",
  "import.confirmed": "Imports confirmed",
  "resume.created": "Resumes created",
  "resume.tailored": "Tailored resumes",
  "resume.exported": "Resume exports",
  "jobmatch.analyzed": "Job analyses",
  "cover_letter.created": "Cover letters created",
  "cover_letter.exported": "Cover letter exports",
  "ai.action": "AI requests",
  "ai.suggestions_applied": "AI suggestions applied",
};

/** Anonymous daily counters (no user ids). Shown as a table so every value is readable without the bars. */
function ProductUsagePanel() {
  const [days, setDays] = useState("30");
  const q = useQuery({ queryKey: ["admin", "analytics", days], queryFn: () => api.get<Analytics>(`/admin/analytics?days=${days}`) });
  if (q.isError) return <Alert>{errorMessage(q.error)}</Alert>;
  if (!q.data) return <PageLoader />;
  const rows = Object.entries(EVENT_LABELS).map(([key, label]) => ({ key, label, n: q.data.totals[key] ?? 0 }));
  const max = Math.max(1, ...rows.map((r) => r.n));
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <p className="max-w-md text-xs text-muted">Anonymous daily counts. No user IDs, IP addresses or content are stored, so these can't be linked to anyone.</p>
        <div className="w-40"><SelectField label="Period" value={days} onChange={(e) => setDays(e.target.value)}
          options={[{ value: "7", label: "Last 7 days" }, { value: "30", label: "Last 30 days" }, { value: "90", label: "Last 90 days" }]} /></div>
      </div>
      {!q.data.enabled && <Alert tone="blue">Analytics are switched off (ANALYTICS_ENABLED=false). Existing counts are shown, and no new events are recorded.</Alert>}
      <table className="w-full text-sm">
        <caption className="sr-only">Feature usage since {q.data.since}</caption>
        <thead className="text-left text-xs uppercase tracking-wide text-muted">
          <tr><th className="py-1.5 font-medium">Event</th><th className="py-1.5 text-right font-medium">Count</th><th className="hidden w-2/5 py-1.5 sm:table-cell"><span className="sr-only">Relative volume</span></th></tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.key} className="border-t border-line">
              <td className="py-1.5">{r.label}</td>
              <td className="py-1.5 text-right tabular-nums">{r.n.toLocaleString()}</td>
              <td className="hidden py-1.5 pl-3 sm:table-cell" aria-hidden>
                <div className="h-2 rounded-full bg-slate-100"><div className="h-2 rounded-full bg-brand-500" style={{ width: `${(r.n / max) * 100}%` }} /></div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function AdminPage() {
  const { me } = useAuth();
  const isAdmin = me?.user.role === "admin";
  const diag = useQuery({ queryKey: ["admin", "diagnostics"], queryFn: () => api.get<Diagnostics>("/admin/diagnostics"), enabled: isAdmin });
  const logs = useQuery({ queryKey: ["admin", "audit"], queryFn: () => api.get<AuditRow[]>("/admin/audit-logs?limit=50"), enabled: isAdmin });
  if (!isAdmin) return <Navigate to="/app" replace />;
  const d = diag.data;
  return (
    <div className="space-y-5">
      <PageHeader icon={<ShieldCheck className="h-6 w-6" />} title="Admin Console" subtitle="Installation health, AI configuration and audit trail." />
      <div className="grid gap-5 xl:grid-cols-3">
        <div className="space-y-5 xl:col-span-2">
          <Panel icon={<Bot className="h-4 w-4 text-brand-600" />} title="AI configuration"><AIPolicyPanel /></Panel>
          <Panel icon={<BarChart3 className="h-4 w-4 text-brand-600" />} title="Product usage"><ProductUsagePanel /></Panel>
        </div>
        <div className="space-y-5">
          <Panel icon={<Activity className="h-4 w-4 text-brand-600" />} title="System health">
            {!d ? (diag.isError ? <Alert>{errorMessage(diag.error)}</Alert> : <PageLoader />) : (
              <dl className="grid grid-cols-2 gap-y-2 text-sm">
                <dt className="text-muted">Version</dt><dd>{d.app_version} ({d.environment})</dd>
                <dt className="text-muted">Database</dt><dd><Badge tone={d.database.ok ? "green" : "red"}>{d.database.engine} {d.database.ok ? "OK" : "down"}</Badge></dd>
                <dt className="text-muted">Migration</dt><dd className="font-mono text-xs">{d.migration}</dd>
                <dt className="text-muted">Storage</dt><dd><Badge tone={d.storage_writable ? "green" : "red"}>{d.storage_writable ? "writable" : "not writable"}</Badge></dd>
                <dt className="text-muted">Email (SMTP)</dt><dd>{d.smtp_configured ? "configured" : "not configured"}</dd>
                <dt className="text-muted">Background queue</dt><dd>{d.queue.enabled ? "enabled" : "off"}</dd>
                <dt className="text-muted">AI</dt><dd>{d.ai_enabled ? "allowed" : "off"}</dd>
                <dt className="text-muted">Users</dt><dd>{d.users}</dd>
                <dt className="text-muted">Python</dt><dd>{d.python_version}</dd>
              </dl>
            )}
          </Panel>
          <Panel icon={<ScrollText className="h-4 w-4 text-brand-600" />} title="Recent audit events">
            {logs.isError && <Alert>{errorMessage(logs.error)}</Alert>}
            <ul className="max-h-96 space-y-2 overflow-auto text-xs" tabIndex={0} aria-label="Recent audit events">
              {(logs.data ?? []).map((l) => (
                <li key={l.id} className="border-b border-line pb-1.5">
                  <span className="font-mono font-medium">{l.action}</span>
                  <span className="block text-muted">
                    {new Date(l.created_at).toLocaleString()}
                    {l.meta && Object.keys(l.meta).length ? ` · ${Object.entries(l.meta).map(([k, v]) => `${k}=${String(v)}`).join(", ")}` : ""}
                  </span>
                </li>
              ))}
            </ul>
          </Panel>
        </div>
      </div>
    </div>
  );
}

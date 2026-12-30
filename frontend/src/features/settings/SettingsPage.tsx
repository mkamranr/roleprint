import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Bot, Download, LogOut, Settings, ShieldCheck, Trash2, Upload, UserCog } from "lucide-react";
import { useRef, useState, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { Alert, Button, Card, InputField, Modal, PageHeader, SelectField, useToast } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { CAREER_STAGES, COUNTRIES, LANGUAGES, ROLE_FAMILIES } from "@/lib/reference";
import type { AIStatus, Me } from "@/lib/types";
import { AI_STATUS_KEY, ConsentCard, useAIStatus } from "@/features/ai/AIAssist";
import { ProviderManager } from "@/features/ai/ProviderManager";

function Section({ icon, title, desc, children }: { icon: ReactNode; title: string; desc: string; children: ReactNode }) {
  return (
    <Card className="grid gap-6 p-6 md:grid-cols-3">
      <div>
        <p className="flex items-center gap-2 font-semibold">{icon}{title}</p>
        <p className="mt-1 text-sm text-muted">{desc}</p>
      </div>
      <div className="md:col-span-2">{children}</div>
    </Card>
  );
}

function download(filename: string, data: unknown) {
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

/** Why AI is unavailable (installation switch vs. administrator), from the status endpoint. */
function AIOff() {
  const st = useAIStatus();
  return (
    <Alert tone="blue">{st.data?.reason || "AI features are turned off on this installation."} Editing, templates, quality checks and exports all work without AI.</Alert>
  );
}

function AISettings({ onMe }: { onMe: (m: Me) => void }) {
  const qc = useQueryClient();
  const toast = useToast();
  const st = useAIStatus();
  const prefs = useMutation({
    mutationFn: (body: Record<string, unknown>) => api.patch<AIStatus>("/ai/preferences", body),
    onMutate: (body) => {
      // Reflect checkbox changes immediately; the server response replaces this.
      const prev = qc.getQueryData<AIStatus>(AI_STATUS_KEY);
      if (prev) {
        qc.setQueryData<AIStatus>(AI_STATUS_KEY, {
          ...prev,
          ...(body.enabled !== undefined ? { enabled: Boolean(body.enabled) } : {}),
          ...(body.redact_contact !== undefined ? { redact_contact: Boolean(body.redact_contact) } : {}),
        });
      }
      return { prev };
    },
    onSuccess: async (s) => {
      qc.setQueryData(AI_STATUS_KEY, s);
      onMe(await api.get<Me>("/me"));
    },
    onError: (e, _body, ctx) => {
      if (ctx?.prev) qc.setQueryData(AI_STATUS_KEY, ctx.prev);
      toast(errorMessage(e), "error");
    },
  });
  const withdraw = useMutation({
    mutationFn: () => api.delete<AIStatus>("/ai/consent"),
    onSuccess: (s) => { qc.setQueryData(AI_STATUS_KEY, s); toast("Consent withdrawn. AI assistance is off."); },
  });
  if (!st.data) return st.isError ? <Alert>{errorMessage(st.error)}</Alert> : null;
  const s = st.data;
  return (
    <div className="space-y-4 text-sm">
      <label className="flex items-center gap-2">
        <input type="checkbox" className="h-4 w-4" checked={s.enabled} onChange={(e) => prefs.mutate({ enabled: e.target.checked })} />
        Enable AI-assisted suggestions
      </label>
      <label className="flex items-center gap-2">
        <input type="checkbox" className="h-4 w-4" checked={s.redact_contact} onChange={(e) => prefs.mutate({ redact_contact: e.target.checked })} />
        Remove my name, email, phone and location before anything is sent to an AI provider
      </label>
      {s.providers.length > 0 ? (
        <SelectField label="Provider" value={s.selected?.ref ?? ""} onChange={(e) => prefs.mutate({ provider_ref: e.target.value })}
          hint="Changing provider asks for your consent again."
          options={s.providers.map((p) => ({ value: p.ref, label: `${p.label} · ${p.model}${p.scope === "user" ? " (yours)" : " (shared)"}` }))} />
      ) : <p className="text-muted">{s.reason_code === "no_provider" ? s.reason
        : `No provider is available yet${s.allow_user_providers ? " — add your own below." : ". Ask your administrator to add one."}`}</p>}
      {s.enabled && s.selected && !s.consented && <ConsentCard status={s} />}
      {s.consented && (
        <p className="flex flex-wrap items-center gap-2 text-muted">You've agreed to use {s.selected?.label}. {s.used_today}/{s.daily_limit} requests used today.
          <button className="font-medium text-brand-700" onClick={() => withdraw.mutate()}>Withdraw consent</button></p>
      )}
      {s.allow_user_providers && (
        <div className="border-t border-line pt-4">
          <p className="font-medium">Your own providers</p>
          <p className="mb-3 text-muted">Use a model running on your machine (Ollama, LM Studio, vLLM, llama.cpp) or your own API key for OpenRouter, OpenAI, Anthropic, Groq and others.</p>
          <ProviderManager basePath="/ai/providers" presets={s.presets} emptyText="You haven't added a provider."
            privateNote={s.allow_private_endpoints
              ? "Local addresses such as http://localhost:11434/v1 are allowed. In Docker, use http://host.docker.internal:11434/v1."
              : "Local/private addresses are disabled for personal providers here; an administrator can add them as shared providers."} />
        </div>
      )}
    </div>
  );
}

export function SettingsPage() {
  const { me, setMe } = useAuth();
  const qc = useQueryClient();
  const toast = useToast();
  const navigate = useNavigate();
  const fileRef = useRef<HTMLInputElement>(null);
  const [prefs, setPrefs] = useState({
    full_name: me?.user.full_name ?? "",
    country_code: me?.settings.country_code ?? "",
    career_stage: me?.settings.career_stage ?? "",
    role_family: me?.settings.role_family ?? "",
    language: me?.settings.language ?? "en-US",
  });
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [del, setDel] = useState({ password: "", confirm: "" });

  const savePrefs = useMutation({
    mutationFn: (body: Record<string, unknown>) => api.patch<Me>("/settings", body),
    onSuccess: (m) => { setMe(m); toast("Settings saved"); },
    onError: (e) => toast(errorMessage(e), "error"),
  });

  const deleteAccount = useMutation({
    mutationFn: () => api.post("/account/delete", del),
    onSuccess: () => { setMe(null); navigate("/", { replace: true }); },
  });

  if (!me) return null;

  const exportAccount = async () => {
    try {
      download(`roleprint-account-${new Date().toISOString().slice(0, 10)}.json`, await api.get("/account/export"));
    } catch (e) { toast(errorMessage(e), "error"); }
  };
  const exportProfile = async () => {
    try {
      download("roleprint-career-dna.json", await api.get("/profile/export"));
    } catch (e) { toast(errorMessage(e), "error"); }
  };
  const importProfile = async (file: File) => {
    if (!confirm("Importing replaces your current Career DNA (resumes are not changed). Continue?")) return;
    try {
      if (file.size > 2_000_000) throw new Error("File is too large (max 2 MB).");
      const json = JSON.parse(await file.text());
      await api.post("/profile/import", json);
      qc.invalidateQueries({ queryKey: ["profile"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
      toast("Career DNA imported");
    } catch (e) {
      toast(e instanceof SyntaxError ? "That file isn't valid JSON." : errorMessage(e), "error");
    }
  };
  const logoutAll = async () => {
    if (!confirm("Sign out of Roleprint on every device, including this one?")) return;
    await api.post("/auth/logout-all");
    setMe(null);
    navigate("/login");
  };

  return (
    <div className="space-y-5">
      <PageHeader icon={<Settings className="h-6 w-6" />} title="Settings" subtitle={`Signed in as ${me.user.email}`} />

      <Section icon={<UserCog className="h-4 w-4 text-brand-600" />} title="Profile & preferences" desc="Used for guidance and defaults on new resumes.">
        <div className="grid gap-4 sm:grid-cols-2">
          <InputField label="Full name" value={prefs.full_name} maxLength={200} onChange={(e) => setPrefs({ ...prefs, full_name: e.target.value })} />
          <SelectField label="Default target country" value={prefs.country_code} onChange={(e) => setPrefs({ ...prefs, country_code: e.target.value })}
            options={[{ value: "", label: "Not set" }, ...COUNTRIES.map((c) => ({ value: c.code, label: `${c.flag} ${c.name}` }))]} />
          <SelectField label="Career stage" value={prefs.career_stage} onChange={(e) => setPrefs({ ...prefs, career_stage: e.target.value })}
            options={[{ value: "", label: "Not set" }, ...CAREER_STAGES]} />
          <SelectField label="Role family" value={prefs.role_family} onChange={(e) => setPrefs({ ...prefs, role_family: e.target.value })}
            options={[{ value: "", label: "Not set" }, ...ROLE_FAMILIES.map((r) => ({ value: r, label: r }))]} />
          <SelectField label="Document language" value={prefs.language} onChange={(e) => setPrefs({ ...prefs, language: e.target.value })} options={LANGUAGES} />
        </div>
        <Button className="mt-4" loading={savePrefs.isPending} onClick={() => savePrefs.mutate(prefs)}>Save preferences</Button>
      </Section>

      <div id="ai">
        <Section icon={<Bot className="h-4 w-4 text-brand-600" />} title="AI assistance" desc="Optional. Roleprint works fully without AI.">
          {me.ai_available ? <AISettings onMe={setMe} /> : <AIOff />}
          <p className="mt-3 text-xs text-muted">AI suggestions always need your approval before they change anything. Roleprint never sends your data anywhere unless you ask for a suggestion.</p>
        </Section>
      </div>

      <Section icon={<Download className="h-4 w-4 text-brand-600" />} title="Your data" desc="Export everything at any time — free, always.">
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" icon={<Download className="h-4 w-4" />} onClick={exportAccount}>Export all account data</Button>
          <Button variant="secondary" icon={<Download className="h-4 w-4" />} onClick={exportProfile}>Export Career DNA (JSON)</Button>
          <Button variant="secondary" icon={<Upload className="h-4 w-4" />} onClick={() => fileRef.current?.click()}>Import Career DNA (JSON)</Button>
          <input ref={fileRef} type="file" accept="application/json,.json" className="hidden"
            onChange={(e) => { const f = e.target.files?.[0]; if (f) importProfile(f); e.target.value = ""; }} />
        </div>
      </Section>

      <Section icon={<ShieldCheck className="h-4 w-4 text-brand-600" />} title="Security" desc="Manage your sessions.">
        <Button variant="secondary" icon={<LogOut className="h-4 w-4" />} onClick={logoutAll}>Sign out of all devices</Button>
        {!me.user.email_verified && (
          <div className="mt-4">
            <Button variant="ghost" size="sm" onClick={async () => {
              try { await api.post("/auth/resend-verification"); toast("Verification email sent"); } catch (e) { toast(errorMessage(e), "error"); }
            }}>Resend verification email</Button>
          </div>
        )}
      </Section>

      <Section icon={<Trash2 className="h-4 w-4 text-red-600" />} title="Delete account" desc="Permanently delete your account, Career DNA, resumes, versions and exported files.">
        <Button variant="danger" onClick={() => setDeleteOpen(true)}>Delete my account</Button>
      </Section>

      <Modal open={deleteOpen} onClose={() => setDeleteOpen(false)} title="Delete your account permanently?"
        footer={<>
          <Button variant="secondary" onClick={() => setDeleteOpen(false)}>Cancel</Button>
          <Button variant="danger" loading={deleteAccount.isPending} disabled={del.confirm !== "DELETE" || !del.password} onClick={() => deleteAccount.mutate()}>Delete permanently</Button>
        </>}>
        <div className="space-y-4">
          <Alert tone="amber">This can't be undone. Consider exporting your data first. Copies in encrypted backups expire according to the installation's retention policy.</Alert>
          {deleteAccount.error && <Alert>{errorMessage(deleteAccount.error)}</Alert>}
          <InputField label="Your password" type="password" autoComplete="current-password" value={del.password} onChange={(e) => setDel({ ...del, password: e.target.value })} />
          <InputField label='Type "DELETE" to confirm' value={del.confirm} onChange={(e) => setDel({ ...del, confirm: e.target.value })} />
        </div>
      </Modal>
    </div>
  );
}

import { clsx } from "clsx";
import { ArrowLeft, ArrowRight, Check } from "lucide-react";
import { useState, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { Alert, Button, InputField, Logo } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { CAREER_STAGES, COUNTRIES, LANGUAGES, ROLE_FAMILIES } from "@/lib/reference";
import type { Me } from "@/lib/types";

const STEPS = ["About you", "Target market", "Career stage", "Role family"];

function Choice({ selected, onClick, children }: { selected: boolean; onClick: () => void; children: ReactNode }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-pressed={selected}
      className={clsx(
        "flex items-center justify-between gap-3 rounded-xl border px-4 py-3 text-left text-sm transition-colors",
        selected ? "border-brand-500 bg-brand-50 text-brand-900 ring-2 ring-brand-100" : "border-line bg-white hover:border-brand-200",
      )}
    >
      <span className="flex items-center gap-3">{children}</span>
      {selected && <Check className="h-4 w-4 text-brand-600" aria-hidden />}
    </button>
  );
}

export function OnboardingPage() {
  const { me, setMe } = useAuth();
  const navigate = useNavigate();
  const [step, setStep] = useState(0);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [data, setData] = useState({
    full_name: me?.user.full_name ?? "",
    country_code: me?.settings.country_code ?? "",
    language: me?.settings.language ?? "en-US",
    career_stage: me?.settings.career_stage ?? "",
    role_family: me?.settings.role_family ?? "",
  });

  const finish = async (skipAll = false) => {
    setBusy(true);
    setError("");
    try {
      const body = skipAll ? { complete_onboarding: true } : { ...data, complete_onboarding: true };
      const updated = await api.patch<Me>("/settings", body);
      setMe(updated);
      navigate("/app", { replace: true });
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const next = () => (step < STEPS.length - 1 ? setStep(step + 1) : finish());

  return (
    <div className="min-h-screen bg-canvas">
      <header className="flex items-center justify-between px-6 py-5">
        <Logo />
        <Button variant="ghost" size="sm" onClick={() => finish(true)} disabled={busy}>
          Skip for now
        </Button>
      </header>
      <main className="mx-auto max-w-xl px-6 pb-16 pt-6">
        <ol className="mb-8 flex gap-2" aria-label="Progress">
          {STEPS.map((s, i) => (
            <li key={s} className="flex-1" aria-current={i === step ? "step" : undefined}>
              <div className={clsx("h-1.5 rounded-full", i <= step ? "bg-brand-600" : "bg-slate-200")} />
              <span className={clsx("mt-2 block text-xs", i === step ? "font-medium text-ink" : "text-muted")}>{s}</span>
            </li>
          ))}
        </ol>

        <div className="card p-6 sm:p-8">
          {error && <div className="mb-4"><Alert>{error}</Alert></div>}

          {step === 0 && (
            <section className="space-y-5">
              <div>
                <h1 className="text-xl font-bold">Welcome to Roleprint 👋</h1>
                <p className="mt-1 text-sm text-muted">A few quick questions help us tailor guidance. You can change these at any time.</p>
              </div>
              <InputField label="Your full name" value={data.full_name} onChange={(e) => setData({ ...data, full_name: e.target.value })} autoComplete="name" />
              <fieldset>
                <legend className="label">Preferred document language</legend>
                <div className="grid gap-2 sm:grid-cols-2">
                  {LANGUAGES.map((l) => (
                    <Choice key={l.value} selected={data.language === l.value} onClick={() => setData({ ...data, language: l.value })}>
                      {l.label}
                    </Choice>
                  ))}
                </div>
              </fieldset>
            </section>
          )}

          {step === 1 && (
            <section>
              <h1 className="text-xl font-bold">Where are you applying?</h1>
              <p className="mt-1 text-sm text-muted">Conventions differ by country — photo policy, length, terminology. Pick your main target market.</p>
              <div className="mt-5 grid gap-2 sm:grid-cols-2">
                {COUNTRIES.map((c) => (
                  <Choice key={c.code} selected={data.country_code === c.code} onClick={() => setData({ ...data, country_code: c.code })}>
                    <span className="text-lg" aria-hidden>{c.flag}</span>
                    {c.name}
                  </Choice>
                ))}
              </div>
            </section>
          )}

          {step === 2 && (
            <section>
              <h1 className="text-xl font-bold">Which best describes your career stage?</h1>
              <p className="mt-1 text-sm text-muted">This shapes length guidance and section emphasis.</p>
              <div className="mt-5 grid gap-2">
                {CAREER_STAGES.map((s) => (
                  <Choice key={s.value} selected={data.career_stage === s.value} onClick={() => setData({ ...data, career_stage: s.value })}>
                    {s.label}
                  </Choice>
                ))}
              </div>
            </section>
          )}

          {step === 3 && (
            <section>
              <h1 className="text-xl font-bold">What kind of roles are you targeting?</h1>
              <div className="mt-5 grid gap-2 sm:grid-cols-2">
                {ROLE_FAMILIES.map((r) => (
                  <Choice key={r} selected={data.role_family === r} onClick={() => setData({ ...data, role_family: r })}>
                    {r}
                  </Choice>
                ))}
              </div>
            </section>
          )}

          <div className="mt-8 flex items-center justify-between">
            <Button variant="ghost" onClick={() => setStep(step - 1)} disabled={step === 0} icon={<ArrowLeft className="h-4 w-4" />}>
              Back
            </Button>
            <div className="flex gap-2">
              {step > 0 && step < STEPS.length - 1 && (
                <Button variant="secondary" onClick={() => setStep(step + 1)}>Skip</Button>
              )}
              <Button onClick={next} loading={busy}>
                {step === STEPS.length - 1 ? "Finish" : "Continue"}
                {step < STEPS.length - 1 && <ArrowRight className="h-4 w-4" />}
              </Button>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}

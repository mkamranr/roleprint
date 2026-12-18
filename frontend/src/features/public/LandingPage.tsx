import { ArrowRight, Check, Database, FileCheck2, FileText, Globe2, Lock, ShieldCheck, Sparkles, Target } from "lucide-react";
import { Link } from "react-router-dom";
import { Logo } from "@/components/ui";
import { useTemplates } from "@/features/resumes/CreateResumeModal";
import { ResumePreview } from "@/features/resumes/preview/ResumePreview";
import { AtsBadge, SAMPLE } from "@/features/templates/TemplatesPage";
import { useAuth } from "@/lib/auth";

const STEPS = [
  { icon: <Database className="h-5 w-5" />, title: "Build your Career DNA once", body: "Experience, achievements, skills and the evidence behind them — stored in one reusable profile." },
  { icon: <FileText className="h-5 w-5" />, title: "Create targeted resumes", body: "Spin up versions for different roles and countries. Switch templates without losing a word." },
  { icon: <Target className="h-5 w-5" />, title: "Tailor with evidence", body: "Match against job descriptions using what you've actually done — no invented claims." },
  { icon: <FileCheck2 className="h-5 w-5" />, title: "Export with confidence", body: "Text-based PDF and editable DOCX, re-checked after export so the text is really there." },
];

const FAQ = [
  { q: "Is Roleprint free?", a: "Building your profile, creating resumes and exporting PDF/DOCX are free in this release. Exporting your data is always free." },
  { q: "Do you guarantee my resume will pass an ATS?", a: "No one honestly can. ATS behaviour varies by vendor and employer. We design ATS-oriented templates — single column, standard headings, real text — and verify every export can be read back." },
  { q: "Does Roleprint use AI?", a: "AI is optional and off by default. Everything works without it. When enabled, suggestions always need your approval and your data is never used to train models." },
  { q: "Can I take my data with me?", a: "Yes. Export your full account or Career DNA as JSON at any time, and delete your account permanently from Settings." },
];

export function LandingPage() {
  const { me } = useAuth();
  const templates = useTemplates();
  const cta = me ? { to: "/app", label: "Open your dashboard" } : { to: "/register", label: "Create your free account" };

  return (
    <div className="min-h-screen bg-canvas text-ink">
      <header className="sticky top-0 z-30 border-b border-line bg-white/90 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4">
          <Logo />
          <nav className="flex items-center gap-2" aria-label="Main">
            <a href="#how" className="hidden px-3 text-sm text-slate-600 hover:text-ink sm:inline">How it works</a>
            <a href="#templates" className="hidden px-3 text-sm text-slate-600 hover:text-ink sm:inline">Templates</a>
            <a href="#faq" className="hidden px-3 text-sm text-slate-600 hover:text-ink sm:inline">FAQ</a>
            {!me && <Link to="/login" className="px-3 text-sm font-medium text-slate-700 hover:text-ink">Sign in</Link>}
            <Link to={cta.to} className="inline-flex h-8 items-center rounded-lg bg-brand-600 px-3 text-sm font-medium text-white hover:bg-brand-700">
              {me ? "Dashboard" : "Get started"}
            </Link>
          </nav>
        </div>
      </header>

      <main>
        <section className="mx-auto grid max-w-6xl items-center gap-10 px-4 py-16 lg:grid-cols-2 lg:py-24">
          <div>
            <p className="chip mb-4 inline-flex items-center gap-1.5"><Sparkles className="h-3.5 w-3.5" /> Evidence-first career documents</p>
            <h1 className="text-4xl font-bold leading-tight tracking-tight sm:text-5xl">
              One career profile.<br /><span className="text-brand-600">Every resume you need.</span>
            </h1>
            <p className="mt-5 max-w-xl text-lg text-slate-600">
              Roleprint turns your real experience into tailored, ATS-oriented resumes for every role and country — without retyping, and without inventing anything.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link to={cta.to} className="inline-flex h-12 items-center gap-2 rounded-lg bg-brand-600 px-6 font-medium text-white hover:bg-brand-700">
                {cta.label} <ArrowRight className="h-4 w-4" />
              </Link>
              <a href="#how" className="inline-flex h-12 items-center rounded-lg border border-line bg-white px-6 font-medium text-slate-700 hover:bg-slate-50">
                See how it works
              </a>
            </div>
            <ul className="mt-6 flex flex-wrap gap-x-5 gap-y-2 text-sm text-slate-600">
              {["Free PDF & DOCX export", "No credit card", "Your data, exportable anytime"].map((t) => (
                <li key={t} className="flex items-center gap-1.5"><Check className="h-4 w-4 text-emerald-600" />{t}</li>
              ))}
            </ul>
          </div>
          <div className="relative mx-auto h-[460px] w-full max-w-md overflow-hidden rounded-2xl border border-line bg-[#EEF2F8] shadow-sm" aria-hidden>
            {templates.data?.[0] && (
              <div className="pointer-events-none absolute left-1/2 top-6 -translate-x-1/2 shadow-lg" style={{ zoom: 0.5 }}>
                <ResumePreview content={SAMPLE} template={templates.data[0].style} />
              </div>
            )}
          </div>
        </section>

        <section id="how" className="border-y border-line bg-white py-16">
          <div className="mx-auto max-w-6xl px-4">
            <h2 className="text-center text-3xl font-bold">How Roleprint works</h2>
            <div className="mt-10 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
              {STEPS.map((s, i) => (
                <div key={s.title} className="card p-5">
                  <div className="flex items-center gap-3">
                    <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-brand-50 text-brand-600">{s.icon}</span>
                    <span className="text-sm font-semibold text-muted">Step {i + 1}</span>
                  </div>
                  <h3 className="mt-4 font-semibold">{s.title}</h3>
                  <p className="mt-1 text-sm text-muted">{s.body}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section id="templates" className="mx-auto max-w-6xl px-4 py-16">
          <h2 className="text-center text-3xl font-bold">Templates that read well — to people and parsers</h2>
          <p className="mx-auto mt-3 max-w-2xl text-center text-slate-600">Every template is labelled honestly for ATS compatibility.</p>
          <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {(templates.data ?? []).slice(0, 4).map((t) => (
              <div key={t.slug} className="card overflow-hidden">
                <div className="relative h-56 overflow-hidden border-b border-line bg-[#EEF2F8]" aria-hidden>
                  <div className="pointer-events-none absolute left-1/2 top-4 -translate-x-1/2 shadow" style={{ zoom: 0.26 }}>
                    <ResumePreview content={SAMPLE} template={t.style} />
                  </div>
                </div>
                <div className="flex items-center justify-between gap-2 p-4">
                  <span className="font-semibold">{t.name}</span>
                  <AtsBadge t={t} />
                </div>
              </div>
            ))}
          </div>
        </section>

        <section className="border-y border-line bg-white py-16">
          <div className="mx-auto grid max-w-6xl gap-8 px-4 md:grid-cols-3">
            {[
              { icon: <Lock className="h-5 w-5" />, title: "Private by default", body: "Your profile is visible only to you. Files are stored privately and served only to your signed-in account." },
              { icon: <ShieldCheck className="h-5 w-5" />, title: "AI is optional", body: "Off unless you enable it. Contact details can be removed before anything is sent, and nothing is applied without your approval." },
              { icon: <Globe2 className="h-5 w-5" />, title: "Built for global careers", body: "Country-aware defaults like paper size and date formats, with guidance for different hiring markets coming soon." },
            ].map((b) => (
              <div key={b.title}>
                <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-brand-50 text-brand-600">{b.icon}</span>
                <h3 className="mt-4 font-semibold">{b.title}</h3>
                <p className="mt-1 text-sm text-muted">{b.body}</p>
              </div>
            ))}
          </div>
        </section>

        <section className="mx-auto max-w-6xl px-4 py-16">
          <h2 className="text-center text-3xl font-bold">Simple pricing</h2>
          <div className="mx-auto mt-10 grid max-w-3xl gap-5 md:grid-cols-2">
            <div className="card p-6">
              <h3 className="font-semibold">Free</h3>
              <p className="mt-1 text-3xl font-bold">$0</p>
              <ul className="mt-4 space-y-2 text-sm">
                {["Career DNA profile", "Unlimited resume versions", "All templates", "PDF & DOCX export", "Full data export"].map((f) => (
                  <li key={f} className="flex items-center gap-2"><Check className="h-4 w-4 text-emerald-600" />{f}</li>
                ))}
              </ul>
              <Link to={cta.to} className="mt-6 inline-flex h-10 w-full items-center justify-center rounded-lg bg-brand-600 text-sm font-medium text-white hover:bg-brand-700">
                {me ? "Open dashboard" : "Start free"}
              </Link>
            </div>
            <div className="card border-brand-200 bg-brand-50/40 p-6">
              <h3 className="font-semibold">Pro</h3>
              <p className="mt-1 text-3xl font-bold text-slate-400">Coming soon</p>
              <ul className="mt-4 space-y-2 text-sm text-slate-600">
                {["Job Match Studio", "Country Lens guidance", "Quality Lab checks", "Optional AI assistance"].map((f) => (
                  <li key={f} className="flex items-center gap-2"><Sparkles className="h-4 w-4 text-brand-600" />{f}</li>
                ))}
              </ul>
            </div>
          </div>
        </section>

        <section id="faq" className="border-t border-line bg-white py-16">
          <div className="mx-auto max-w-3xl px-4">
            <h2 className="text-center text-3xl font-bold">Frequently asked questions</h2>
            <div className="mt-8 divide-y divide-line">
              {FAQ.map((f) => (
                <details key={f.q} className="group py-4">
                  <summary className="flex cursor-pointer list-none items-center justify-between font-medium">
                    {f.q}<span className="text-muted transition-transform group-open:rotate-45" aria-hidden>+</span>
                  </summary>
                  <p className="mt-2 text-sm text-slate-600">{f.a}</p>
                </details>
              ))}
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-line py-8">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-4 text-sm text-muted">
          <Logo />
          <p>© {new Date().getFullYear()} Roleprint. Your career, your data.</p>
        </div>
      </footer>
    </div>
  );
}

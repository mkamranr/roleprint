import { clsx } from "clsx";
import { LayoutTemplate, ShieldCheck } from "lucide-react";
import { useMemo, useState } from "react";
import { Badge, Button, PageHeader, PageLoader } from "@/components/ui";
import { CreateResumeModal, useTemplates } from "@/features/resumes/CreateResumeModal";
import { ResumePreview } from "@/features/resumes/preview/ResumePreview";
import type { ResumeContent, ResumeItem, Template } from "@/lib/types";

function item(p: Partial<ResumeItem>): ResumeItem {
  return {
    id: Math.random().toString(16).slice(2), source_id: "", title: "", subtitle: "", location: "", start_date: "", end_date: "",
    is_current: false, text: "", bullets: [], technologies: [], url: "", visible: true, ...p,
  };
}

/** Synthetic sample content for gallery thumbnails (not real personal data). */
export const SAMPLE: ResumeContent = {
  header: {
    full_name: "Jordan Rivera",
    headline: "Product Designer",
    email: "jordan@example.com",
    phone: "+1 555 0100",
    location: "Toronto, Canada",
    links: [{ label: "Portfolio", url: "https://jordan.example.com" }],
  },
  sections: [
    { id: "summary", type: "summary", title: "Professional Summary", visible: true, items: [],
      text: "Product designer with 7 years of experience shaping accessible B2B tools, from research through shipped interface." },
    { id: "experience", type: "experience", title: "Experience", visible: true, text: "", items: [
      item({ title: "Senior Product Designer", subtitle: "Northwind", location: "Toronto", start_date: "2021-02", is_current: true,
        bullets: ["Led redesign of the billing workflow with engineering and support.", "Built a shared component library adopted by 4 product teams."] }),
      item({ title: "Product Designer", subtitle: "Contoso", location: "Montreal", start_date: "2017-06", end_date: "2021-01",
        bullets: ["Ran usability studies that informed onboarding changes."] }),
    ] },
    { id: "skills", type: "skills", title: "Skills", visible: true, text: "",
      items: ["Figma", "User research", "Prototyping", "Accessibility"].map((s) => item({ title: s })) },
    { id: "languages", type: "languages", title: "Languages", visible: true, text: "",
      items: [item({ title: "English", subtitle: "Native" }), item({ title: "French", subtitle: "Professional" })] },
    { id: "education", type: "education", title: "Education", visible: true, text: "", items: [
      item({ title: "BDes, Interaction Design", subtitle: "OCAD University", start_date: "2013", end_date: "2017" }),
    ] },
  ],
};

const FILTERS = [
  { key: "all", label: "All" },
  { key: "ats", label: "ATS-safe" },
  { key: "modern", label: "Modern" },
  { key: "executive", label: "Executive" },
  { key: "graduate", label: "Graduate" },
  { key: "technical", label: "Technical" },
  { key: "creative", label: "Creative" },
];

export function AtsBadge({ t }: { t: Template }) {
  if (t.ats_level === "strong") return <Badge tone="green"><ShieldCheck className="h-3 w-3" /> ATS-oriented</Badge>;
  if (t.ats_level === "moderate") return <Badge tone="amber">Moderate ATS</Badge>;
  return <Badge tone="red">Lower ATS</Badge>;
}

export function TemplatesPage() {
  const { data, isLoading } = useTemplates();
  const [filter, setFilter] = useState("all");
  const [useTpl, setUseTpl] = useState<string | null>(null);
  const shown = useMemo(() => (data ?? []).filter((t) => filter === "all" || t.tags.includes(filter) || t.category === filter), [data, filter]);
  if (isLoading) return <PageLoader />;

  return (
    <div>
      <PageHeader icon={<LayoutTemplate className="h-6 w-6" />} title="Templates" subtitle="Switch templates at any time — your content is never lost." />
      <div className="mb-5 flex flex-wrap gap-2" role="group" aria-label="Filter templates">
        {FILTERS.map((f) => (
          <button key={f.key} onClick={() => setFilter(f.key)} aria-pressed={filter === f.key}
            className={clsx("rounded-full border px-3.5 py-1.5 text-sm font-medium", filter === f.key ? "border-brand-600 bg-brand-600 text-white" : "border-line bg-white text-slate-600 hover:border-brand-200")}>
            {f.label}
          </button>
        ))}
      </div>
      <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-4">
        {shown.map((t) => (
          <article key={t.slug} className="card flex flex-col overflow-hidden">
            <div className="relative h-64 overflow-hidden border-b border-line bg-[#EEF2F8]">
              <div className="pointer-events-none absolute left-1/2 top-4 -translate-x-1/2 shadow" style={{ zoom: 0.3 }} aria-hidden>
                <ResumePreview content={SAMPLE} template={t.style} />
              </div>
            </div>
            <div className="flex flex-1 flex-col p-4">
              <div className="flex items-center justify-between gap-2">
                <h2 className="font-semibold">{t.name}</h2>
                <AtsBadge t={t} />
              </div>
              <p className="mt-1 text-sm text-muted">{t.description}</p>
              <p className="mt-2 text-xs text-muted"><span className="font-medium text-slate-600">Best for:</span> {t.recommended_use}</p>
              {t.ats_alternative && <p className="mt-1 text-xs text-amber-700">For online application forms, consider an ATS-oriented template instead.</p>}
              <Button size="sm" variant="soft" className="mt-4 self-start" onClick={() => setUseTpl(t.slug)}>Use this template</Button>
            </div>
          </article>
        ))}
      </div>
      <p className="mt-6 text-xs text-muted">
        ATS compatibility varies by vendor and employer configuration. “ATS-oriented” means single-column reading order, standard headings and real text — not a guarantee of results.
      </p>
      {useTpl && <CreateResumeModal open onClose={() => setUseTpl(null)} defaultTemplate={useTpl} />}
    </div>
  );
}

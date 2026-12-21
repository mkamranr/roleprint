import { useQuery } from "@tanstack/react-query";
import { clsx } from "clsx";
import { AlertTriangle, Globe2, Info, ListOrdered } from "lucide-react";
import { Alert, Badge, Button, PageLoader, SelectField } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { CAREER_STAGES, COUNTRIES } from "@/lib/reference";
import type { CountryPack, ResumeSection } from "@/lib/types";

/** Reorder sections to the pack's recommended order; sections not in the list keep their relative order at the end. */
export function orderSections(sections: ResumeSection[], order: string[]): ResumeSection[] {
  const rank = (s: ResumeSection) => {
    const i = order.indexOf(s.type);
    return i === -1 ? order.length : i;
  };
  return sections.map((s, i) => ({ s, i })).sort((a, b) => rank(a.s) - rank(b.s) || a.i - b.i).map((x) => x.s);
}

export function CountryPanel({
  country, sections, onCountry, onReorder,
}: {
  country: string;
  sections: ResumeSection[];
  onCountry: (code: string) => void;
  onReorder: (sections: ResumeSection[]) => void;
}) {
  const pack = useQuery({
    queryKey: ["country", country], enabled: !!country, staleTime: Infinity,
    queryFn: () => api.get<CountryPack>(`/countries/${country}`),
  });
  const p = pack.data;
  const ordered = p ? orderSections(sections, p.section_order) : sections;
  const inOrder = ordered.every((s, i) => s.id === sections[i]?.id);

  return (
    <div className="space-y-5">
      <SelectField label="Target country" value={country} onChange={(e) => onCountry(e.target.value)}
        options={[{ value: "", label: "Not specific" }, ...COUNTRIES.map((c) => ({ value: c.code, label: `${c.flag} ${c.name}` }))]}
        hint="Country Lens shows local conventions. Employer instructions always take precedence." />

      {!country ? (
        <div className="rounded-lg bg-slate-50 p-4 text-sm text-muted">
          <Globe2 className="mb-2 h-5 w-5 text-brand-600" aria-hidden />
          Pick a country to see its document conventions, recommended section order and personal-details guidance.
        </div>
      ) : pack.isLoading ? <PageLoader /> : pack.isError ? <Alert>{errorMessage(pack.error)}</Alert> : p && (
        <>
          <dl className="grid grid-cols-2 gap-x-3 gap-y-2 rounded-lg border border-line p-3 text-sm">
            <dt className="text-muted">Document</dt><dd className="font-medium">{p.doc_label}</dd>
            <dt className="text-muted">Paper</dt><dd className="font-medium">{p.paper}</dd>
            <dt className="text-muted">Spelling</dt><dd className="font-medium">{p.spelling === "en-GB" ? "UK English" : "US English"}</dd>
            <dt className="text-muted">Dates</dt><dd className="font-medium">{p.date_format}</dd>
          </dl>

          <div>
            <p className="label">Typical length</p>
            <ul className="space-y-1 text-sm">
              {CAREER_STAGES.filter((s) => p.length[s.value]).map((s) => (
                <li key={s.value} className="flex justify-between gap-2"><span className="text-muted">{s.label}</span><span>{p.length[s.value]}</span></li>
              ))}
            </ul>
          </div>

          <div>
            <p className="label">Recommended section order</p>
            <ol className="list-inside list-decimal text-sm text-muted">
              {p.section_order.filter((t) => sections.some((s) => s.type === t)).map((t) => (
                <li key={t} className="capitalize">{t}</li>
              ))}
            </ol>
            <Button className="mt-3" size="sm" variant="soft" icon={<ListOrdered className="h-4 w-4" />} disabled={inOrder}
              onClick={() => onReorder(ordered)}>
              {inOrder ? "Sections already in this order" : "Apply recommended order"}
            </Button>
          </div>

          <div>
            <p className="label">Guidance</p>
            <ul className="space-y-3">
              {p.rules.map((r) => (
                <li key={r.key} className={clsx("rounded-lg border p-3", r.severity === "warn" ? "border-amber-200 bg-amber-50/50" : "border-line")}>
                  <p className="flex items-center gap-1.5 text-sm font-medium">
                    {r.severity === "warn" ? <AlertTriangle className="h-4 w-4 text-amber-600" aria-label="Important" /> : <Info className="h-4 w-4 text-brand-600" aria-label="Information" />}
                    {r.title}
                  </p>
                  <p className="mt-1 text-sm text-muted">{r.guidance}</p>
                  <p className="mt-1.5 text-xs text-muted">Source: {r.source} · Reviewed {r.reviewed_on}</p>
                </li>
              ))}
            </ul>
          </div>

          {p.local_fields.length > 0 && (
            <div>
              <p className="label">Optional local details</p>
              <div className="flex flex-wrap gap-1.5">{p.local_fields.map((f) => <Badge key={f.key}>{f.label}</Badge>)}</div>
              <p className="mt-1 text-xs text-muted">Add these in a custom section or your header only if they apply to you.</p>
            </div>
          )}
        </>
      )}
    </div>
  );
}

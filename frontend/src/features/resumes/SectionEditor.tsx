import { clsx } from "clsx";
import { ChevronDown, ChevronUp, Eye, EyeOff, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { Button, InputField, TagInput, TextareaField } from "@/components/ui";
import type { ResumeHeader, ResumeItem, ResumeSection } from "@/lib/types";
import { DATE_RE, ITEM_FIELDS, emptyItem } from "./editorConfig";

function move<T>(arr: T[], i: number, dir: -1 | 1): T[] {
  const j = i + dir;
  if (j < 0 || j >= arr.length) return arr;
  const out = [...arr];
  [out[i], out[j]] = [out[j]!, out[i]!];
  return out;
}

export function HeaderEditor({ header, onChange }: { header: ResumeHeader; onChange: (h: ResumeHeader) => void }) {
  const set = (k: keyof ResumeHeader, v: string) => onChange({ ...header, [k]: v });
  return (
    <div className="space-y-3">
      <InputField label="Full name" value={header.full_name} onChange={(e) => set("full_name", e.target.value)} maxLength={200} />
      <InputField label="Headline" value={header.headline} onChange={(e) => set("headline", e.target.value)} maxLength={200} />
      <InputField label="Email" type="email" value={header.email} onChange={(e) => set("email", e.target.value)} maxLength={320} />
      <InputField label="Phone" value={header.phone} onChange={(e) => set("phone", e.target.value)} maxLength={60} />
      <InputField label="Location" value={header.location} onChange={(e) => set("location", e.target.value)} maxLength={200} hint="City and country is usually enough." />
      <div>
        <p className="label">Links</p>
        <div className="space-y-2">
          {header.links.map((l, i) => (
            <div key={i} className="flex gap-2">
              <input className="input w-28" aria-label="Link label" value={l.label} maxLength={60}
                onChange={(e) => onChange({ ...header, links: header.links.map((x, j) => (j === i ? { ...x, label: e.target.value } : x)) })} />
              <input className="input flex-1" aria-label="Link URL" value={l.url} maxLength={500}
                onChange={(e) => onChange({ ...header, links: header.links.map((x, j) => (j === i ? { ...x, url: e.target.value } : x)) })} />
              <button className="rounded-md p-2 text-muted hover:bg-red-50 hover:text-red-600" aria-label="Remove link"
                onClick={() => onChange({ ...header, links: header.links.filter((_, j) => j !== i) })}>
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          ))}
          {header.links.length < 10 && (
            <Button size="sm" variant="ghost" icon={<Plus className="h-4 w-4" />}
              onClick={() => onChange({ ...header, links: [...header.links, { label: "Website", url: "" }] })}>
              Add link
            </Button>
          )}
        </div>
      </div>
    </div>
  );
}

function ItemEditor({ type, item, onChange }: { type: ResumeSection["type"]; item: ResumeItem; onChange: (i: ResumeItem) => void }) {
  const cfg = ITEM_FIELDS[type];
  const set = <K extends keyof ResumeItem>(k: K, v: ResumeItem[K]) => onChange({ ...item, [k]: v });
  const L = (k: keyof typeof cfg.labels, fallback: string) => cfg.labels[k] ?? fallback;
  const dateErr = (v: string) => (DATE_RE.test(v) ? undefined : "Use YYYY or YYYY-MM");
  return (
    <div className="space-y-3">
      {cfg.fields.includes("title") && <InputField label={L("title", "Title")} value={item.title} onChange={(e) => set("title", e.target.value)} maxLength={300} />}
      {cfg.fields.includes("subtitle") && <InputField label={L("subtitle", "Subtitle")} value={item.subtitle} onChange={(e) => set("subtitle", e.target.value)} maxLength={300} />}
      {cfg.fields.includes("location") && <InputField label="Location" value={item.location} onChange={(e) => set("location", e.target.value)} maxLength={200} />}
      {cfg.fields.includes("dates") && (
        <>
          <div className="grid grid-cols-2 gap-3">
            <InputField label="Start" placeholder="YYYY-MM" value={item.start_date} maxLength={7} onChange={(e) => set("start_date", e.target.value)} error={dateErr(item.start_date)} />
            <InputField label="End" placeholder={item.is_current ? "Present" : "YYYY-MM"} value={item.is_current ? "" : item.end_date} maxLength={7}
              disabled={item.is_current} onChange={(e) => set("end_date", e.target.value)} error={dateErr(item.end_date)} />
          </div>
          {type === "experience" && (
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" className="h-4 w-4 rounded border-line" checked={item.is_current}
                onChange={(e) => onChange({ ...item, is_current: e.target.checked, end_date: e.target.checked ? "" : item.end_date })} />
              I currently work here
            </label>
          )}
        </>
      )}
      {cfg.fields.includes("single_date") && (
        <InputField label={L("single_date", "Date")} placeholder="YYYY-MM" value={item.end_date} maxLength={7} onChange={(e) => set("end_date", e.target.value)} error={dateErr(item.end_date)} />
      )}
      {cfg.fields.includes("text") && <TextareaField label={L("text", "Description")} value={item.text} onChange={(e) => set("text", e.target.value)} maxLength={3000} rows={3} />}
      {cfg.fields.includes("bullets") && (
        <TextareaField
          label={L("bullets", "Bullets")}
          hint="One per line. Describe what you did, how, and the result — only facts you can explain in an interview."
          value={item.bullets.join("\n")}
          onChange={(e) => set("bullets", e.target.value.split("\n"))}
          rows={5}
        />
      )}
      {cfg.fields.includes("technologies") && <TagInput label="Tools & technologies" value={item.technologies} onChange={(v) => set("technologies", v)} />}
      {cfg.fields.includes("url") && <InputField label="Link" value={item.url} onChange={(e) => set("url", e.target.value)} maxLength={500} placeholder="https://" />}
    </div>
  );
}

export function SectionEditor({ section, onChange }: { section: ResumeSection; onChange: (s: ResumeSection) => void }) {
  const [openItem, setOpenItem] = useState<string | null>(section.items[0]?.id ?? null);
  const cfg = ITEM_FIELDS[section.type];
  const setItems = (items: ResumeItem[]) => onChange({ ...section, items });

  return (
    <div className="space-y-4">
      <InputField label="Section title" value={section.title} maxLength={80} onChange={(e) => onChange({ ...section, title: e.target.value })}
        hint="Standard titles (Experience, Education, Skills) are easiest for ATS to recognize." />
      {(section.type === "summary" || section.type === "custom") && (
        <TextareaField label="Content" value={section.text} onChange={(e) => onChange({ ...section, text: e.target.value })} maxLength={3000} rows={8} showCount />
      )}
      {cfg.fields.length > 0 && (
        <div>
          <p className="label">Entries</p>
          <ul className="space-y-2">
            {section.items.map((it, i) => {
              const open = openItem === it.id;
              return (
                <li key={it.id} className={clsx("rounded-lg border", open ? "border-brand-200 bg-white" : "border-line bg-slate-50/60")}>
                  <div className="flex items-center gap-1 px-2 py-1.5">
                    <button className="min-w-0 flex-1 truncate px-1 py-1 text-left text-sm font-medium" onClick={() => setOpenItem(open ? null : it.id)} aria-expanded={open}>
                      <span className={clsx(!it.visible && "text-muted line-through")}>{it.title || `New ${cfg.noun}`}</span>
                      {it.subtitle && <span className="ml-1 font-normal text-muted">· {it.subtitle}</span>}
                    </button>
                    <button className="rounded p-1 text-muted hover:bg-slate-100" aria-label={it.visible ? "Hide entry" : "Show entry"} title={it.visible ? "Hide from resume" : "Show on resume"}
                      onClick={() => setItems(section.items.map((x) => (x.id === it.id ? { ...x, visible: !x.visible } : x)))}>
                      {it.visible ? <Eye className="h-4 w-4" /> : <EyeOff className="h-4 w-4" />}
                    </button>
                    <button className="rounded p-1 text-muted hover:bg-slate-100 disabled:opacity-30" disabled={i === 0} aria-label="Move up" onClick={() => setItems(move(section.items, i, -1))}>
                      <ChevronUp className="h-4 w-4" />
                    </button>
                    <button className="rounded p-1 text-muted hover:bg-slate-100 disabled:opacity-30" disabled={i === section.items.length - 1} aria-label="Move down" onClick={() => setItems(move(section.items, i, 1))}>
                      <ChevronDown className="h-4 w-4" />
                    </button>
                    <button className="rounded p-1 text-muted hover:bg-red-50 hover:text-red-600" aria-label="Remove entry from this resume"
                      onClick={() => setItems(section.items.filter((x) => x.id !== it.id))}>
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                  {open && (
                    <div className="border-t border-line p-3">
                      <ItemEditor type={section.type} item={it} onChange={(n) => setItems(section.items.map((x) => (x.id === it.id ? n : x)))} />
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
          <Button size="sm" variant="ghost" className="mt-2" icon={<Plus className="h-4 w-4" />}
            onClick={() => {
              const it = emptyItem();
              setItems([...section.items, it]);
              setOpenItem(it.id);
            }}>
            Add {cfg.noun}
          </Button>
          <p className="mt-2 text-xs text-muted">Changes here affect only this resume. Your Career DNA stays unchanged.</p>
        </div>
      )}
    </div>
  );
}

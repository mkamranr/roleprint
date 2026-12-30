/**
 * Live resume preview. Mirrors backend document_model.py + renderers so the preview
 * closely matches exported DOCX/PDF (same content rules, order and typography choices).
 */
import { clsx } from "clsx";
import type { CSSProperties } from "react";
import { fmtRange } from "@/lib/format";
import type { ResumeContent, ResumeItem, ResumeSection, ResumeStyle, TemplateStyle } from "@/lib/types";

const PT = 1.333; // CSS px per point
const FONTS = {
  sans: '"Liberation Sans", Arial, "Helvetica Neue", Helvetica, sans-serif',
  // Same faces as the PDF (Liberation Serif) and Word (Times New Roman) exports, so the preview matches them.
  serif: '"Liberation Serif", "Times New Roman", Times, Georgia, serif',
};
const DENSITY = { compact: 0.75, normal: 1, spacious: 1.25 };

interface Entry {
  key: string;
  heading: string;
  subheading: string;
  dates: string;
  text: string;
  bullets: string[];
  tags: string;
  url: string;
}

interface DocSection {
  id: string;
  type: string;
  title: string;
  text: string;
  lines: string[];
  entries: Entry[];
}

function toEntry(type: string, it: ResumeItem): Entry {
  const sub = ["experience", "volunteering", "education"].includes(type)
    ? [it.subtitle, it.location].filter(Boolean).join(", ")
    : it.subtitle;
  return {
    key: it.id,
    heading: it.title,
    subheading: sub,
    dates: fmtRange(it.start_date, it.end_date, it.is_current),
    text: it.text,
    bullets: it.bullets.filter((b) => b.trim()),
    tags: it.technologies.length ? `Technologies: ${it.technologies.join(", ")}` : "",
    url: it.url,
  };
}

function skillLines(items: ResumeItem[]): string[] {
  const groups = new Map<string, string[]>();
  for (const it of items) {
    const k = it.subtitle || "";
    groups.set(k, [...(groups.get(k) ?? []), it.title]);
  }
  if (groups.size === 1 && groups.has("")) return [groups.get("")!.join(", ")];
  return [...groups].map(([cat, names]) => `${cat || "Other"}: ${names.join(", ")}`);
}

export function buildSections(sections: ResumeSection[]): DocSection[] {
  const out: DocSection[] = [];
  for (const s of sections) {
    if (!s.visible) continue;
    const items = s.items.filter((i) => i.visible);
    const sec: DocSection = { id: s.id, type: s.type, title: s.title || s.type, text: s.text, lines: [], entries: [] };
    if (s.type === "skills") sec.lines = items.length ? skillLines(items) : [];
    else if (s.type === "languages")
      sec.lines = items.length ? [items.map((i) => (i.subtitle ? `${i.title} (${i.subtitle})` : i.title)).join(", ")] : [];
    else sec.entries = items.map((i) => toEntry(s.type, i));
    if (sec.text || sec.lines.length || sec.entries.length) out.push(sec);
  }
  return out;
}

export function contactLine(content: ResumeContent): string[] {
  const h = content.header;
  return [h.email, h.phone, h.location, ...h.links.map((l) => l.url.replace(/^https?:\/\//, ""))].filter(Boolean);
}

interface PreviewProps {
  content: ResumeContent;
  template: TemplateStyle;
  overrides?: ResumeStyle;
  selectedId?: string;
  onSelect?: (sectionId: string) => void;
}

export function ResumePreview({ content, template, overrides, selectedId, onSelect }: PreviewProps) {
  const st = { ...template, ...Object.fromEntries(Object.entries(overrides ?? {}).filter(([, v]) => v)) } as TemplateStyle;
  const d = DENSITY[st.density] ?? 1;
  const body = st.body_size * PT;
  const accent = st.accent;
  const caps = st.heading.includes("caps");
  const rule = st.heading.includes("rule");
  const headingColor = st.heading.includes("accent") ? accent : "#111827";
  const center = st.header_align === "center";
  const sections = buildSections(content.sections);
  const contact = contactLine(content);

  const root: CSSProperties = {
    fontFamily: FONTS[st.font],
    fontSize: body,
    lineHeight: 1.38,
    color: "#111827",
    padding: `${(st.density === "compact" ? 16 : 18) * 3.78}px`,
  };

  const renderSection = (sec: DocSection) => (
    <section
      key={sec.id}
      onClick={onSelect ? () => onSelect(sec.id) : undefined}
      className={clsx(
        "rounded-sm transition-colors",
        onSelect && "cursor-pointer hover:bg-brand-50/40",
        selectedId === sec.id && "ring-2 ring-brand-200 ring-offset-4",
      )}
      style={{ marginTop: 9 * d * PT }}
    >
      <h2
        style={{
          fontSize: body + 2 * PT,
          fontWeight: 700,
          color: headingColor,
          textTransform: caps ? "uppercase" : undefined,
          letterSpacing: caps ? "0.04em" : undefined,
          paddingBottom: rule ? 3 : 0,
          borderBottom: rule ? "1px solid #D1D5DB" : undefined,
          marginBottom: (rule ? 5 : 3) * d * PT,
        }}
      >
        {sec.title}
      </h2>
      {sec.text && <p style={{ whiteSpace: "pre-line", marginBottom: 2 * d }}>{sec.text}</p>}
      {sec.lines.map((l, i) => (
        <p key={i} style={{ marginBottom: 2 * d }}>{l}</p>
      ))}
      {sec.entries.map((e) => (
        <div key={e.key} style={{ marginBottom: 6 * d * PT }}>
          {(e.heading || e.dates) && (
            <div className="flex items-baseline justify-between gap-4">
              <span style={{ fontWeight: 700 }}>{e.heading}</span>
              {e.dates && <span className="shrink-0" style={{ color: "#4B5563" }}>{e.dates}</span>}
            </div>
          )}
          {e.subheading && <p style={{ fontStyle: "italic", color: "#4B5563", marginBottom: 2 * d }}>{e.subheading}</p>}
          {e.text && <p style={{ whiteSpace: "pre-line", marginBottom: 2 * d }}>{e.text}</p>}
          {e.bullets.length > 0 && (
            <ul style={{ listStyle: "disc", paddingLeft: 16 }}>
              {e.bullets.map((b, i) => (
                <li key={i} style={{ marginBottom: 1.5 * d }}>{b}</li>
              ))}
            </ul>
          )}
          {e.tags && <p style={{ color: "#4B5563", fontSize: body - 0.5 * PT }}>{e.tags}</p>}
          {e.url && <p style={{ color: "#4B5563", fontSize: body - 0.5 * PT }}>{e.url}</p>}
        </div>
      ))}
    </section>
  );

  const header = (
    <header style={{ textAlign: center ? "center" : "left" }}>
      <h1 style={{ fontSize: st.name_size * PT, fontWeight: 700, lineHeight: 1.15, color: "#111827" }}>
        {content.header.full_name || "Your Name"}
      </h1>
      {content.header.headline && (
        <p style={{ fontSize: body + 2.5 * PT, color: accent, marginTop: 2 }}>{content.header.headline}</p>
      )}
      {contact.length > 0 && (
        <p style={{ fontSize: body - 0.5 * PT, color: "#4B5563", marginTop: 3, marginBottom: 6 * d }}>{contact.join(" | ")}</p>
      )}
      {!rule && st.layout !== "sidebar" && <div style={{ height: 1.6, background: accent, marginTop: 2 }} />}
    </header>
  );

  if (st.layout === "sidebar") {
    const side = new Set(st.sidebar_sections ?? []);
    return (
      <article className="resume-page bg-white" style={root} aria-label="Resume preview">
        {header}
        <div className="flex gap-7" style={{ marginTop: 6 }}>
          <div style={{ width: "30%" }}>{sections.filter((s) => side.has(s.type)).map(renderSection)}</div>
          <div style={{ flex: 1 }}>{sections.filter((s) => !side.has(s.type)).map(renderSection)}</div>
        </div>
      </article>
    );
  }

  return (
    <article className="resume-page bg-white" style={root} aria-label="Resume preview">
      {header}
      {sections.map(renderSection)}
    </article>
  );
}

import type { ResumeContent, ResumeItem, ResumeSection, SectionType } from "@/lib/types";

export const DEFAULT_TITLES: Record<SectionType, string> = {
  summary: "Professional Summary",
  experience: "Experience",
  education: "Education",
  projects: "Projects",
  skills: "Skills",
  certifications: "Certifications",
  languages: "Languages",
  awards: "Awards",
  publications: "Publications",
  volunteering: "Volunteering",
  custom: "Additional Information",
};

type FieldKey = "title" | "subtitle" | "location" | "dates" | "single_date" | "text" | "bullets" | "technologies" | "url";

export const ITEM_FIELDS: Record<SectionType, { fields: FieldKey[]; labels: Partial<Record<FieldKey, string>>; noun: string }> = {
  summary: { fields: [], labels: {}, noun: "" },
  custom: { fields: [], labels: {}, noun: "" },
  experience: {
    fields: ["title", "subtitle", "location", "dates", "text", "bullets", "technologies"],
    labels: { title: "Job title", subtitle: "Employer", text: "Role description (optional)", bullets: "Achievements" },
    noun: "role",
  },
  education: {
    fields: ["title", "subtitle", "location", "dates", "text"],
    labels: { title: "Qualification", subtitle: "Institution", text: "Details" },
    noun: "qualification",
  },
  projects: {
    fields: ["title", "subtitle", "dates", "text", "bullets", "technologies", "url"],
    labels: { title: "Project name", subtitle: "Your role", text: "Description", bullets: "Highlights" },
    noun: "project",
  },
  skills: { fields: ["title", "subtitle"], labels: { title: "Skill", subtitle: "Category (groups skills)" }, noun: "skill" },
  certifications: {
    fields: ["title", "subtitle", "single_date", "url"],
    labels: { title: "Certification", subtitle: "Issuer", single_date: "Issued" },
    noun: "certification",
  },
  languages: { fields: ["title", "subtitle"], labels: { title: "Language", subtitle: "Proficiency" }, noun: "language" },
  awards: {
    fields: ["title", "subtitle", "single_date", "text"],
    labels: { title: "Award", subtitle: "Issuer", single_date: "Date", text: "Description" },
    noun: "award",
  },
  publications: {
    fields: ["title", "subtitle", "single_date", "url"],
    labels: { title: "Title", subtitle: "Publisher", single_date: "Date" },
    noun: "publication",
  },
  volunteering: {
    fields: ["title", "subtitle", "dates", "text"],
    labels: { title: "Role", subtitle: "Organization", text: "Description" },
    noun: "role",
  },
};

export const DATE_RE = /^(\d{4}(-(0[1-9]|1[0-2]))?)?$/;

export function newId(): string {
  return Math.random().toString(16).slice(2, 14);
}

export function emptyItem(): ResumeItem {
  return {
    id: newId(), source_id: "", title: "", subtitle: "", location: "", start_date: "", end_date: "",
    is_current: false, text: "", bullets: [], technologies: [], url: "", visible: true,
  };
}

export function newSection(type: SectionType, existing: ResumeSection[]): ResumeSection {
  let id: string = type;
  let n = 2;
  while (existing.some((s) => s.id === id)) id = `${type}-${n++}`;
  return { id, type, title: DEFAULT_TITLES[type], visible: true, text: "", items: [] };
}

/** First validation problem in content (used to pause autosave until fixed). */
export function contentProblem(c: ResumeContent): string | null {
  for (const s of c.sections) {
    for (const it of s.items) {
      if (!DATE_RE.test(it.start_date) || !DATE_RE.test(it.end_date)) {
        return `Fix the date format in “${s.title}” (use YYYY or YYYY-MM).`;
      }
      if (it.start_date && it.end_date && !it.is_current && it.end_date < it.start_date) {
        return `An end date in “${s.title}” is before its start date.`;
      }
    }
  }
  return null;
}

// ------------------------------------------------------------ rule-based writing hints
const WEAK_OPENERS = /^(responsible for|worked on|helped|assisted with|involved in|duties included|tasked with)\b/i;

export interface Hint {
  tone: "info" | "warn";
  text: string;
}

export function sectionHints(section: ResumeSection | undefined): Hint[] {
  if (!section) return [];
  const hints: Hint[] = [];
  if (section.type === "summary") {
    const len = section.text.trim().length;
    if (len === 0) hints.push({ tone: "warn", text: "Add 2–4 sentences on who you are, your focus and the value you bring." });
    else if (len < 150) hints.push({ tone: "info", text: "Your summary is short. Consider mentioning your specialism and key strengths." });
    else if (len > 700) hints.push({ tone: "info", text: "Long summaries are often skimmed. Aim for roughly 300–600 characters." });
    if (/\b(I|me|my)\b/.test(section.text)) hints.push({ tone: "info", text: "Resume summaries usually omit first-person pronouns (I, my)." });
  }
  const allBullets = section.items.flatMap((i) => i.bullets);
  const weak = allBullets.filter((b) => WEAK_OPENERS.test(b.trim()));
  if (weak.length)
    hints.push({ tone: "warn", text: `${weak.length} bullet(s) start with phrases like “Responsible for”. Start with what you personally did (e.g. “Led”, “Built”, “Reduced”).` });
  const long = allBullets.filter((b) => b.split(/\s+/).length > 35);
  if (long.length) hints.push({ tone: "info", text: `${long.length} bullet(s) exceed 35 words. Consider splitting them for readability.` });
  const dupes = allBullets.filter((b, i) => b.trim() && allBullets.findIndex((x) => x.trim().toLowerCase() === b.trim().toLowerCase()) !== i);
  if (dupes.length) hints.push({ tone: "warn", text: "Some bullets are repeated. Remove duplicates." });
  if (section.type === "experience" && section.items.length) {
    const noMetric = section.items.filter((i) => i.bullets.length && !i.bullets.some((b) => /\d/.test(b)));
    if (noMetric.length)
      hints.push({
        tone: "info",
        text: "Where you genuinely know it, add scale or results (team size, users, time saved). Never estimate numbers you can't support.",
      });
    if (section.items.some((i) => !i.start_date)) hints.push({ tone: "warn", text: "Add start dates so employers can follow your timeline." });
  }
  if (section.type === "skills" && section.items.length > 25)
    hints.push({ tone: "info", text: "Long skill lists dilute focus. Keep the skills most relevant to your target role." });
  if (section.type !== "summary" && section.type !== "custom" && section.items.length === 0)
    hints.push({ tone: "warn", text: "This section is empty and won't appear on your resume." });
  return hints;
}

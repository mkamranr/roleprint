import type { EntryKind } from "@/lib/types";

export type FieldType = "text" | "textarea" | "date" | "checkbox" | "tags" | "select" | "url";

export interface FieldDef {
  key: string;
  label: string;
  type: FieldType;
  required?: boolean;
  half?: boolean;
  placeholder?: string;
  hint?: string;
  options?: { value: string; label: string }[];
  maxLength?: number;
}

export interface KindDef {
  kind: EntryKind;
  title: string;
  noun: string;
  fields: FieldDef[];
  empty: Record<string, unknown>;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  primary: (e: Record<string, any>) => string;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  secondary: (e: Record<string, any>) => string;
}

const dateHint = "YYYY or YYYY-MM";

export const KINDS: Record<EntryKind, KindDef> = {
  experiences: {
    kind: "experiences",
    title: "Experience",
    noun: "experience",
    fields: [
      { key: "title", label: "Job title", type: "text", required: true, half: true, maxLength: 200 },
      { key: "employer", label: "Employer", type: "text", required: true, half: true, maxLength: 200 },
      { key: "location", label: "Location", type: "text", half: true, maxLength: 200 },
      {
        key: "employment_type", label: "Employment type", type: "select", half: true,
        options: ["", "Full-time", "Part-time", "Contract", "Freelance", "Internship", "Apprenticeship"].map((v) => ({ value: v, label: v || "—" })),
      },
      { key: "start_date", label: "Start date", type: "date", half: true, placeholder: "2019-01", hint: dateHint },
      { key: "end_date", label: "End date", type: "date", half: true, placeholder: "2022-06", hint: dateHint },
      { key: "is_current", label: "I currently work here", type: "checkbox" },
      { key: "description", label: "Role description (optional)", type: "textarea", maxLength: 2000, hint: "Scope of the role: team, budget, products, responsibilities." },
      { key: "technologies", label: "Tools & technologies", type: "tags" },
    ],
    empty: { title: "", employer: "", location: "", employment_type: "", start_date: "", end_date: "", is_current: false, description: "", technologies: [], bullets: [] },
    primary: (e) => e.title,
    secondary: (e) => e.employer,
  },
  education: {
    kind: "education",
    title: "Education",
    noun: "education",
    fields: [
      { key: "institution", label: "Institution", type: "text", required: true, maxLength: 200 },
      { key: "qualification", label: "Qualification", type: "text", half: true, placeholder: "MSc, BA, Diploma…", maxLength: 200 },
      { key: "field_of_study", label: "Field of study", type: "text", half: true, maxLength: 200 },
      { key: "location", label: "Location", type: "text", maxLength: 200 },
      { key: "start_date", label: "Start", type: "date", half: true, hint: dateHint },
      { key: "end_date", label: "End (or expected)", type: "date", half: true, hint: dateHint },
      { key: "details", label: "Details", type: "textarea", maxLength: 2000, hint: "Honours, thesis, relevant modules — optional." },
    ],
    empty: { institution: "", qualification: "", field_of_study: "", location: "", start_date: "", end_date: "", details: "" },
    primary: (e) => [e.qualification, e.field_of_study].filter(Boolean).join(" ") || e.institution,
    secondary: (e) => e.institution,
  },
  projects: {
    kind: "projects",
    title: "Projects",
    noun: "project",
    fields: [
      { key: "name", label: "Project name", type: "text", required: true, half: true, maxLength: 200 },
      { key: "role", label: "Your role", type: "text", half: true, maxLength: 200 },
      { key: "description", label: "Description", type: "textarea", maxLength: 2000, hint: "What it does, what you personally built, and the outcome." },
      { key: "technologies", label: "Technologies", type: "tags" },
      { key: "url", label: "Link", type: "url", placeholder: "https://", maxLength: 500 },
      { key: "start_date", label: "Start", type: "date", half: true, hint: dateHint },
      { key: "end_date", label: "End", type: "date", half: true, hint: dateHint },
    ],
    empty: { name: "", role: "", description: "", technologies: [], url: "", start_date: "", end_date: "" },
    primary: (e) => e.name,
    secondary: (e) => e.role,
  },
  skills: {
    kind: "skills",
    title: "Skills",
    noun: "skill",
    fields: [
      { key: "name", label: "Skill", type: "text", required: true, half: true, maxLength: 120 },
      { key: "category", label: "Category", type: "text", half: true, placeholder: "e.g. Programming", maxLength: 80 },
      {
        key: "proficiency", label: "Proficiency", type: "select", half: true,
        options: [{ value: "", label: "—" }, ...["beginner", "intermediate", "advanced", "expert"].map((v) => ({ value: v, label: v[0]!.toUpperCase() + v.slice(1) }))],
      },
      { key: "last_used", label: "Last used", type: "date", half: true, hint: dateHint },
      {
        key: "aliases", label: "Also known as (optional)", type: "text", maxLength: 255, placeholder: "e.g. GenAI, Gen AI",
        hint: "Other names job ads use for this skill, separated by commas. Job Match then recognises them too.",
      },
    ],
    empty: { name: "", category: "", proficiency: "", last_used: "", aliases: "", evidence_experience_ids: [], evidence_project_ids: [] },
    primary: (e) => e.name,
    secondary: (e) => e.category,
  },
  certifications: {
    kind: "certifications",
    title: "Certifications",
    noun: "certification",
    fields: [
      { key: "name", label: "Certification", type: "text", required: true, maxLength: 200 },
      { key: "issuer", label: "Issuer", type: "text", maxLength: 200 },
      { key: "issue_date", label: "Issued", type: "date", half: true, hint: dateHint },
      { key: "expiry_date", label: "Expires", type: "date", half: true, hint: dateHint },
      { key: "credential_url", label: "Credential link", type: "url", maxLength: 500 },
    ],
    empty: { name: "", issuer: "", issue_date: "", expiry_date: "", credential_url: "" },
    primary: (e) => e.name,
    secondary: (e) => e.issuer,
  },
  languages: {
    kind: "languages",
    title: "Languages",
    noun: "language",
    fields: [
      { key: "name", label: "Language", type: "text", required: true, half: true, maxLength: 80 },
      { key: "proficiency", label: "Proficiency", type: "text", half: true, placeholder: "Native, Fluent, B2…", maxLength: 40 },
    ],
    empty: { name: "", proficiency: "" },
    primary: (e) => e.name,
    secondary: (e) => e.proficiency,
  },
  awards: {
    kind: "awards",
    title: "Awards",
    noun: "award",
    fields: [
      { key: "title", label: "Award", type: "text", required: true, maxLength: 200 },
      { key: "issuer", label: "Issuer", type: "text", half: true, maxLength: 200 },
      { key: "date", label: "Date", type: "date", half: true, hint: dateHint },
      { key: "description", label: "Description", type: "textarea", maxLength: 1000 },
    ],
    empty: { title: "", issuer: "", date: "", description: "" },
    primary: (e) => e.title,
    secondary: (e) => e.issuer,
  },
  publications: {
    kind: "publications",
    title: "Publications",
    noun: "publication",
    fields: [
      { key: "title", label: "Title", type: "text", required: true, maxLength: 300 },
      { key: "publisher", label: "Publisher / venue", type: "text", half: true, maxLength: 200 },
      { key: "date", label: "Date", type: "date", half: true, hint: dateHint },
      { key: "url", label: "Link", type: "url", maxLength: 500 },
    ],
    empty: { title: "", publisher: "", date: "", url: "" },
    primary: (e) => e.title,
    secondary: (e) => e.publisher,
  },
  volunteering: {
    kind: "volunteering",
    title: "Volunteering",
    noun: "volunteering role",
    fields: [
      { key: "role", label: "Role", type: "text", required: true, half: true, maxLength: 200 },
      { key: "organization", label: "Organization", type: "text", half: true, maxLength: 200 },
      { key: "start_date", label: "Start", type: "date", half: true, hint: dateHint },
      { key: "end_date", label: "End", type: "date", half: true, hint: dateHint },
      { key: "description", label: "Description", type: "textarea", maxLength: 1000 },
    ],
    empty: { role: "", organization: "", start_date: "", end_date: "", description: "" },
    primary: (e) => e.role,
    secondary: (e) => e.organization,
  },
};

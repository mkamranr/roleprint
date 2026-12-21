export interface User {
  id: string;
  email: string;
  full_name: string;
  role: "user" | "admin";
  email_verified: boolean;
  onboarded: boolean;
  created_at: string;
}

export interface UserSettings {
  country_code: string;
  career_stage: string;
  role_family: string;
  language: string;
  ai_enabled: boolean;
  redact_contact_for_ai: boolean;
}

export interface Me {
  user: User;
  settings: UserSettings;
  csrf_token: string;
  ai_available: boolean;
}

export interface Link {
  label: string;
  url: string;
}

export interface ProfileCore {
  full_name: string;
  headline: string;
  summary: string;
  email: string;
  phone: string;
  location: string;
  website: string;
  linkedin: string;
  github: string;
  links: Link[];
  updated_at: string;
}

export interface Bullet {
  id?: string;
  text: string;
  evidence_note: string;
  metric: string;
}

interface Entry {
  id: string;
  sort_order: number;
}

export interface Experience extends Entry {
  title: string;
  employer: string;
  location: string;
  employment_type: string;
  start_date: string;
  end_date: string;
  is_current: boolean;
  description: string;
  technologies: string[];
  bullets: Bullet[];
}

export interface Education extends Entry {
  institution: string;
  qualification: string;
  field_of_study: string;
  location: string;
  start_date: string;
  end_date: string;
  details: string;
}

export interface Project extends Entry {
  name: string;
  role: string;
  description: string;
  technologies: string[];
  url: string;
  start_date: string;
  end_date: string;
}

export interface Skill extends Entry {
  name: string;
  category: string;
  proficiency: string;
  last_used: string;
  evidence_experience_ids: string[];
  evidence_project_ids: string[];
}

export interface Certification extends Entry {
  name: string;
  issuer: string;
  issue_date: string;
  expiry_date: string;
  credential_url: string;
}

export interface Language extends Entry {
  name: string;
  proficiency: string;
}

export interface Award extends Entry {
  title: string;
  issuer: string;
  date: string;
  description: string;
}

export interface Publication extends Entry {
  title: string;
  publisher: string;
  date: string;
  url: string;
}

export interface Volunteering extends Entry {
  role: string;
  organization: string;
  start_date: string;
  end_date: string;
  description: string;
}

export interface CompletenessCheck {
  key: string;
  weight: number;
  done: boolean;
  hint: string;
}

export interface Completeness {
  score: number;
  checks: CompletenessCheck[];
}

export interface FullProfile {
  profile: ProfileCore;
  experiences: Experience[];
  education: Education[];
  projects: Project[];
  skills: Skill[];
  certifications: Certification[];
  languages: Language[];
  awards: Award[];
  publications: Publication[];
  volunteering: Volunteering[];
  completeness: Completeness;
}

export type EntryKind =
  | "experiences"
  | "education"
  | "projects"
  | "skills"
  | "certifications"
  | "languages"
  | "awards"
  | "publications"
  | "volunteering";

// ---------------------------------------------------------------- resumes
export type SectionType =
  | "summary"
  | "experience"
  | "education"
  | "projects"
  | "skills"
  | "certifications"
  | "languages"
  | "awards"
  | "publications"
  | "volunteering"
  | "custom";

export interface ResumeItem {
  id: string;
  source_id: string;
  title: string;
  subtitle: string;
  location: string;
  start_date: string;
  end_date: string;
  is_current: boolean;
  text: string;
  bullets: string[];
  technologies: string[];
  url: string;
  visible: boolean;
}

export interface ResumeSection {
  id: string;
  type: SectionType;
  title: string;
  visible: boolean;
  text: string;
  items: ResumeItem[];
}

export interface ResumeHeader {
  full_name: string;
  headline: string;
  email: string;
  phone: string;
  location: string;
  links: Link[];
}

export interface ResumeContent {
  header: ResumeHeader;
  sections: ResumeSection[];
}

export interface ResumeStyle {
  accent?: string;
  font?: "sans" | "serif";
  density?: "normal" | "compact" | "spacious";
}

export interface ResumeSummary {
  id: string;
  title: string;
  target_role: string;
  target_country: string;
  template_slug: string;
  status: "active" | "archived";
  source_type: string;
  latest_version_no: number;
  lock_version: number;
  created_at: string;
  updated_at: string;
}

export interface Resume extends ResumeSummary {
  content: ResumeContent;
  style: ResumeStyle;
}

export interface ResumeVersion {
  id: string;
  version_no: number;
  source_type: string;
  change_summary: string;
  template_slug: string;
  title: string;
  created_at: string;
}

export interface TemplateStyle {
  font: "sans" | "serif";
  accent: string;
  layout: "single" | "sidebar";
  heading: "rule" | "caps-rule" | "accent" | "caps" | "accent-caps";
  density: "normal" | "compact" | "spacious";
  name_size: number;
  body_size: number;
  header_align: "left" | "center";
  section_priority?: string[];
  sidebar_sections?: string[];
}

export interface Template {
  slug: string;
  name: string;
  category: "ats" | "visual";
  tags: string[];
  description: string;
  recommended_use: string;
  ats_level: "strong" | "moderate" | "lower";
  ats_alternative?: string;
  ats_note: string;
  version: number;
  style: TemplateStyle;
}

export interface ValidationCheck {
  key: string;
  label: string;
  status: "pass" | "warn" | "fail";
  detail: string;
}

export interface ExportResult {
  id: string;
  format: "pdf" | "docx";
  filename: string;
  size_bytes: number;
  created_at: string;
  download_url: string;
  validation: {
    passed: boolean;
    checks: ValidationCheck[];
    page_count: number | null;
    text_preview: string;
    version_no: number;
  };
}

export interface ApplicationRow {
  id: string;
  company: string;
  role: string;
  status: string;
  updated_at: string;
}

export interface Application extends ApplicationRow {
  country_code: string;
  applied_on: string;
  resume_id: string | null;
  job_description: string;
  notes: string;
  created_at: string;
}

export interface Dashboard {
  greeting_name: string;
  completeness: Completeness;
  counts: { resumes: number; experiences: number; skills: number; active_applications: number };
  recent_resumes: ResumeSummary[];
  active_applications: ApplicationRow[];
}

/* ------------------------------------------------------------------ Import */
export type Confidence = "high" | "medium" | "low";

export interface ImportCandidate<V = string> {
  value: V;
  confidence: Confidence;
  source: string;
}

export interface ImportEntry {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  values: Record<string, any>;
  confidence: Confidence;
  source: string;
  notes: string[];
}

export interface ParsedResume {
  version: number;
  profile: Record<string, ImportCandidate>;
  experiences: ImportEntry[];
  education: ImportEntry[];
  projects: ImportEntry[];
  skills: ImportEntry[];
  certifications: ImportEntry[];
  languages: ImportEntry[];
  awards: ImportEntry[];
  publications: ImportEntry[];
  volunteering: ImportEntry[];
  sections: { type: string; heading: string; lines: number }[];
  unassigned: string[];
  warnings: string[];
}

export interface ImportSummary {
  id: string;
  status: "parsed" | "failed" | "confirmed" | "discarded";
  kind: "pdf" | "docx" | "txt";
  filename: string;
  size_bytes: number;
  page_count: number;
  created_at: string;
  updated_at: string;
}

export interface ImportDetail extends ImportSummary {
  parsed: ParsedResume;
  extracted_text: string;
}

export interface ImportConfirmResult {
  mode: "merge" | "replace";
  added?: Record<string, number>;
  skipped?: Record<string, number>;
}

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
  aliases: string;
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

export interface ResumeJobMatch {
  analysis_id: string;
  title: string;
  company: string;
  /** How much of the job this resume version shows (what is visible in it now). */
  coverage: number;
  /** The same job matched against the whole Career DNA. */
  profile_coverage: number;
}

export interface Resume extends ResumeSummary {
  content: ResumeContent;
  style: ResumeStyle;
  job_analysis_id?: string | null;
  job_match?: ResumeJobMatch | null;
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

/* ------------------------------------------------------------------ Country Lens */
export interface CountryRule {
  key: string;
  category: string;
  severity: "info" | "warn";
  title: string;
  guidance: string;
  source: string;
  reviewed_on: string;
}

export interface CountryPack {
  code: string;
  name: string;
  doc_label: string;
  paper: "A4" | "Letter";
  spelling: "en-US" | "en-GB";
  date_format: string;
  length: Record<string, string>;
  section_order: SectionType[];
  rules: CountryRule[];
  local_fields: { key: string; label: string }[];
}

/* ------------------------------------------------------------------ Job Match */
export type MatchStatus = "supported" | "partial" | "gap";

export interface MatchEvidence {
  kind: "experience" | "project" | "certification" | "education" | "skill" | "summary";
  id: string;
  label: string;
  strength: "evidence" | "claim";
  snippet: string;
}

export interface MatchRequirement {
  id: string;
  text: string;
  priority: "required" | "preferred";
  kind: "years" | "skill" | "degree" | "general";
  terms: string[];
  years: number | null;
  degree: string | null;
  status: MatchStatus;
  evidence: MatchEvidence[];
  term_status: Record<string, MatchStatus>;
  explanation: string;
}

export interface MatchSuggestion {
  id: string;
  kind: string;
  title: string;
  detail: string;
  why: string;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  payload: Record<string, any>;
}

export interface MatchResult {
  coverage: {
    score: number;
    earned: number;
    possible: number;
    method: string;
    label: string;
    components: { id: string; priority: string; status: MatchStatus; weight: number; credit: number }[];
  };
  requirements: MatchRequirement[];
  counts: Record<MatchStatus, number>;
  keywords: { term: string; status: "evidenced" | "claimed" | "missing"; sources: string[] }[];
  recommended_achievements: { experience_id: string; role: string; text: string; matched_terms: string[]; score: number }[];
  profile_facts: { years_experience: number; highest_degree: string | null };
  suggestions: MatchSuggestion[];
}

export interface JobAnalysisSummary {
  id: string;
  title: string;
  company: string;
  country_code: string;
  application_id: string | null;
  resume_id: string | null;
  created_at: string;
  updated_at: string;
  coverage: number;
  counts: Partial<Record<MatchStatus, number>>;
  source_url?: string;
}

export interface JobAnalysis extends JobAnalysisSummary {
  jd_text: string;
  analysis: { title: string; seniority: string; responsibilities: string[]; keywords: string[] };
  result: MatchResult;
  questions?: GapQuestion[];
  places?: { value: string; label: string }[];
  resume_answers?: GapResumeAnswer[];
}

/** "Do you have this experience?" for a job requirement that Career DNA does not show yet. */
export interface GapQuestion {
  key: string;
  requirement: string;
  kind: "skill" | "soft" | "language";
  /** Already in the Skills list; the question is how to back it up with a role or project. */
  strengthen: boolean;
  status: MatchStatus;
  importance: "required" | "preferred";
  question: string;
  context: string;
  previous: "yes" | "no" | "resume" | null;
}

export interface GapResumeAnswer {
  requirement: string;
  kind: "skill" | "soft" | "language";
  where: string;
  detail: string;
}

export interface GapAnswerResult {
  analysis: JobAnalysis;
  message: string;
  coverage_before: number;
  coverage_after: number;
}

export interface AIGapBulletResult {
  requirement: string;
  target: string;
  suggestions: { text: string; rationale: string }[];
  removed: number;
  removed_reasons: string[];
  ask_user: string[];
}

/* ------------------------------------------------------------------ Quality Lab */
export type QualityStatus = "pass" | "warn" | "fail" | "info";

export interface QualityCheck {
  key: string;
  group: string;
  status: QualityStatus;
  title: string;
  message: string;
  section_id: string;
  item_id: string;
}

export interface QualityResult {
  checks: QualityCheck[];
  counts: Record<QualityStatus, number>;
  groups: { key: string; label: string }[];
  note: string;
}

export interface ExtractionResult {
  passed: boolean;
  checks: ValidationCheck[];
  page_count: number | null;
  text_preview: string;
  format: "pdf" | "docx";
  template_slug: string;
}

/* ------------------------------------------------------------------ Cover letters */
export interface CoverLetterContent {
  sender: { full_name: string; email: string; phone: string; location: string };
  date: string;
  recipient: { name: string; title: string; company: string; location: string };
  greeting: string;
  paragraphs: string[];
  closing: string;
  signature: string;
}

export interface CoverLetterSummary {
  id: string;
  title: string;
  application_id: string | null;
  resume_id: string | null;
  job_analysis_id: string | null;
  template_slug: string;
  country_code: string;
  lock_version: number;
  placeholders: number;
  created_at: string;
  updated_at: string;
}

export interface CoverLetter extends CoverLetterSummary {
  content: CoverLetterContent;
  sources: { kind: string; id: string; label: string; text: string }[];
}

/* ------------------------------------------------------------------ Application Pack */
export interface ApplicationPack {
  application: Application & { resume_version_id: string | null; status_history: { status: string; at: string }[] };
  resume: ResumeSummary | null;
  resume_version: { id: string; version_no: number; source_type: string; summary: string; template_slug: string; created_at: string } | null;
  resume_changed_since_pin: boolean;
  cover_letters: CoverLetterSummary[];
  analyses: (JobAnalysisSummary & { gaps: string[] })[];
  country: { code: string; name: string; doc_label: string; paper: string; spelling: string } | null;
}

/* ---------------------------------------------------------------- optional AI */
export type AIKind = "openai_compatible" | "anthropic";
export type AIReasoning = "auto" | "off" | "low" | "medium" | "high";

export interface AIPreset {
  key: string;
  label: string;
  kind: AIKind;
  base_url: string;
  model_hint: string;
  needs_key: boolean;
  local: boolean;
  json_mode: boolean;
}

export interface AIProvider {
  id: string;
  scope: "global" | "user";
  label: string;
  kind: AIKind;
  base_url: string;
  model: string;
  has_key: boolean;
  key_hint: string;
  timeout_seconds: number;
  max_output_tokens: number;
  temperature: number;
  json_mode: boolean;
  reasoning: AIReasoning;
  enabled: boolean;
  updated_at: string;
}

/** Result of "Test" on a provider: one tiny request with the saved settings. */
export interface AITestResult {
  ok: boolean;
  message: string;
  code?: string;
  duration_ms?: number;
  /** Human-readable lines: model, response time, reply excerpt, reasoning, tokens, adjustments, tips. */
  details?: string[];
}

export interface AIChoice {
  ref: string;
  label: string;
  kind: AIKind;
  model: string;
  scope: "global" | "user";
}

export interface AIStatus {
  available: boolean;
  /** What is missing before AI can be used ("" when nothing is; consent is handled separately). */
  reason_code: "" | "ai_disabled" | "ai_not_enabled" | "no_provider";
  reason: string;
  enabled: boolean;
  redact_contact: boolean;
  allow_user_providers: boolean;
  allow_private_endpoints: boolean;
  providers: AIChoice[];
  selected: { ref: string; label: string; kind: AIKind; model: string; base_url: string } | null;
  consented: boolean;
  used_today: number;
  daily_limit: number;
  presets: AIPreset[];
}

export interface AIPolicy {
  installation_enabled: boolean;
  enabled: boolean;
  allow_user_providers: boolean;
  user_daily_limit: number;
  global_daily_limit: number;
  allow_private_endpoints: boolean;
}

export type AIAction = "summary" | "bullets" | "tailor" | "country" | "cover_letter" | "interview" | "gap_bullet";

export interface AITextSuggestion {
  section_id?: string;
  item_id?: string;
  item_label?: string;
  index?: number;
  original: string;
  text: string;
  rationale: string;
  requirement?: string;
  flags: string[];
}

export interface AIRunResult<T = unknown> {
  action: AIAction;
  provider: { label: string; model: string };
  result: T;
}

export interface AIPreview {
  action: AIAction;
  provider: { label: string; model: string; kind: AIKind } | null;
  data: unknown;
  redacted: boolean;
}

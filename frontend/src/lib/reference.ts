/** Reference data for selectors. Full Country Lens packs are served by GET /countries. */
export const COUNTRIES = [
  { code: "US", name: "United States", flag: "🇺🇸", label: "Resume" },
  { code: "GB", name: "United Kingdom", flag: "🇬🇧", label: "CV" },
  { code: "CA", name: "Canada", flag: "🇨🇦", label: "Resume" },
  { code: "AE", name: "United Arab Emirates", flag: "🇦🇪", label: "CV" },
  { code: "DE", name: "Germany", flag: "🇩🇪", label: "CV (Lebenslauf)" },
  { code: "NL", name: "Netherlands", flag: "🇳🇱", label: "CV" },
  { code: "AU", name: "Australia", flag: "🇦🇺", label: "Resume" },
  { code: "IN", name: "India", flag: "🇮🇳", label: "Resume / CV" },
  { code: "SA", name: "Saudi Arabia", flag: "🇸🇦", label: "CV" },
  { code: "QA", name: "Qatar", flag: "🇶🇦", label: "CV" },
  { code: "KW", name: "Kuwait", flag: "🇰🇼", label: "CV" },
  { code: "BH", name: "Bahrain", flag: "🇧🇭", label: "CV" },
  { code: "OM", name: "Oman", flag: "🇴🇲", label: "CV" },
  { code: "FR", name: "France", flag: "🇫🇷", label: "CV" },
  { code: "IE", name: "Ireland", flag: "🇮🇪", label: "CV" },
  { code: "ES", name: "Spain", flag: "🇪🇸", label: "CV" },
  { code: "IT", name: "Italy", flag: "🇮🇹", label: "CV" },
  { code: "CH", name: "Switzerland", flag: "🇨🇭", label: "CV" },
  { code: "SE", name: "Sweden", flag: "🇸🇪", label: "CV" },
] as const;

export function countryName(code: string): string {
  return COUNTRIES.find((c) => c.code === code)?.name ?? "";
}

export function countryFlag(code: string): string {
  return COUNTRIES.find((c) => c.code === code)?.flag ?? "🌐";
}

export const CAREER_STAGES = [
  { value: "student", label: "Student or graduate" },
  { value: "early", label: "Early career (0–3 years)" },
  { value: "mid", label: "Mid-level (3–8 years)" },
  { value: "senior", label: "Senior (8+ years)" },
  { value: "executive", label: "Executive / leadership" },
  { value: "changer", label: "Changing careers" },
];

export const ROLE_FAMILIES = [
  "Engineering", "Data & AI", "Product", "Design", "Marketing", "Sales", "Finance",
  "Operations", "Healthcare", "Education", "Legal", "Human Resources", "Other",
];

export const LANGUAGES = [
  { value: "en-US", label: "English (US spelling)" },
  { value: "en-GB", label: "English (UK spelling)" },
];

export const PROFICIENCY = ["", "beginner", "intermediate", "advanced", "expert"];

export const APPLICATION_STATUS: Record<string, { label: string; tone: string }> = {
  planned: { label: "Planned", tone: "slate" },
  applied: { label: "Applied", tone: "green" },
  in_review: { label: "In Review", tone: "blue" },
  shortlisted: { label: "Shortlisted", tone: "violet" },
  interview: { label: "Interview", tone: "amber" },
  offer: { label: "Offer", tone: "green" },
  rejected: { label: "Rejected", tone: "red" },
  archived: { label: "Archived", tone: "slate" },
};

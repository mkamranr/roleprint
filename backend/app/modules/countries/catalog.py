"""Country Lens packs (spec §2.4, GEO-01…07).

These are *guidance*, not rules of law. Employer instructions, role and sector always take
precedence. Each rule carries a source description and a last-reviewed date so users can judge
how much weight to give it. Sensitive attributes (citizenship, ethnicity, religion, marital status,
health) are never inferred; at most we tell the user whether including them is customary.
"""
from __future__ import annotations

REVIEWED = "2026-12-21"
EDITORIAL = "Roleprint editorial guidance based on common recruiter practice"

_ORDER_EXPERIENCED = ["summary", "experience", "skills", "education", "projects", "certifications",
                      "languages", "awards", "publications", "volunteering"]
_ORDER_DE = ["summary", "experience", "education", "skills", "languages", "certifications", "projects",
             "awards", "publications", "volunteering"]


def _rule(key: str, category: str, severity: str, title: str, guidance: str, source: str = EDITORIAL) -> dict:
    return {"key": key, "category": category, "severity": severity, "title": title, "guidance": guidance,
            "source": source, "reviewed_on": REVIEWED}


def _no_personal(law: str) -> dict:
    return _rule(
        "personal_details", "personal", "warn", "Leave out age, marital status and similar details",
        "Date of birth, age, marital status, religion, nationality and a photo are generally not expected and "
        "can expose you to bias. Include them only if an employer explicitly asks.",
        f"{EDITORIAL}; anti-discrimination framework: {law}",
    )


def _photo_avoid(law: str) -> dict:
    return _rule("photo", "photo", "warn", "No photo",
                 "A photo is generally discouraged; many employers screen out applications with photos to "
                 "reduce bias risk.", f"{EDITORIAL}; {law}")


COUNTRY_PACKS: list[dict] = [
    {
        "code": "US", "name": "United States", "doc_label": "Resume", "paper": "Letter", "spelling": "en-US",
        "date_format": "MMM YYYY (e.g. Jan 2024)",
        "length": {"student": "1 page", "early": "1 page", "mid": "1–2 pages", "senior": "2 pages",
                   "executive": "2–3 pages", "changer": "1–2 pages"},
        "section_order": _ORDER_EXPERIENCED,
        "rules": [
            _photo_avoid("U.S. EEOC guidance on pre-employment inquiries"),
            _no_personal("Title VII of the Civil Rights Act; Age Discrimination in Employment Act"),
            _rule("work_authorization", "local", "info", "Work authorization",
                  "If you will need visa sponsorship, many applicants state their work authorization briefly "
                  "(e.g. \"Authorized to work in the U.S.\"). It is optional."),
            _rule("spelling", "terminology", "info", "U.S. spelling",
                  "Use U.S. spelling consistently (e.g. optimize, color, center)."),
            _rule("references", "format", "info", "References",
                  "\"References available upon request\" is unnecessary; prepare them separately."),
        ],
        "local_fields": [{"key": "work_authorization", "label": "Work authorization (optional)"}],
    },
    {
        "code": "GB", "name": "United Kingdom", "doc_label": "CV", "paper": "A4", "spelling": "en-GB",
        "date_format": "MMM YYYY (e.g. Jan 2024)",
        "length": {"student": "1–2 pages", "early": "2 pages", "mid": "2 pages", "senior": "2 pages",
                   "executive": "2–3 pages", "changer": "2 pages"},
        "section_order": _ORDER_EXPERIENCED,
        "rules": [
            _photo_avoid("Equality Act 2010 protected characteristics"),
            _no_personal("Equality Act 2010"),
            _rule("right_to_work", "local", "info", "Right to work",
                  "If relevant, you can state your right to work in the UK (e.g. \"Full UK right to work\")."),
            _rule("degree_class", "terminology", "info", "Degree classification",
                  "UK employers often expect the degree classification (e.g. First, 2:1) rather than a GPA."),
            _rule("spelling", "terminology", "info", "UK spelling",
                  "Use UK spelling consistently (e.g. optimise, colour, centre)."),
        ],
        "local_fields": [{"key": "right_to_work", "label": "Right to work (optional)"}],
    },
    {
        "code": "CA", "name": "Canada", "doc_label": "Resume", "paper": "Letter", "spelling": "en-US",
        "date_format": "MMM YYYY (e.g. Jan 2024)",
        "length": {"student": "1 page", "early": "1–2 pages", "mid": "2 pages", "senior": "2 pages",
                   "executive": "2–3 pages", "changer": "2 pages"},
        "section_order": _ORDER_EXPERIENCED,
        "rules": [
            _photo_avoid("Canadian Human Rights Act and provincial human rights codes"),
            _no_personal("Canadian Human Rights Act"),
            _rule("spelling", "terminology", "info", "Canadian spelling",
                  "Canadian English mixes conventions (e.g. colour, centre, but organize). Be consistent; follow the "
                  "employer's own spelling when unsure."),
            _rule("work_authorization", "local", "info", "Work authorization",
                  "Newcomers often state their work permit or permanent-resident status briefly. It is optional."),
        ],
        "local_fields": [{"key": "work_authorization", "label": "Work status (optional)"}],
    },
    {
        "code": "AE", "name": "United Arab Emirates", "doc_label": "CV", "paper": "A4", "spelling": "en-GB",
        "date_format": "MMM YYYY (e.g. Jan 2024)",
        "length": {"student": "1–2 pages", "early": "2 pages", "mid": "2 pages", "senior": "2–3 pages",
                   "executive": "2–3 pages", "changer": "2 pages"},
        "section_order": _ORDER_EXPERIENCED,
        "rules": [
            _rule("photo", "photo", "info", "Photo is optional",
                  "A professional photo is still seen on some CVs in the region but is not required. Leave it out "
                  "for online application systems and when the employer doesn't ask."),
            _rule("personal_details", "personal", "info", "Personal details only if requested",
                  "Some employers ask for nationality or visa status. Include them only when requested or when "
                  "relevant to eligibility; Roleprint never adds them automatically."),
            _rule("visa_status", "local", "info", "Visa and availability",
                  "Stating current visa status and notice period is common and can speed up screening."),
            _rule("languages", "local", "info", "Languages",
                  "List languages with a clear level (e.g. Arabic — professional working proficiency)."),
        ],
        "local_fields": [{"key": "visa_status", "label": "Visa status (optional)"},
                         {"key": "notice_period", "label": "Notice period (optional)"}],
    },
    {
        "code": "DE", "name": "Germany", "doc_label": "CV (Lebenslauf)", "paper": "A4", "spelling": "en-GB",
        "date_format": "MM/YYYY (e.g. 01/2024)",
        "length": {"student": "1–2 pages", "early": "2 pages", "mid": "2 pages", "senior": "2–3 pages",
                   "executive": "2–3 pages", "changer": "2 pages"},
        "section_order": _ORDER_DE,
        "rules": [
            _rule("photo", "photo", "info", "Photo is optional",
                  "Photos were traditional on German CVs, but since the General Equal Treatment Act (AGG) they are "
                  "optional and many international employers prefer none.",
                  f"{EDITORIAL}; Allgemeines Gleichbehandlungsgesetz (AGG)"),
            _rule("personal_details", "personal", "info", "Personal details are optional",
                  "Date of birth and marital status are no longer expected. Leave them out unless asked."),
            _rule("chronology", "format", "info", "Gap-free chronology",
                  "German recruiters read CVs closely for gaps. Briefly explain longer gaps (e.g. parental leave, "
                  "study, travel)."),
            _rule("language_levels", "local", "info", "Language levels",
                  "Use CEFR levels (A1–C2) or \"native\" for languages, e.g. German — B2."),
            _rule("signature", "format", "info", "Date and signature",
                  "A place, date and signature at the end is a traditional convention; it is optional for "
                  "online applications."),
        ],
        "local_fields": [{"key": "language_levels", "label": "Language levels (CEFR)"}],
    },
    {
        "code": "NL", "name": "Netherlands", "doc_label": "CV", "paper": "A4", "spelling": "en-GB",
        "date_format": "MMM YYYY (e.g. Jan 2024)",
        "length": {"student": "1 page", "early": "1–2 pages", "mid": "2 pages", "senior": "2 pages",
                   "executive": "2 pages", "changer": "2 pages"},
        "section_order": _ORDER_EXPERIENCED,
        "rules": [
            _rule("photo", "photo", "info", "Photo is optional",
                  "Some Dutch CVs include a photo, but it is not expected. Leave it out for international and "
                  "online applications.", f"{EDITORIAL}; Algemene wet gelijke behandeling"),
            _no_personal("Algemene wet gelijke behandeling (General Equal Treatment Act)"),
            _rule("concise", "length", "info", "Direct and concise",
                  "Dutch employers value a direct, factual tone and a short CV focused on results."),
            _rule("work_permit", "local", "info", "Work permit",
                  "If you need a highly-skilled-migrant permit, say so briefly; it is optional."),
        ],
        "local_fields": [{"key": "work_permit", "label": "Work permit (optional)"}],
    },
    {
        "code": "AU", "name": "Australia", "doc_label": "Resume", "paper": "A4", "spelling": "en-GB",
        "date_format": "MMM YYYY (e.g. Jan 2024)",
        "length": {"student": "1–2 pages", "early": "2 pages", "mid": "2–3 pages", "senior": "3 pages",
                   "executive": "3–4 pages", "changer": "2–3 pages"},
        "section_order": _ORDER_EXPERIENCED,
        "rules": [
            _photo_avoid("Age Discrimination Act 2004 and Fair Work Act 2009"),
            _no_personal("Age Discrimination Act 2004; Sex Discrimination Act 1984"),
            _rule("referees", "format", "info", "Referees",
                  "Australian resumes commonly list two referees or state \"Referees available on request\"."),
            _rule("work_rights", "local", "info", "Work rights",
                  "Stating your work rights (e.g. citizen, permanent resident, visa subclass) is common."),
            _rule("spelling", "terminology", "info", "Australian spelling",
                  "Use Australian/UK spelling (e.g. organise, colour, centre)."),
        ],
        "local_fields": [{"key": "work_rights", "label": "Work rights (optional)"}],
    },
    {
        "code": "IN", "name": "India", "doc_label": "Resume / CV", "paper": "A4", "spelling": "en-GB",
        "date_format": "MMM YYYY (e.g. Jan 2024)",
        "length": {"student": "1 page", "early": "1–2 pages", "mid": "2 pages", "senior": "2–3 pages",
                   "executive": "2–3 pages", "changer": "2 pages"},
        "section_order": _ORDER_EXPERIENCED,
        "rules": [
            _rule("personal_details", "personal", "info", "Personal details are optional",
                  "Older formats included date of birth, marital status and parents' names. Modern employers, "
                  "especially in technology, don't expect them. Include them only if asked."),
            _rule("photo", "photo", "info", "Photo is optional",
                  "A photo is not required and is best left out for online applications."),
            _rule("notice_period", "local", "info", "Notice period and CTC",
                  "Recruiters often ask about notice period and current/expected compensation; these usually "
                  "belong in the application form, not the resume."),
            _rule("academics", "terminology", "info", "Academic scores",
                  "Graduates commonly include CGPA or percentage for degree and Class 12 results."),
        ],
        "local_fields": [{"key": "notice_period", "label": "Notice period (optional)"}],
    },
    {
        "code": "SA", "name": "Saudi Arabia", "doc_label": "CV", "paper": "A4", "spelling": "en-GB",
        "date_format": "MMM YYYY (e.g. Jan 2024)",
        "length": {"student": "1–2 pages", "early": "2 pages", "mid": "2 pages", "senior": "2–3 pages",
                   "executive": "2–3 pages", "changer": "2 pages"},
        "section_order": _ORDER_EXPERIENCED,
        "rules": [
            _rule("photo", "photo", "info", "Photo is optional",
                  "Photos appear on some CVs in the region but are not required; leave it out unless requested."),
            _rule("personal_details", "personal", "info", "Personal details only if requested",
                  "Nationality and Iqama/visa status are sometimes requested because of localisation (Saudization) "
                  "requirements. Include them only when asked; Roleprint never adds them automatically."),
            _rule("languages", "local", "info", "Languages",
                  "Arabic and English proficiency are often relevant; state levels clearly."),
        ],
        "local_fields": [{"key": "visa_status", "label": "Iqama / visa status (optional)"}],
    },
]

# Draft packs: compiled from general career-service conventions and still to be reviewed against current
# local sources, which their rule sources say.
DRAFT = f"{EDITORIAL} (draft; to be reviewed against current local sources)"
_ORDER_EUROPE = ["summary", "experience", "education", "skills", "languages", "certifications", "projects",
                 "publications", "awards", "volunteering"]
_ORDER_GULF = ["summary", "experience", "skills", "education", "certifications", "languages", "projects",
               "awards", "volunteering", "publications"]


def _draft(key: str, category: str, severity: str, title: str, guidance: str) -> dict:
    return _rule(key, category, severity, title, guidance, DRAFT)


def _gulf(code: str, name: str, nationals: str) -> dict:
    return {
        "code": code, "name": name, "doc_label": "CV", "paper": "A4", "spelling": "en-GB",
        "date_format": "MMM YYYY (e.g. Jan 2024)",
        "length": {"student": "1–2 pages", "early": "1–2 pages", "mid": "2 pages", "senior": "2–3 pages",
                   "executive": "2–3 pages", "changer": "2 pages"},
        "section_order": _ORDER_GULF,
        "rules": [
            _draft("photo", "photo", "info", "Photo is optional",
                   "A professional photo is commonly included on CVs in the region but is not required. Whether to "
                   "include one is your decision; follow any instructions in the job posting."),
            _draft("personal_details", "personal", "info", "Personal details are your choice",
                   "Some CVs in the region include nationality, date of birth or visa status. These are optional; "
                   "include them only if you are comfortable doing so. Religion, marital status and family details "
                   "are not needed to assess your suitability."),
            _draft("location_visa", "local", "info", "State your location",
                   f"Recruiters often check whether you are already in {name} and when you could start. A clear "
                   "location and, if you wish, visa status and notice period can help."),
            _draft("international_clarity", "local", "info", "Explain overseas employers",
                   "If previous employers may be unfamiliar locally, add a brief note on their size or sector."),
            _draft("languages", "local", "info", "List languages",
                   "Arabic and English are both widely valued; list languages you can work in and your level."),
            _draft("local_hiring", "local", "info", "National hiring programmes", nationals),
            _draft("achievements", "content", "info", "Focus on achievements",
                   "Show results and scope (team size, budgets, regions) where you can, using figures you can "
                   "verify. Keep the first page clear and focused: recruiters review many international "
                   "applications."),
        ],
        "local_fields": [{"key": "visa_status", "label": "Visa status (optional)"},
                         {"key": "notice_period", "label": "Notice period (optional)"},
                         {"key": "driving_licence", "label": "Driving licence (optional)"}],
    }


def _europe(code: str, name: str, *, length: dict, photo: dict, personal: dict, rules: list[dict],
            local_fields: list[dict], date_format: str = "MMM YYYY (e.g. Jan 2024)") -> dict:
    return {
        "code": code, "name": name, "doc_label": "CV", "paper": "A4", "spelling": "en-GB",
        "date_format": date_format, "length": length, "section_order": _ORDER_EUROPE,
        "rules": [photo, personal, *rules], "local_fields": local_fields,
    }


def _short_cv(mid: str = "1–2 pages") -> dict:
    return {"student": "1 page", "early": "1 page", "mid": mid, "senior": "2 pages", "executive": "2 pages",
            "changer": "1–2 pages"}


def _optional_personal(text: str) -> dict:
    return _draft("personal_details", "personal", "info", "Personal details are optional",
                  text + " Include optional details only if you are comfortable doing so; never include religion "
                  "or health information.")


def _cefr(lang: str) -> dict:
    return _draft("language_levels", "local", "info", "State language levels",
                  f"Give language levels using the CEFR scale (A1 to C2) where possible, especially for {lang}.")


_WORK_PERMIT = {"key": "work_authorization", "label": "Work permit (optional)"}
_DRIVING = {"key": "driving_licence", "label": "Driving licence (optional)"}
_LANG_LEVEL = {"key": "language_level", "label": "Language levels (CEFR)"}

COUNTRY_PACKS += [
    _gulf("QA", "Qatar", "Some employers, especially in the public sector and energy, prioritise Qatari nationals "
                         "for certain roles. Check the posting for eligibility requirements."),
    _gulf("KW", "Kuwait", "Kuwait has workforce nationalisation policies, and some roles, particularly in the public "
                          "sector, are reserved for Kuwaiti nationals. Check the posting for eligibility."),
    _gulf("BH", "Bahrain", "Bahrain encourages the employment of Bahraini nationals, and some roles may give them "
                           "priority. Check the posting for eligibility."),
    _gulf("OM", "Oman", "Oman's Omanisation policy reserves some occupations for Omani nationals. Check the posting "
                        "and current rules for the role you are applying for."),
    _europe(
        "FR", "France", length=_short_cv(),
        photo=_draft("photo", "photo", "info", "Photo is optional",
                     "Photos have traditionally been common on French CVs but are optional, and many employers no "
                     "longer expect them. You decide."),
        personal=_optional_personal("French CVs sometimes include age or a photo, but French law prohibits "
                                    "discrimination on these grounds and they are not required."),
        rules=[
            _draft("concise", "length", "info", "Keep it concise",
                   "French recruiters generally expect a short CV: one page early in your career, two at most for "
                   "experienced candidates."),
            _draft("education_detail", "terminology", "info", "Give education context",
                   "Education is often read closely; name the institution and degree level clearly, adding the "
                   "French equivalent (e.g. Bac+5) if you know it."),
            _cefr("French"),
            _draft("cover_letter", "local", "info", "Cover letter",
                   "A tailored cover letter (lettre de motivation) is commonly expected alongside the CV."),
        ],
        local_fields=[_WORK_PERMIT, _LANG_LEVEL, _DRIVING],
    ),
    _europe(
        "IE", "Ireland",
        length={"student": "1 page", "early": "1 page", "mid": "2 pages", "senior": "2 pages",
                "executive": "2 pages", "changer": "2 pages"},
        photo=_draft("photo", "photo", "warn", "No photo",
                     "Photos are generally not included on Irish CVs, to support fair, bias-free shortlisting."),
        personal=_draft("personal_details", "personal", "warn", "Leave out age, marital status and similar details",
                        "Irish employment equality law protects against discrimination on grounds such as age, "
                        "gender and family status, so date of birth, marital status, children, religion and a photo "
                        "are usually left out."),
        rules=[
            _draft("reverse_chronological", "format", "info", "Reverse chronological order",
                   "List your most recent role first, with clear month and year dates."),
            _draft("achievements", "content", "info", "Focus on achievements",
                   "Show results with figures you can verify rather than listing duties."),
            _draft("references", "format", "info", "References",
                   "'References available on request' is common; you do not need to list referees on the CV."),
        ],
        local_fields=[_WORK_PERMIT, _DRIVING, {"key": "notice_period", "label": "Notice period (optional)"}],
    ),
    _europe(
        "ES", "Spain", length=_short_cv(),
        photo=_draft("photo", "photo", "info", "Photo is optional",
                     "Photos are still fairly common on Spanish CVs but are optional. You decide."),
        personal=_optional_personal("Some Spanish CVs include a photo or date of birth, but these are optional and "
                                    "employers should not base decisions on them."),
        rules=[
            _cefr("Spanish"),
            _draft("education_detail", "terminology", "info", "Show qualifications clearly",
                   "List degrees with institution and dates; note if a foreign degree has been officially "
                   "recognised (homologado) where relevant."),
            _draft("achievements", "content", "info", "Focus on achievements",
                   "Show results and responsibilities with figures you can verify."),
        ],
        local_fields=[_WORK_PERMIT, _LANG_LEVEL, _DRIVING],
    ),
    _europe(
        "IT", "Italy", length=_short_cv(),
        photo=_draft("photo", "photo", "info", "Photo is optional",
                     "Photos are common on Italian CVs but optional. You decide."),
        personal=_optional_personal("Italian CVs sometimes include date of birth or a photo; these are optional and "
                                    "employers should not base decisions on them."),
        rules=[
            _draft("data_consent", "local", "info", "Data processing statement",
                   "Many Italian employers expect a short line at the end authorising the processing of your "
                   "personal data under the GDPR. Follow the posting's instructions."),
            _cefr("Italian"),
            _draft("europass", "format", "info", "Europass format",
                   "Some employers and public bodies ask for the Europass format; use it only when requested."),
        ],
        local_fields=[_WORK_PERMIT, _LANG_LEVEL, _DRIVING],
    ),
    _europe(
        "CH", "Switzerland", length=_short_cv(), date_format="MM/YYYY (e.g. 01/2024)",
        photo=_draft("photo", "photo", "info", "Photo is optional",
                     "Photos are still fairly common on Swiss CVs but are optional. You decide."),
        personal=_optional_personal("Swiss CVs traditionally include more personal details, such as nationality, "
                                    "permit type and date of birth. These remain your choice."),
        rules=[
            _draft("reverse_chronological", "format", "info", "Reverse chronological order",
                   "List your most recent role first, with month and year dates (e.g. 03/2021 to 06/2024)."),
            _draft("language_levels", "local", "info", "State language levels",
                   "Switzerland is multilingual; give your level in each relevant national language using the "
                   "CEFR scale."),
            _draft("certificates", "local", "info", "Supporting documents",
                   "Employers may request work references (Arbeitszeugnisse / certificats de travail) and "
                   "diplomas; follow the posting's instructions."),
            _draft("no_gaps", "format", "info", "Account for gaps",
                   "Briefly explain significant gaps in your timeline."),
        ],
        local_fields=[{"key": "work_authorization", "label": "Permit type (optional)"},
                      {"key": "nationality", "label": "Nationality (optional)"}, _LANG_LEVEL,
                      {"key": "notice_period", "label": "Notice period (optional)"}],
    ),
    _europe(
        "SE", "Sweden", length=_short_cv(),
        photo=_draft("photo", "photo", "info", "Photo is optional",
                     "Photos are sometimes included on Swedish CVs but are entirely optional. You decide."),
        personal=_draft("personal_details", "personal", "warn", "Keep personal details minimal",
                        "Swedish anti-discrimination law covers characteristics such as age, gender and religion, "
                        "so these details are not needed. Never include religion or health information."),
        rules=[
            _draft("concise", "length", "info", "Keep it concise",
                   "Swedish CVs are typically short and factual, one to two pages."),
            _draft("personal_letter", "local", "info", "Personal letter",
                   "A personal letter (personligt brev) describing your motivation is commonly expected alongside "
                   "the CV."),
            _draft("plain_tone", "content", "info", "Plain, modest tone",
                   "A straightforward, factual style is generally preferred over strong self-promotion."),
            _cefr("Swedish"),
        ],
        local_fields=[_WORK_PERMIT, _LANG_LEVEL, _DRIVING],
    ),
]

BY_CODE: dict[str, dict] = {p["code"]: p for p in COUNTRY_PACKS}


def get_pack(code: str | None) -> dict | None:
    return BY_CODE.get((code or "").upper())


def summary(p: dict) -> dict:
    return {k: p[k] for k in ("code", "name", "doc_label", "paper", "spelling")}

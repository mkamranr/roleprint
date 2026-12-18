"""Launch template catalogue (spec §4.5).

Templates are defined in code (versioned with the application) and synced to the
`templates` table at startup so they can be activated/deactivated by admins.
The `style` block is shared by the browser preview and the DOCX/PDF renderers.
"""
from __future__ import annotations

TEMPLATES: list[dict] = [
    {
        "slug": "meridian",
        "name": "Meridian",
        "category": "ats",
        "tags": ["ats", "minimal"],
        "description": "Minimal single-column layout for general professional roles.",
        "recommended_use": "General professional",
        "ats_level": "strong",
        "version": 1,
        "style": {
            "font": "sans", "accent": "#1D4ED8", "layout": "single", "heading": "rule",
            "density": "normal", "name_size": 24, "body_size": 10, "header_align": "left",
        },
    },
    {
        "slug": "executive",
        "name": "Executive",
        "category": "ats",
        "tags": ["ats", "executive"],
        "description": "Formal, high-density layout for senior leadership.",
        "recommended_use": "Senior leadership",
        "ats_level": "strong",
        "version": 1,
        "style": {
            "font": "serif", "accent": "#111827", "layout": "single", "heading": "caps-rule",
            "density": "compact", "name_size": 22, "body_size": 10, "header_align": "center",
        },
    },
    {
        "slug": "modern-classic",
        "name": "Modern Classic",
        "category": "ats",
        "tags": ["ats", "modern"],
        "description": "Contemporary single-column layout with a clear hierarchy.",
        "recommended_use": "General roles",
        "ats_level": "strong",
        "version": 1,
        "style": {
            "font": "sans", "accent": "#2563EB", "layout": "single", "heading": "accent",
            "density": "normal", "name_size": 26, "body_size": 10, "header_align": "left",
        },
    },
    {
        "slug": "technical",
        "name": "Technical",
        "category": "ats",
        "tags": ["ats", "technical"],
        "description": "Emphasizes skills and projects for engineering and IT roles.",
        "recommended_use": "Engineering and IT",
        "ats_level": "strong",
        "version": 1,
        "style": {
            "font": "sans", "accent": "#0F766E", "layout": "single", "heading": "rule",
            "density": "normal", "name_size": 22, "body_size": 10, "header_align": "left",
            "section_priority": ["summary", "skills", "experience", "projects"],
        },
    },
    {
        "slug": "graduate",
        "name": "Graduate",
        "category": "ats",
        "tags": ["ats", "graduate"],
        "description": "Puts education and projects first for students and graduates.",
        "recommended_use": "Students and graduates",
        "ats_level": "strong",
        "version": 1,
        "style": {
            "font": "sans", "accent": "#7C3AED", "layout": "single", "heading": "accent",
            "density": "normal", "name_size": 24, "body_size": 10.5, "header_align": "center",
            "section_priority": ["summary", "education", "projects", "experience", "skills"],
        },
    },
    {
        "slug": "compact",
        "name": "Compact",
        "category": "ats",
        "tags": ["ats", "compact"],
        "description": "Space-efficient single-column layout for long careers.",
        "recommended_use": "Experienced candidates",
        "ats_level": "strong",
        "version": 1,
        "style": {
            "font": "sans", "accent": "#334155", "layout": "single", "heading": "caps",
            "density": "compact", "name_size": 20, "body_size": 9.5, "header_align": "left",
        },
    },
    {
        "slug": "editorial",
        "name": "Editorial",
        "category": "visual",
        "tags": ["modern", "visual"],
        "description": "Distinctive serif typography with a subtle accent, for direct sharing.",
        "recommended_use": "Direct sharing",
        "ats_level": "moderate",
        "version": 1,
        "style": {
            "font": "serif", "accent": "#B45309", "layout": "single", "heading": "accent-caps",
            "density": "normal", "name_size": 30, "body_size": 10.5, "header_align": "left",
        },
    },
    {
        "slug": "creative",
        "name": "Creative",
        "category": "visual",
        "tags": ["creative", "visual"],
        "description": "Restrained two-column layout with a side panel. Use an ATS template for online forms.",
        "recommended_use": "Creative roles and direct sharing",
        "ats_level": "lower",
        "ats_alternative": "modern-classic",
        "version": 1,
        "style": {
            "font": "sans", "accent": "#DB2777", "layout": "sidebar", "heading": "accent",
            "density": "normal", "name_size": 26, "body_size": 10, "header_align": "left",
            "sidebar_sections": ["skills", "languages", "certifications"],
        },
    },
]

BY_SLUG = {t["slug"]: t for t in TEMPLATES}
DEFAULT_TEMPLATE = "meridian"

ATS_NOTES = {
    "strong": "ATS-oriented layout: single column, standard headings and real text.",
    "moderate": "Mostly machine-readable, but decorative typography may reduce parsing reliability.",
    "lower": "Two-column layout may be read out of order by some ATS. Use an ATS-oriented template for online forms.",
}


def get_template(slug: str) -> dict:
    return BY_SLUG.get(slug) or BY_SLUG[DEFAULT_TEMPLATE]

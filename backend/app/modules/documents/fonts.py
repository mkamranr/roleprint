"""Unicode-capable font resolution for PDF rendering.

The Docker image installs Liberation/DejaVu fonts. On developer machines we fall back
to common system fonts, and finally to ReportLab's built-in Helvetica/Times (Latin-1 only).
"""
from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

log = logging.getLogger("roleprint.fonts")

_DIRS = [
    Path("/usr/share/fonts/truetype/liberation"),
    Path("/usr/share/fonts/truetype/liberation2"),
    Path("/usr/share/fonts/truetype/dejavu"),
    Path("/usr/share/fonts/liberation"),
    Path("/usr/share/fonts/dejavu"),
    Path("C:/Windows/Fonts"),
    Path("/Library/Fonts"),
    Path("/System/Library/Fonts/Supplemental"),
]

# family -> list of (regular, bold, italic) filename candidates in preference order
_CANDIDATES = {
    "sans": [
        ("LiberationSans-Regular.ttf", "LiberationSans-Bold.ttf", "LiberationSans-Italic.ttf"),
        ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf", "DejaVuSans-Oblique.ttf"),
        ("arial.ttf", "arialbd.ttf", "ariali.ttf"),
        ("Arial.ttf", "Arial Bold.ttf", "Arial Italic.ttf"),
    ],
    "serif": [
        ("LiberationSerif-Regular.ttf", "LiberationSerif-Bold.ttf", "LiberationSerif-Italic.ttf"),
        ("DejaVuSerif.ttf", "DejaVuSerif-Bold.ttf", "DejaVuSerif-Italic.ttf"),
        ("georgia.ttf", "georgiab.ttf", "georgiai.ttf"),
        ("times.ttf", "timesbd.ttf", "timesi.ttf"),
        ("Georgia.ttf", "Georgia Bold.ttf", "Georgia Italic.ttf"),
    ],
}

_BUILTIN = {
    "sans": ("Helvetica", "Helvetica-Bold", "Helvetica-Oblique"),
    "serif": ("Times-Roman", "Times-Bold", "Times-Italic"),
}


def _find(name: str) -> Path | None:
    for d in _DIRS:
        p = d / name
        if p.is_file():
            return p
    return None


@lru_cache
def resolve(family: str) -> tuple[str, str, str]:
    """Return registered (regular, bold, italic) font names for 'sans' or 'serif'."""
    family = family if family in _CANDIDATES else "sans"
    for reg, bold, ital in _CANDIDATES[family]:
        paths = [_find(reg), _find(bold), _find(ital)]
        if all(paths):
            names = tuple(f"RP-{family}-{i}" for i in ("R", "B", "I"))
            try:
                for n, p in zip(names, paths):
                    pdfmetrics.registerFont(TTFont(n, str(p)))
                return names  # type: ignore[return-value]
            except Exception:  # corrupt or unsupported font file
                log.warning("Could not register font %s", reg)
    log.warning("No Unicode TTF fonts found for %s; using built-in fonts (Latin-1 only)", family)
    return _BUILTIN[family]


# Word versions use the fonts the PDF is set in: the Docker image renders PDFs with Liberation Sans/Serif,
# which are metric-compatible with Arial and Times New Roman, so both files lay out the same way.
DOCX_FONTS = {"sans": "Arial", "serif": "Times New Roman"}

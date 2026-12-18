import re
import unicodedata

PUA_BULLETS = "\uf0b7\uf0a7\uf0a8\uf0d8\uf076\uf0fc\uf02d\uf06e"

SECTION_ALIASES = {
    "summary": {
        "summary",
        "professional summary",
        "career summary",
        "executive summary",
        "profile",
        "about",
        "about me",
        "objective",
        "career objective",
    },
    "education": {
        "education",
        "academic background",
        "academics",
        "education & training",
        "education and training",
    },
    "experience": {
        "experience",
        "work experience",
        "professional experience",
        "employment",
        "employment history",
        "work history",
        "internships",
        "relevant experience",
        "career history",
    },
    "projects": {
        "projects",
        "personal projects",
        "academic projects",
        "technical projects",
        "selected projects",
        "key projects",
        "featured projects",
    },
    "skills": {
        "skills",
        "technical skills",
        "core skills",
        "core competencies",
        "key skills",
        "technologies",
        "tech stack",
        "tools & technologies",
        "tools and technologies",
        "programming languages",
        "languages & technologies",
        "skills & tools",
    },
    "certifications": {
        "certifications",
        "certificates",
        "licenses",
        "licenses & certifications",
        "licenses and certifications",
        "courses",
        "certifications & courses",
        "training & certifications",
        "professional certifications",
    },
    "activities": {
        "activities",
        "extracurricular",
        "extracurricular activities",
        "leadership",
        "leadership & activities",
        "volunteering",
        "volunteer experience",
        "student activities",
        "awards",
        "honors",
        "honors & awards",
        "achievements",
    },
}

ESSENTIAL_SECTIONS = ("education", "skills")
_ALL_ALIASES = sorted(
    (
        (alias, section_name)
        for section_name, aliases in SECTION_ALIASES.items()
        for alias in aliases
    ),
    key=lambda pair: len(pair[0]),
    reverse=True,
)


def _collapse_spaced_letters(text: str) -> str:
    parts = re.split(r"\s{2,}", text.strip())
    fixed = []
    for part in parts:
        tokens = part.split()
        if len(tokens) >= 4 and all(len(t) == 1 for t in tokens):
            fixed.append("".join(tokens))
        else:
            fixed.append(part)
    return " ".join(fixed)


def clean_line(line: str) -> str:
    cleaned = unicodedata.normalize("NFKC", line)
    cleaned = re.sub(r"[\u200b-\u200f\ufeff\xad]", "", cleaned)
    cleaned = re.sub(rf"^\s*[{PUA_BULLETS}]\s*", "• ", cleaned)
    cleaned = re.sub(r"[\ue000-\uf8ff]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.strip()


def normalize_heading(line: str) -> str:
    cleaned = clean_line(line)
    cleaned = _collapse_spaced_letters(cleaned)
    cleaned = re.sub(r"^[\-\*\u2022\u25aa\u25cf\u25e6\d\.\)\s]+", "", cleaned)
    cleaned = re.sub(r"[:\-\u2013\u2014|•]+$", "", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.strip().lower()


def detect_section(line: str) -> tuple[str | None, str]:
    raw = clean_line(line)
    if not raw or len(raw) > 90:
        return None, ""

    collapsed = _collapse_spaced_letters(raw)
    stripped_prefix = re.sub(r"^[\-\*\u2022\u25aa\u25cf\u25e6\s]+", "", collapsed).strip()
    lower_line = stripped_prefix.lower()

    normalized = normalize_heading(stripped_prefix)
    for section_name, aliases in SECTION_ALIASES.items():
        if normalized in aliases:
            return section_name, ""

    for alias, section_name in _ALL_ALIASES:
        pattern = rf"^{re.escape(alias)}\s*(?:([:\|\-\u2013\u2014])\s*(.+)|(\d{{1,2}}/\d{{4}}.*|\d{{4}}.*))$"
        match = re.match(pattern, lower_line)
        if match:
            leftover = match.group(2) or match.group(3) or ""
            return section_name, leftover.strip()

    return None, ""


def split_into_sections(text: str) -> dict[str, str]:
    sections: dict[str, list[str]] = {"header": []}
    current_section = "header"

    for raw_line in text.splitlines():
        line = clean_line(raw_line)
        if not line:
            continue

        detected, leftover = detect_section(line)
        if detected:
            current_section = detected
            sections.setdefault(current_section, [])
            if leftover:
                sections[current_section].append(leftover)
            continue

        sections.setdefault(current_section, []).append(line)

    return {name: "\n".join(lines).strip() for name, lines in sections.items() if lines}


def get_section_status(sections: dict[str, str]) -> dict[str, list[str]]:
    found = [name for name in sections if name != "header"]
    missing = [name for name in ESSENTIAL_SECTIONS if name not in sections]
    if "experience" not in sections and "projects" not in sections:
        missing.append("experience or projects")
    return {"found": found, "missing": missing}
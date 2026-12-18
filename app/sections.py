import re

SECTION_ALIASES = {
    "summary": {
        "summary",
        "professional summary",
        "career summary",
        "profile",
        "about me",
        "objective",
        "career objective",
    },
    "education": {
        "education",
        "academic background",
        "academics",
        "education & training",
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
    },
    "projects": {
        "projects",
        "personal projects",
        "academic projects",
        "technical projects",
        "selected projects",
        "key projects",
    },
    "skills": {
        "skills",
        "technical skills",
        "core skills",
        "core competencies",
        "technologies",
        "tech stack",
        "tools & technologies",
        "tools and technologies",
        "programming languages",
        "languages & technologies",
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


def normalize_heading(line: str) -> str:
    cleaned = line.strip()
    cleaned = re.sub(r"^[\-\*\u2022\u25aa\u25cf\s]+", "", cleaned)
    cleaned = re.sub(r"[:\-\u2013\u2014|]+$", "", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.strip().lower()


def detect_section(line: str) -> str | None:
    if len(line.strip()) > 45:
        return None
    normalized = normalize_heading(line)
    if not normalized:
        return None
    for section_name, aliases in SECTION_ALIASES.items():
        if normalized in aliases:
            return section_name
    return None


def split_into_sections(text: str) -> dict[str, str]:
    sections: dict[str, list[str]] = {"header": []}
    current_section = "header"

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        detected = detect_section(line)
        if detected:
            current_section = detected
            sections.setdefault(current_section, [])
            continue

        sections.setdefault(current_section, []).append(line)

    return {name: "\n".join(lines).strip() for name, lines in sections.items() if lines}


def get_section_status(sections: dict[str, str]) -> dict[str, list[str]]:
    found = [name for name in sections if name != "header"]
    missing = [name for name in ESSENTIAL_SECTIONS if name not in sections]
    if "experience" not in sections and "projects" not in sections:
        missing.append("experience or projects")
    return {"found": found, "missing": missing}
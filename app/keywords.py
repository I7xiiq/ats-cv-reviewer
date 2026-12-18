import json
import re
import unicodedata
from pathlib import Path

TAXONOMY_PATH = Path(__file__).resolve().parent.parent / "data" / "skills_taxonomy.json"
CASE_SENSITIVE_ALIASES = {"c", "r", "go"}


def load_taxonomy(path: Path = TAXONOMY_PATH) -> dict[str, list[str]]:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def normalize_pdf_quirks(text: str) -> str:
    cleaned = unicodedata.normalize("NFKC", text)
    cleaned = re.sub(r"[\u200b-\u200f\ufeff\xad]", "", cleaned)
    cleaned = re.sub(r"[\ue000-\uf8ff]", " ", cleaned)
    cleaned = re.sub(r"\bAl/M[lL]\b", "AI/ML", cleaned)
    cleaned = re.sub(r"\b(Generative|Agentic|Autonomous|Azure|Vertex|Explainable)\s+Al\b", r"\1 AI", cleaned)
    cleaned = re.sub(r"\bAl\-(Driven|Powered|Based|First|Studio)\b", r"AI-\1", cleaned)
    cleaned = re.sub(r"\bAl\s+(Engineer|Engineering|Systems?|Models?|Solutions?|Agents?|Pipelines?|Tools?|Applications?|Studio|Community|Products?|Strategies|Security|Chatbot|Chatbots|Techniques|Workflows?)\b", r"AI \1", cleaned)
    cleaned = re.sub(r"\bAlOps\b", "AIOps", cleaned)
    cleaned = re.sub(r"\bGPT\-40\b", "GPT-4o", cleaned)
    return cleaned


def _alias_matches(text: str, alias: str) -> bool:
    if alias in CASE_SENSITIVE_ALIASES:
        token = alias.upper() if alias in {"c", "r"} else "Go"
        if alias == "c":
            pattern = r"(?<![a-zA-Z0-9])C(?![a-zA-Z0-9+#])"
        else:
            pattern = rf"(?<![a-zA-Z0-9]){re.escape(token)}(?![a-zA-Z0-9])"
        return bool(re.search(pattern, text))

    pattern = rf"(?<![a-zA-Z0-9]){re.escape(alias)}(?![a-zA-Z0-9])"
    return bool(re.search(pattern, text, flags=re.IGNORECASE))


def extract_skills(text: str, taxonomy: dict[str, list[str]]) -> set[str]:
    normalized = normalize_pdf_quirks(text)
    found: set[str] = set()
    for canonical, aliases in taxonomy.items():
        if any(_alias_matches(normalized, alias) for alias in aliases):
            found.add(canonical)
    return found


def match_keywords(cv_text: str, jd_text: str, sections: dict[str, str]) -> dict:
    taxonomy = load_taxonomy()
    cv_skills = extract_skills(cv_text, taxonomy)
    jd_skills = extract_skills(jd_text, taxonomy) if jd_text.strip() else set()

    skill_locations: dict[str, list[str]] = {}
    has_real_sections = any(name != "header" for name in sections)
    if has_real_sections:
        section_skills = {
            name: extract_skills(content, taxonomy)
            for name, content in sections.items()
            if name != "header"
        }
        for skill in cv_skills:
            locs = [name for name, sset in section_skills.items() if skill in sset]
            skill_locations[skill] = locs

    if jd_skills:
        matched = sorted(jd_skills & cv_skills)
        missing = sorted(jd_skills - cv_skills)
        extra_cv = sorted(cv_skills - jd_skills)[:14]

        weighted_hits = 0.0
        for skill in matched:
            locs = skill_locations.get(skill, [])
            if not has_real_sections or "experience" in locs or "projects" in locs or "summary" in locs:
                weighted_hits += 1.0
            else:
                weighted_hits += 0.85

        score = round(min(100.0, (weighted_hits / len(jd_skills)) * 100.0))
        mode = "jd_match"
    else:
        matched = sorted(cv_skills)[:20]
        missing = []
        extra_cv = []
        score = round(min(100.0, len(cv_skills) * 6.0))
        mode = "cv_only"

    return {
        "mode": mode,
        "score": int(score),
        "matched": matched,
        "missing": missing,
        "extra_cv_skills": extra_cv,
        "jd_skill_count": len(jd_skills),
        "cv_skill_count": len(cv_skills),
        "skill_locations": skill_locations,
    }
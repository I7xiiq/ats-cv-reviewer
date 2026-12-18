import re

from app.keywords import normalize_pdf_quirks

STRONG_VERBS = {
    "achieved", "architected", "automated", "boosted", "built", "centralized",
    "collaborated", "constructed", "converted", "created", "cut", "decreased",
    "delivered", "deployed", "designed", "developed", "drove", "eliminated",
    "engineered", "enhanced", "established", "exceeded", "executed", "expanded",
    "expedited", "extracted", "formulated", "generated", "guided", "implemented",
    "improved", "increased", "initiated", "integrated", "launched", "led",
    "maintained", "managed", "mentored", "migrated", "modeled", "modernized",
    "optimized", "orchestrated", "pioneered", "predicted", "produced", "reduced",
    "refactored", "resolved", "scaled", "secured", "simplified", "solved",
    "spearheaded", "streamlined", "structured", "surpassed", "trained",
    "transformed", "upgraded", "validated", "visualized", "championed", "applied",
}

WEAK_PHRASES = (
    "responsible for",
    "worked on",
    "helped with",
    "assisted in",
    "duties included",
    "tasked with",
    "participated in",
    "familiar with",
    "hard working",
    "team player",
    "go-getter",
)

METRIC_PATTERN = re.compile(
    r"(\d+(?:\.\d+)?\s*%)"
    r"|(\$\s*\d+(?:\.\d+)?\s*[kmbKMB]?)"
    r"|(\b\d+(?:\.\d+)?\s*[xX]\b)"
    r"|(\b\d+\s*\+)"
    r"|(\b\d+(?:[.,]\d+)?\s*(?:users|clients|customers|hours|hrs|ms|seconds|minutes|days|weeks|months|entities|models|requests|pipelines|teams|mentees|revenue|savings|accuracy|f1|latency|tests|orders|sales|projects|features|datasets|records)\b)",
    flags=re.IGNORECASE,
)

EMAIL_PATTERN = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
PHONE_PATTERN = re.compile(r"(?:\+\d{1,3}[\s\-]?)?\(?\d{2,4}\)?[\s\-]?\d{3,4}[\s\-]?\d{3,4}")
BULLET_PREFIX = re.compile(r"^[\-\*\u2022\u25aa\u25cf\u25e6]+\s*")
TOPIC_LEAD = re.compile(r"^([A-Za-z0-9 &/\-\+\(\)]{3,65}):\s+(.+)$")


def _extract_bullets(text: str, sections: dict[str, str]) -> list[str]:
    source_parts = []
    if sections.get("experience"):
        source_parts.append(sections["experience"])
    if sections.get("projects"):
        source_parts.append(sections["projects"])
    source_text = "\n".join(source_parts).strip() if source_parts else text

    bullets: list[str] = []
    current = ""

    for raw_line in source_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if EMAIL_PATTERN.search(line) or re.match(r"^\d{1,2}/\d{4}\s*[-–]\s*(\d{1,2}/\d{4}|current|present|currently)$", line, flags=re.I):
            continue

        is_bullet = bool(BULLET_PREFIX.match(line))
        clean = BULLET_PREFIX.sub("", line).strip()
        lead_match = TOPIC_LEAD.match(clean)
        looks_like_entry = bool(lead_match and len(clean.split()) >= 8 and lead_match.group(1).lower() not in {"languages", "platforms", "frameworks & tools", "database systems", "core skills", "applications", "practices", "tools & libraries"})

        if is_bullet or looks_like_entry:
            if current and len(current) >= 35:
                bullets.append(current)
            current = clean
        elif current and len(current) < 420 and (line[0].islower() or not line.isupper()):
            if len(line.split(",")) < 6:
                current = f"{current} {clean}"
        else:
            if current and len(current) >= 35:
                bullets.append(current)
            current = ""

    if current and len(current) >= 35:
        bullets.append(current)

    deduped = []
    seen = set()
    for b in bullets:
        key = b[:80].lower()
        if key not in seen and len(b.split()) >= 6:
            seen.add(key)
            deduped.append(b)
    return deduped


def _check_first_verb(bullet: str) -> tuple[bool, str]:
    text = bullet
    lead_match = TOPIC_LEAD.match(text)
    if lead_match:
        text = lead_match.group(2).strip()
    words = re.findall(r"[a-zA-Z]+", text.lower())
    if not words:
        return False, ""
    if words[0] in STRONG_VERBS:
        return True, words[0]
    if len(words) > 1 and words[0].endswith("ly") and words[1] in STRONG_VERBS:
        return True, words[1]
    return False, words[0]


def _find_repeated_words(text: str) -> list[str]:
    matches = re.findall(r"\b([A-Za-z]{4,})\s*,\s*\1\b", text, flags=re.IGNORECASE)
    unique = []
    for m in matches:
        if m.lower() not in {u.lower() for u in unique}:
            unique.append(m)
    return unique[:5]


def _detect_pdf_quirks(raw_text: str) -> list[str]:
    quirks = []
    if re.search(r"\b(Generative|Agentic|Autonomous|Azure|Vertex)\s+Al\b|\bAl/M[lL]\b|\bGPT\-40\b", raw_text):
        quirks.append("Font encoding turns 'AI' into 'Al' (or 'GPT-4o' into 'GPT-40') during PDF extraction.")
    return quirks


def audit_resume_rules(raw_text: str, parsed: dict, sections: dict[str, str], section_status: dict) -> dict:
    text = normalize_pdf_quirks(raw_text)
    word_count = len(text.split())
    image_count = parsed.get("image_count", 0)
    is_scanned = parsed.get("is_scanned", False)

    has_email = bool(EMAIL_PATTERN.search(text))
    has_phone = bool(PHONE_PATTERN.search(text))
    has_linkedin = "linkedin" in text.lower()
    has_github = "github" in text.lower()

    bullets = _extract_bullets(text, sections)
    quantified_count = 0
    strong_verb_count = 0
    weak_phrase_count = 0
    good_length_count = 0
    weak_bullets = []

    for bullet in bullets:
        has_metric = bool(METRIC_PATTERN.search(bullet))
        has_verb, first_word = _check_first_verb(bullet)
        lower_b = bullet.lower()
        found_weak_phrase = next((p for p in WEAK_PHRASES if p in lower_b), None)
        too_long = len(bullet.split()) > 38

        if has_metric:
            quantified_count += 1
        if has_verb:
            strong_verb_count += 1
        if found_weak_phrase:
            weak_phrase_count += 1
        if not too_long:
            good_length_count += 1

        issues = []
        if not has_verb:
            issues.append(f"Weak opener ('{first_word}')" if first_word else "Missing action verb")
        if found_weak_phrase:
            issues.append(f"Passive phrase: '{found_weak_phrase}'")
        if not has_metric:
            issues.append("No measurable metric (%, $, count, time)")
        if too_long:
            issues.append("Bullet is long (> 38 words)")

        if issues and len(weak_bullets) < 6:
            weak_bullets.append({
                "text": bullet[:220] + ("..." if len(bullet) > 220 else ""),
                "issues": issues,
                "tip": "Rewrite with XYZ: Accomplished [X] as measured by [Y], by doing [Z].",
            })

    total_bullets = len(bullets)
    if total_bullets > 0:
        verb_ratio = strong_verb_count / total_bullets
        metric_ratio = quantified_count / total_bullets
        length_ratio = good_length_count / total_bullets
        penalty = min(15, weak_phrase_count * 5)
        impact_score = max(0, min(100, round(verb_ratio * 35 + metric_ratio * 45 + length_ratio * 20 - penalty)))
    else:
        impact_score = 25

    structure_score = 100
    missing_sections = section_status.get("missing", [])
    if is_scanned:
        structure_score -= 55
    if "education" in missing_sections:
        structure_score -= 12
    if "skills" in missing_sections:
        structure_score -= 15
    if "experience or projects" in missing_sections:
        structure_score -= 20
    if image_count >= 5:
        structure_score -= 12
    elif image_count >= 2:
        structure_score -= 6
    if word_count > 1350:
        structure_score -= 12
    elif word_count > 1050:
        structure_score -= 5
    elif word_count < 200:
        structure_score -= 15
    if not has_email:
        structure_score -= 8
    if not has_linkedin and not has_github:
        structure_score -= 5

    structure_score = max(0, min(100, structure_score))

    return {
        "impact_score": impact_score,
        "structure_score": structure_score,
        "bullet_stats": {
            "total": total_bullets,
            "strong_verbs": strong_verb_count,
            "quantified": quantified_count,
            "weak_phrases": weak_phrase_count,
            "good_length": good_length_count,
        },
        "weak_bullets": weak_bullets,
        "contact": {
            "email": has_email,
            "phone": has_phone,
            "linkedin": has_linkedin,
            "github": has_github,
        },
        "word_count": word_count,
        "image_count": image_count,
        "pdf_quirks": _detect_pdf_quirks(raw_text),
        "repeated_words": _find_repeated_words(raw_text),
    }
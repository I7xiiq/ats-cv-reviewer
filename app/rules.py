import re

from app.keywords import normalize_pdf_quirks

# Heuristic scoring constants — not yet calibrated on a labeled CV benchmark
MAX_BULLET_WORDS = 38
MIN_BULLET_CHARS = 35
MIN_BULLET_WORDS = 6
MAX_WEAK_BULLETS_RETURNED = 6

VERB_SCORE_WEIGHT = 35
METRIC_SCORE_WEIGHT = 45
LENGTH_SCORE_WEIGHT = 20
WEAK_PHRASE_PENALTY = 5
MAX_WEAK_PHRASE_PENALTY = 15
NO_BULLETS_FALLBACK_SCORE = 25

SCANNED_PDF_PENALTY = 55
MISSING_EDUCATION_PENALTY = 12
MISSING_SKILLS_PENALTY = 15
MISSING_EXP_PROJECTS_PENALTY = 20
HIGH_IMAGE_COUNT_THRESHOLD = 5
HIGH_IMAGE_PENALTY = 12
LOW_IMAGE_COUNT_THRESHOLD = 2
LOW_IMAGE_PENALTY = 6
HIGH_WORD_COUNT_THRESHOLD = 1350
HIGH_WORD_PENALTY = 12
MID_WORD_COUNT_THRESHOLD = 1050
MID_WORD_PENALTY = 5
LOW_WORD_COUNT_THRESHOLD = 200
LOW_WORD_PENALTY = 15
MISSING_EMAIL_PENALTY = 8
MISSING_LINKS_PENALTY = 5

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

IGNORED_TOPIC_LEADS = {
    "languages", "platforms", "frameworks & tools", "database systems",
    "core skills", "applications", "practices", "tools & libraries",
    "tech stack", "technologies", "tools",
}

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
BULLET_CHARS = r"\-\*\u00b7\u2013\u2014\u2022\u2023\u2043\u2219\u25aa\u25ab\u25a0\u25b8\u25ba\u25cb\u25cf\u25e6\u00bb\u203a\uf0b7\uf0a7"
BULLET_PREFIX = re.compile(rf"^[{BULLET_CHARS}]+\s*")
STANDALONE_BULLET = re.compile(rf"^[{BULLET_CHARS}]+$")
DATE_RANGE_LINE = re.compile(
    r"^\d{1,2}/\d{4}\s*[-–]\s*(\d{1,2}/\d{4}|current|present|currently)$",
    flags=re.IGNORECASE,
)
TOPIC_LEAD = re.compile(r"^([A-Za-z0-9 &/\-\+\(\)]{3,65}):\s+(.+)$")


def _is_metadata_line(line: str) -> bool:
    if EMAIL_PATTERN.search(line) or DATE_RANGE_LINE.match(line):
        return True
    if re.search(r"(https?://|github\.com|linkedin\.com)", line, flags=re.IGNORECASE) and len(line.split()) <= 5:
        return True
    return False


def _extract_bullets(text: str, sections: dict[str, str]) -> list[str]:
    source_parts = []
    if sections.get("experience"):
        source_parts.append(sections["experience"])
    if sections.get("projects"):
        source_parts.append(sections["projects"])
    source_text = "\n".join(source_parts).strip() if source_parts else text

    bullets: list[str] = []
    current = ""
    pending_bullet = False

    for raw_line in source_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if STANDALONE_BULLET.match(line):
            pending_bullet = True
            continue
        if _is_metadata_line(line):
            pending_bullet = False
            continue

        is_bullet = pending_bullet or bool(BULLET_PREFIX.match(line))
        pending_bullet = False
        clean = BULLET_PREFIX.sub("", line).strip()
        lead_match = TOPIC_LEAD.match(clean)
        looks_like_entry = bool(
            lead_match
            and len(clean.split()) >= 8
            and lead_match.group(1).strip().lower() not in IGNORED_TOPIC_LEADS
        )

        if is_bullet or looks_like_entry:
            if current and len(current) >= MIN_BULLET_CHARS:
                bullets.append(current)
            current = clean
        elif current and len(current) < 420 and (line[0].islower() or not line.isupper()):
            if len(line.split(",")) < 6:
                current = f"{current} {clean}"
        else:
            if current and len(current) >= MIN_BULLET_CHARS:
                bullets.append(current)
            current = ""

    if current and len(current) >= MIN_BULLET_CHARS:
        bullets.append(current)

    if not bullets and source_parts:
        for raw_line in source_text.splitlines():
            line = raw_line.strip()
            if not line or _is_metadata_line(line) or line.isupper():
                continue
            if line.count(",") >= 4 or len(line.split()) < 7:
                continue
            if re.match(r"^(tech stack|technologies|skills|tools)\s*:", line, flags=re.IGNORECASE):
                continue
            bullets.append(line)

    deduped = []
    seen = set()
    for bullet in bullets:
        key = bullet[:80].lower()
        if key not in seen and len(bullet.split()) >= MIN_BULLET_WORDS:
            seen.add(key)
            deduped.append(bullet)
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
        too_long = len(bullet.split()) > MAX_BULLET_WORDS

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
            issues.append(f"Bullet is long (> {MAX_BULLET_WORDS} words)")

        if issues and len(weak_bullets) < MAX_WEAK_BULLETS_RETURNED:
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
        penalty = min(MAX_WEAK_PHRASE_PENALTY, weak_phrase_count * WEAK_PHRASE_PENALTY)
        impact_score = max(
            0,
            min(
                100,
                round(
                    verb_ratio * VERB_SCORE_WEIGHT
                    + metric_ratio * METRIC_SCORE_WEIGHT
                    + length_ratio * LENGTH_SCORE_WEIGHT
                    - penalty
                ),
            ),
        )
    else:
        impact_score = NO_BULLETS_FALLBACK_SCORE

    structure_score = 100
    missing_sections = section_status.get("missing", [])
    if is_scanned:
        structure_score -= SCANNED_PDF_PENALTY
    if "education" in missing_sections:
        structure_score -= MISSING_EDUCATION_PENALTY
    if "skills" in missing_sections:
        structure_score -= MISSING_SKILLS_PENALTY
    if "experience or projects" in missing_sections:
        structure_score -= MISSING_EXP_PROJECTS_PENALTY
    if image_count >= HIGH_IMAGE_COUNT_THRESHOLD:
        structure_score -= HIGH_IMAGE_PENALTY
    elif image_count >= LOW_IMAGE_COUNT_THRESHOLD:
        structure_score -= LOW_IMAGE_PENALTY
    if word_count > HIGH_WORD_COUNT_THRESHOLD:
        structure_score -= HIGH_WORD_PENALTY
    elif word_count > MID_WORD_COUNT_THRESHOLD:
        structure_score -= MID_WORD_PENALTY
    elif word_count < LOW_WORD_COUNT_THRESHOLD:
        structure_score -= LOW_WORD_PENALTY
    if not has_email:
        structure_score -= MISSING_EMAIL_PENALTY
    if not has_linkedin and not has_github:
        structure_score -= MISSING_LINKS_PENALTY

    return {
        "impact_score": impact_score,
        "structure_score": max(0, min(100, structure_score)),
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
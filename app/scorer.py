from app.keywords import match_keywords
from app.matcher import compute_jd_similarity
from app.rules import audit_resume_rules

# Heuristic scoring weights — not yet calibrated on a labeled CV benchmark
WEIGHT_KEYWORDS = 0.35
WEIGHT_CONTEXT = 0.25
WEIGHT_IMPACT = 0.20
WEIGHT_STRUCTURE = 0.20

CV_ONLY_WEIGHT_IMPACT = 0.50
CV_ONLY_WEIGHT_STRUCTURE = 0.35
CV_ONLY_WEIGHT_KEYWORDS = 0.15

STRONG_MATCH_THRESHOLD = 80
GOOD_MATCH_THRESHOLD = 60
MODERATE_MATCH_THRESHOLD = 40
LOW_SIMILARITY_NOTE_THRESHOLD = 55


def _get_verdict(score: int) -> str:
    if score >= STRONG_MATCH_THRESHOLD:
        return "STRONG MATCH"
    if score >= GOOD_MATCH_THRESHOLD:
        return "GOOD MATCH"
    if score >= MODERATE_MATCH_THRESHOLD:
        return "MODERATE MATCH"
    return "LOW MATCH"


def _build_recommendations(
    parsed: dict,
    section_status: dict,
    kw: dict,
    rules: dict,
    sim: dict,
) -> list[dict]:
    recs: list[dict] = []

    if parsed.get("is_scanned"):
        recs.append({
            "priority": "HIGH",
            "category": "Parsing",
            "title": "Export as text-based PDF",
            "detail": "Almost no text was extracted. Scanned or image-based PDFs are dropped by most ATS parsers.",
        })

    missing_sections = section_status.get("missing", [])
    if missing_sections:
        recs.append({
            "priority": "HIGH",
            "category": "Sections",
            "title": "Fix or add standard section headings",
            "detail": f"Could not detect: {', '.join(missing_sections)}. Use clear single-line headings like Education, Skills, Experience, and Projects.",
        })

    if kw["mode"] == "jd_match" and kw["missing"]:
        top_missing = ", ".join(kw["missing"][:10])
        recs.append({
            "priority": "HIGH",
            "category": "Keywords",
            "title": f"Address {len(kw['missing'])} missing JD skill(s)",
            "detail": f"Missing from CV: {top_missing}. Add them in Skills or Experience only if you genuinely have hands-on experience.",
        })

    bstats = rules["bullet_stats"]
    if bstats["total"] == 0:
        recs.append({
            "priority": "HIGH",
            "category": "Impact",
            "title": "Add structured bullet points",
            "detail": "No clear experience/project bullets were detected. Use concise bullets starting with action verbs and metrics.",
        })
    else:
        unquantified = bstats["total"] - bstats["quantified"]
        if unquantified >= max(2, bstats["total"] // 3):
            recs.append({
                "priority": "MEDIUM",
                "category": "Impact",
                "title": f"Quantify {unquantified} of {bstats['total']} bullet points",
                "detail": "Add numbers (%, latency, accuracy, cost savings, users, or time saved) using Google's XYZ formula: Accomplished [X] as measured by [Y], by doing [Z].",
            })
        weak_openers = bstats["total"] - bstats["strong_verbs"]
        if weak_openers >= max(2, bstats["total"] // 3):
            recs.append({
                "priority": "MEDIUM",
                "category": "Impact",
                "title": f"Strengthen {weak_openers} weak bullet opener(s)",
                "detail": "Start bullets with strong Harvard-style verbs like Engineered, Built, Optimized, Automated, Deployed, or Reduced.",
            })

    if rules["word_count"] > 1350:
        recs.append({
            "priority": "MEDIUM",
            "category": "Length",
            "title": f"Trim resume length ({rules['word_count']} words)",
            "detail": "This CV is very dense. Aim for ~500–950 words across 1–2 crisp pages so recruiters and ATS ranking stay focused.",
        })
    elif rules["word_count"] < 200:
        recs.append({
            "priority": "MEDIUM",
            "category": "Length",
            "title": f"Expand resume content ({rules['word_count']} words)",
            "detail": "The CV looks sparse. Add project details, technologies used, and measurable results.",
        })

    if rules["image_count"] >= 4:
        recs.append({
            "priority": "MEDIUM",
            "category": "Formatting",
            "title": f"Reduce embedded images/icons ({rules['image_count']} found)",
            "detail": "Heavy icons, logos, or graphics can scramble text order or break strict ATS parsers. Stick to clean text and simple dividers.",
        })

    contact = rules["contact"]
    missing_contact = [k for k in ("email", "linkedin", "github") if not contact[k]]
    if missing_contact:
        recs.append({
            "priority": "LOW",
            "category": "Contact",
            "title": "Add missing contact links",
            "detail": f"Consider adding: {', '.join(missing_contact)}.",
        })

    for quirk in rules["pdf_quirks"]:
        recs.append({
            "priority": "LOW",
            "category": "PDF Font",
            "title": "Check PDF font encoding",
            "detail": quirk + " Re-exporting from Word, Google Docs, or Overleaf with a standard font fixes it.",
        })

    if rules["repeated_words"]:
        recs.append({
            "priority": "LOW",
            "category": "Proofreading",
            "title": "Remove duplicate term(s)",
            "detail": f"Repeated adjacent word(s) detected: {', '.join(rules['repeated_words'])}.",
        })

    if kw["mode"] == "jd_match" and sim["score"] is not None and sim["score"] < LOW_SIMILARITY_NOTE_THRESHOLD:
        recs.append({
            "priority": "MEDIUM",
            "category": "Alignment",
            "title": "Tailor summary and bullets to the target role",
            "detail": f"Text context match is {sim['score']}%. Mirror the role's exact phrasing for your matching projects and stack.",
        })

    priority_rank = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
    recs.sort(key=lambda item: priority_rank.get(item["priority"], 3))
    return recs


def run_ats_review(parsed: dict, sections: dict[str, str], section_status: dict, jd_text: str) -> dict:
    kw = match_keywords(parsed["text"], jd_text, sections)
    rules = audit_resume_rules(parsed["text"], parsed, sections, section_status)
    sim = compute_jd_similarity(parsed["text"], jd_text)

    if kw["mode"] == "jd_match" and sim["score"] is not None:
        overall = round(
            WEIGHT_KEYWORDS * kw["score"]
            + WEIGHT_CONTEXT * sim["score"]
            + WEIGHT_IMPACT * rules["impact_score"]
            + WEIGHT_STRUCTURE * rules["structure_score"]
        )
        breakdown = [
            {"label": "Keyword & Skill Match", "weight": f"{int(WEIGHT_KEYWORDS * 100)}%", "score": kw["score"]},
            {"label": "Context & JD Match (TF Cosine)", "weight": f"{int(WEIGHT_CONTEXT * 100)}%", "score": sim["score"]},
            {"label": "Impact & XYZ Bullets", "weight": f"{int(WEIGHT_IMPACT * 100)}%", "score": rules["impact_score"]},
            {"label": "Parsing & Section Structure", "weight": f"{int(WEIGHT_STRUCTURE * 100)}%", "score": rules["structure_score"]},
        ]
    else:
        overall = round(
            CV_ONLY_WEIGHT_IMPACT * rules["impact_score"]
            + CV_ONLY_WEIGHT_STRUCTURE * rules["structure_score"]
            + CV_ONLY_WEIGHT_KEYWORDS * kw["score"]
        )
        breakdown = [
            {"label": "Impact & XYZ Bullets", "weight": f"{int(CV_ONLY_WEIGHT_IMPACT * 100)}%", "score": rules["impact_score"]},
            {"label": "Parsing & Section Structure", "weight": f"{int(CV_ONLY_WEIGHT_STRUCTURE * 100)}%", "score": rules["structure_score"]},
            {"label": "Skill Coverage (No JD)", "weight": f"{int(CV_ONLY_WEIGHT_KEYWORDS * 100)}%", "score": kw["score"]},
        ]

    recommendations = _build_recommendations(parsed, section_status, kw, rules, sim)

    return {
        "mode": kw["mode"],
        "overall_score": int(max(0, min(100, overall))),
        "verdict": _get_verdict(int(overall)) if kw["mode"] == "jd_match" else "CV AUDIT ONLY",
        "breakdown": breakdown,
        "keywords": kw,
        "similarity": sim,
        "rules": rules,
        "recommendations": recommendations,
    }
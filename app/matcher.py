import math
import re
from collections import Counter

from app.keywords import normalize_pdf_quirks

STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "in", "on", "at", "to", "for", "of",
    "with", "by", "from", "as", "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "do", "does", "did", "will", "would", "should", "could",
    "can", "may", "might", "that", "this", "these", "those", "we", "you", "your",
    "our", "their", "they", "it", "its", "who", "which", "using", "use", "used",
    "into", "across", "within", "about", "through", "such", "also", "more", "most",
    "other", "some", "any", "all", "both", "each", "over", "well", "strong",
    "required", "preferred", "seeking", "looking", "role", "position", "candidate",
    "experience", "experienced", "years", "year", "plus", "familiarity", "proven",
    "ability", "skills", "skill", "work", "working", "team", "teams", "good",
    "excellent", "clean", "great", "including", "hands", "closely", "maintain",
    "build", "building", "design", "write", "support", "help", "make", "need",
}


def _tokenize(text: str) -> list[str]:
    normalized = normalize_pdf_quirks(text).lower()
    raw_tokens = re.findall(r"[a-z0-9][a-z0-9\+\#\.\-/]*", normalized)
    tokens = []
    for tok in raw_tokens:
        tok = tok.strip(".-/")
        if len(tok) < 2 and tok not in {"c", "r"}:
            continue
        if tok in STOPWORDS or tok.isdigit():
            continue
        tokens.append(tok)
    return tokens


def _make_features(tokens: list[str]) -> Counter:
    counts = Counter(tokens)
    for i in range(len(tokens) - 1):
        bigram = f"{tokens[i]} {tokens[i + 1]}"
        counts[bigram] += 1
    return counts


def _sublinear_cosine(vec_a: Counter, vec_b: Counter) -> float:
    if not vec_a or not vec_b:
        return 0.0
    common = set(vec_a) & set(vec_b)
    if not common:
        return 0.0

    wa = {k: 1.0 + math.log(v) for k, v in vec_a.items()}
    wb = {k: 1.0 + math.log(v) for k, v in vec_b.items()}

    dot = sum(wa[k] * wb[k] for k in common)
    norm_a = math.sqrt(sum(v * v for v in wa.values()))
    norm_b = math.sqrt(sum(v * v for v in wb.values()))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def compute_jd_similarity(cv_text: str, jd_text: str) -> dict:
    if not jd_text.strip():
        return {
            "score": None,
            "method": "No JD provided",
            "raw_cosine": 0.0,
            "term_recall": 0.0,
            "matched_terms": [],
            "missing_terms": [],
        }

    cv_tokens = _tokenize(cv_text)
    jd_tokens = _tokenize(jd_text)
    if not jd_tokens:
        return {
            "score": 0,
            "method": "TF-IDF Cosine + Term Recall",
            "raw_cosine": 0.0,
            "term_recall": 0.0,
            "matched_terms": [],
            "missing_terms": [],
        }

    cv_feats = _make_features(cv_tokens)
    jd_feats = _make_features(jd_tokens)
    raw_cosine = _sublinear_cosine(jd_feats, cv_feats)

    jd_unique = list(dict.fromkeys(jd_tokens))
    cv_set = set(cv_tokens)
    matched_terms = [t for t in jd_unique if t in cv_set]
    missing_terms = [t for t in jd_unique if t not in cv_set]
    term_recall = len(matched_terms) / len(jd_unique)

    blended = 0.60 * term_recall + 0.40 * min(1.0, raw_cosine / 0.38)
    score = round(min(100.0, blended * 100.0))

    return {
        "score": int(score),
        "method": "Sublinear TF Cosine + Term Recall",
        "raw_cosine": round(raw_cosine, 3),
        "term_recall": round(term_recall, 3),
        "matched_terms": matched_terms[:16],
        "missing_terms": missing_terms[:16],
    }
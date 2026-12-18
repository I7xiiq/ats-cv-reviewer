import math
import re
from collections import Counter

from app.keywords import normalize_pdf_quirks

# Heuristic blending weights — not yet calibrated on a labeled CV benchmark
TERM_RECALL_WEIGHT = 0.60
COSINE_WEIGHT = 0.40
COSINE_SATURATION = 0.38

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
    "ability", "skills", "skill", "work", "working", "good", "excellent", "great",
    "including", "hands", "closely", "help", "make", "need",
}

PROTECTED_STEM_TOKENS = {
    "aws", "css", "sass", "less", "keras", "pandas", "numpy", "pytorch",
    "tensorflow", "flask", "fastapi", "django", "nextjs", "nodejs", "express",
    "postgres", "postgresql", "redis", "kubernetes", "nginx", "prometheus",
    "jenkins", "devops", "mlops", "llmops", "aiops", "analysis", "analytics",
    "statistics", "series", "saas", "paas", "iaas", "bias", "class", "loss",
    "process", "business", "access", "status", "linux", "regex", "pytest",
}


def _stem(token: str) -> str:
    if token in PROTECTED_STEM_TOKENS or len(token) <= 4:
        return token
    if any(ch in token for ch in "+#./") or any(ch.isdigit() for ch in token):
        return token

    if token.endswith("ies") and len(token) > 5:
        return token[:-3] + "y"
    if token.endswith("ing") and len(token) > 6:
        base = token[:-3]
        if len(base) >= 3 and base[-1] == base[-2]:
            base = base[:-1]
        return base
    if token.endswith("ed") and len(token) > 5:
        base = token[:-2]
        if len(base) >= 3 and base[-1] == base[-2]:
            base = base[:-1]
        return base
    if token.endswith("es") and len(token) > 5 and token[-3] in {"s", "x", "z"}:
        return token[:-2]
    if token.endswith("s") and not token.endswith(("ss", "us", "is", "as")):
        token = token[:-1]
    if len(token) > 4 and token.endswith("e") and not token.endswith(("ee", "ie")):
        token = token[:-1]
    return token


def _tokenize_with_display(text: str) -> tuple[list[str], dict[str, str]]:
    normalized = normalize_pdf_quirks(text).lower()
    raw_tokens = re.findall(r"[a-z0-9][a-z0-9\+\#\.\-/]*", normalized)
    stems: list[str] = []
    display_map: dict[str, str] = {}

    for tok in raw_tokens:
        tok = tok.strip(".-/")
        if len(tok) < 2 and tok not in {"c", "r"}:
            continue
        if tok in STOPWORDS or tok.isdigit():
            continue
        stemmed = _stem(tok)
        stems.append(stemmed)
        display_map.setdefault(stemmed, tok)

    return stems, display_map


def _make_features(tokens: list[str]) -> Counter:
    counts = Counter(tokens)
    for i in range(len(tokens) - 1):
        counts[f"{tokens[i]} {tokens[i + 1]}"] += 1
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

    cv_tokens, _ = _tokenize_with_display(cv_text)
    jd_tokens, jd_display = _tokenize_with_display(jd_text)
    if not jd_tokens:
        return {
            "score": 0,
            "method": "Sublinear TF Cosine + Term Recall",
            "raw_cosine": 0.0,
            "term_recall": 0.0,
            "matched_terms": [],
            "missing_terms": [],
        }

    raw_cosine = _sublinear_cosine(_make_features(jd_tokens), _make_features(cv_tokens))

    jd_unique = list(dict.fromkeys(jd_tokens))
    cv_set = set(cv_tokens)
    matched_terms = [jd_display[t] for t in jd_unique if t in cv_set]
    missing_terms = [jd_display[t] for t in jd_unique if t not in cv_set]
    term_recall = len(matched_terms) / len(jd_unique)

    blended = TERM_RECALL_WEIGHT * term_recall + COSINE_WEIGHT * min(1.0, raw_cosine / COSINE_SATURATION)
    score = round(min(100.0, blended * 100.0))

    return {
        "score": int(score),
        "method": "Sublinear TF Cosine + Term Recall",
        "raw_cosine": round(raw_cosine, 3),
        "term_recall": round(term_recall, 3),
        "matched_terms": matched_terms[:16],
        "missing_terms": missing_terms[:16],
    }
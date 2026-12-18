<div align="center">

# SIGNALCV

**Local-first, modular ATS resume reviewer built for tech, data, and AI roles.**

`BY | AHMED MAGD`

![Python](https://img.shields.io/badge/Python-3.10%2B-0b0b0b?style=flat-square&logo=python&logoColor=f4f1ea)
![Flask](https://img.shields.io/badge/Flask-Web%20API-0b0b0b?style=flat-square&logo=flask&logoColor=f4f1ea)
![PyMuPDF](https://img.shields.io/badge/PyMuPDF-PDF%20Engine-0b0b0b?style=flat-square)
![Taxonomy](https://img.shields.io/badge/Skills%20Taxonomy-129%20Tech%20%26%20AI-0b0b0b?style=flat-square)
![Privacy](https://img.shields.io/badge/Privacy-Local--First-0b0b0b?style=flat-square)

[Screenshots](#screenshots) · [Features](#key-features) · [Architecture](#architecture) · [Scoring](#scoring-methodology) · [Quick Start](#quick-start) · [API](#api-reference) · [Roadmap](#roadmap)

</div>

---

## Overview

**SIGNALCV** analyzes PDF resumes against target job descriptions completely locally — without storing uploaded files or calling external paid APIs. It parses raw PDF text blocks in reading order, detects standard resume sections, matches technical skills using alias rules, audits bullet points against Harvard and Google XYZ guidelines, and returns a prioritized edit checklist through a minimal off-white web interface.

Built specifically for **software engineering, data analysis, and AI/ML** candidates who want transparent, explainable feedback instead of a black-box score.

---

## Screenshots

Demo run using a synthetic sample resume (`Sample ATS Resume - Karim Hassan.pdf`, 1 page, 364 words, 0 images) scored against a 92-word *Data Platform & MLOps Engineer* job description (**`50% — MODERATE MATCH`**).

### 1. Workspace — Resume Upload & Job Description
![SIGNALCV Workspace — PDF upload and target job description input](docs/workspace.png)

### 2. Score Breakdown & Skill Gap Analysis
![SIGNALCV Score Report — 50% Moderate Match with matched and missing skills](docs/report-score.png)

### 3. Prioritized Edits & Parsing Audit
![SIGNALCV Action Plan — prioritized edits and section audit](docs/report-audit.png)

---

## Key Features

- **Block-Level PDF Parsing (`PyMuPDF`):** Extracts text blocks sorted by visual coordinates, counts embedded images, and flags scanned or image-only PDFs that automated ATS parsers typically drop.
- **Resilient Section Segmentation:** Normalizes unicode ligatures, spaced headings, and trailing dates/delimiters to detect `summary`, `education`, `experience`, `projects`, `skills`, `certifications`, and `activities`.
- **Alias-Aware Skill Matching (129 Canonical Skills):** Recognizes real-world equivalents (e.g., `NLP` ↔ `Natural Language Processing`, `sklearn` ↔ `scikit-learn`, `RAG` ↔ `Retrieval-Augmented Generation`, `k8s` ↔ `Kubernetes`), handles case-sensitive tokens (`C`, `R`, `Go`), and corrects common PDF font glitches (e.g., `Al` → `AI`, `GPT-40` → `GPT-4o`).
- **Context Similarity Engine:** Computes sublinear TF cosine similarity over unigrams and bigrams blended with JD term recall to measure alignment beyond exact skill tags.
- **Harvard & Google XYZ Bullet Auditor:** Evaluates action verbs, measurable metrics (`%`, `$`, multipliers, counts, latency/time), bullet length, passive phrases, duplicate adjacent words, and contact links.
- **Prioritized Action Plan:** Outputs categorized edits (`HIGH`, `MEDIUM`, `LOW`) along with weak bullets flagged for rewriting.
- **Two Analysis Modes:** Full **JD-Match Mode** (when a job description is pasted) and **CV-Only Audit Mode** (when no job description is provided).
- **Local-First Privacy:** Uploaded PDFs are written to a temporary file during parsing and immediately deleted in a `finally` block. Personal PDFs inside `data/` are excluded via `.gitignore`.

---

## Architecture

```text
  PDF Upload + Optional Job Description
                   │
                   ▼
        ┌─────────────────────┐
        │   Flask (server.py) │   POST /analyze  (max 10 MB)
        └──────────┬──────────┘
                   ▼
     ┌────────────────────────────┐
     │ 1. app/parser.py           │   Text blocks, page count, images, scanned flag
     └─────────────┬──────────────┘
                   ▼
     ┌────────────────────────────┐
     │ 2. app/sections.py         │   Normalize headings & report missing essentials
     └─────────────┬──────────────┘
                   ▼
     ┌────────────────────────────┐
     │ 3. app/keywords.py         │   129-skill taxonomy + alias & section weighting
     ├────────────────────────────┤
     │ 4. app/matcher.py          │   Sublinear TF cosine (1–2 grams) + term recall
     ├────────────────────────────┤
     │ 5. app/rules.py            │   Action verbs, XYZ metrics, layout & proofreading
     └─────────────┬──────────────┘
                   ▼
     ┌────────────────────────────┐
     │ 6. app/scorer.py           │   Weighted score, verdict & prioritized edits
     └─────────────┬──────────────┘
                   ▼
       JSON Report → Minimal UI
       (templates/index.html)
```

---

## Scoring Methodology

### JD-Match Mode (PDF + Job Description)

| Dimension | Weight | What It Evaluates |
| :--- | :---: | :--- |
| **Keyword & Skill Match** | `35%` | Matched vs. missing JD skills from the 129-skill taxonomy (section-weighted: `1.0` in Experience/Projects/Summary or fallback, `0.85` elsewhere) |
| **Context & JD Match** | `25%` | `0.60 × term_recall + 0.40 × min(1.0, raw_cosine / 0.38)` using sublinear TF (`1 + log(tf)`) over unigrams and bigrams *(no IDF corpus yet — UI label currently reads `TF-IDF`)* |
| **Impact & XYZ Bullets** | `20%` | Strong action verbs (`35%`), measurable metrics (`45%`), concise length `≤ 38 words` (`20%`), minus passive-phrase penalties (falls back to `25%` if no bullets are detected) |
| **Parsing & Section Structure** | `20%` | Starts at `100` with deductions for scanned PDFs (`-55`), missing essential sections, excess images (`2–4`: `-6`, `5+`: `-12`), density (`<200`: `-15`, `1051–1350`: `-5`, `>1350`: `-12`), and missing contact links |

### CV-Only Mode (PDF Only)

When no job description is provided, SIGNALCV shifts weights to audit resume quality directly: **Impact & XYZ Bullets (`50%`)**, **Parsing & Section Structure (`35%`)**, and **Skill Coverage (`15%`)**.

### Verdict Thresholds

| Score Range | Verdict |
| :---: | :--- |
| `80% – 100%` | `STRONG MATCH` |
| `60% – 79%` | `GOOD MATCH` |
| `40% – 59%` | `MODERATE MATCH` |
| `0% – 39%` | `LOW MATCH` |
| No JD | `CV AUDIT ONLY` |

---

## Project Structure

```text
ats-cv-reviewer/
├── app/
│   ├── __init__.py
│   ├── parser.py            # Block-level PDF extraction & scanned detection
│   ├── sections.py          # Heading normalization & section splitting
│   ├── keywords.py          # Font-quirk normalization & alias-aware skill matcher
│   ├── rules.py             # Harvard verb, XYZ metric, layout & typo auditing
│   ├── matcher.py           # Sublinear TF cosine similarity & term recall
│   └── scorer.py            # Hybrid scoring engine & recommendation builder
├── data/
│   ├── sample_jd.txt        # Optional sample job description placeholder
│   └── skills_taxonomy.json # 129 canonical tech, data & AI skills with aliases
├── docs/
│   ├── workspace.png        # Screenshot: upload & job description view
│   ├── report-score.png     # Screenshot: score breakdown & skill matching
│   └── report-audit.png     # Screenshot: prioritized edits & parsing audit
├── templates/
│   └── index.html           # Minimal off-white UI (Inter & JetBrains Mono)
├── main.py                  # CLI test runner for parser & sections
├── server.py                # Flask app serving UI & POST /analyze
├── requirements.txt         # pymupdf, flask
└── .gitignore               # Excludes .venv, __pycache__, .env, and data/*.pdf|*.docx
```

---

## Quick Start

### Prerequisites

- **Python 3.10+**
- `pip`

### 1. Clone the repository

```bash
git clone [https://github.com/I7xiiq/ats-cv-reviewer.git](https://github.com/I7xiiq/ats-cv-reviewer.git)
cd ats-cv-reviewer
```

### 2. Create and activate a virtual environment

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 4. Run the web app

```bash
python server.py
```

Open **[http://127.0.0.1:5000](http://127.0.0.1:5000)** in your browser, drag & drop a PDF resume, optionally paste a job description (or click one of the built-in presets), and click **Run ATS Analysis**.

### Optional: CLI Parser Check

Place a test PDF at `data/sample_cv.pdf` *(ignored by Git)* and run:

```bash
python main.py
```

---

## API Reference

### `POST /analyze`

Accepts `multipart/form-data`:

| Field | Type | Required | Notes |
| :--- | :--- | :---: | :--- |
| `cv` | File (`.pdf`) | Yes | Max upload size: `10 MB` |
| `jd` | String | No | Target job description text |

**Example Request:**
```bash
curl -X POST [http://127.0.0.1:5000/analyze](http://127.0.0.1:5000/analyze) \
  -F "cv=@path/to/resume.pdf" \
  -F "jd=Data Platform & MLOps Engineer..."
```

**Sample Response (from the demo run shown above, truncated):**
```json
{
  "filename": "Sample ATS Resume - Karim Hassan.pdf",
  "page_count": 1,
  "image_count": 0,
  "is_scanned": false,
  "cv_word_count": 364,
  "jd_word_count": 92,
  "found_sections": ["summary", "skills", "experience", "projects", "education"],
  "missing_sections": [],
  "review": {
    "mode": "jd_match",
    "overall_score": 50,
    "verdict": "MODERATE MATCH",
    "breakdown": [
      { "label": "Keyword & Skill Match", "weight": "35%", "score": 45 },
      { "label": "Context & JD Match (TF-IDF)", "weight": "25%", "score": 38 },
      { "label": "Impact & XYZ Bullets", "weight": "20%", "score": 25 },
      { "label": "Parsing & Section Structure", "weight": "20%", "score": 100 }
    ],
    "keywords": {
      "matched": ["AWS", "CI/CD", "Docker", "ETL", "Git", "MLflow", "Machine Learning", "PostgreSQL", "Python", "SQL"],
      "missing": ["Apache Airflow", "Apache Kafka", "GCP", "Grafana", "Helm", "Kubernetes", "MLOps", "OpenTelemetry", "Prometheus", "Snowflake", "Terraform", "dbt"],
      "jd_skill_count": 22
    }
  }
}
```

---

## Privacy & Security

- Uploaded PDFs are **never stored** permanently — Flask writes uploads to a temporary file (`tempfile.NamedTemporaryFile`), parses it in-process, and removes it inside a `finally` block.
- `.gitignore` excludes `data/*.pdf`, `data/*.docx`, `.env`, `.venv/`, and Python cache files to prevent accidental commits of personal resumes or secrets.
- Upload size is capped at `10 MB` (`MAX_CONTENT_LENGTH`) and restricted to `.pdf` extensions.

---

## Known Limitations

- **Multi-column PDFs & custom icons:** Complex Canva or two-column designs with embedded vector icons can occasionally merge unrelated lines or obscure section headings during extraction.
- **Bullet symbol extraction edge cases:** PDFs whose list bullets render through non-standard glyph/HTML styling can miss bullet regex detection in `app/rules.py`, falling back to the `25%` impact baseline (visible in the demo run above).
- **Lexical similarity & label accuracy:** Context scoring currently computes **sublinear TF cosine similarity** blended with term recall (no IDF corpus or dense embeddings yet), although the UI breakdown label still displays `(TF-IDF)`.
- **Heuristic scoring weights:** Scoring weights (`35 / 25 / 20 / 20`) and thresholds have not yet been calibrated against a labeled multi-resume benchmark.
- **English PDFs only:** No `.docx` parsing, OCR for scanned PDFs, or Arabic resume support yet.

---

## Roadmap

- [ ] **Fix UI Label & Bullet Detection:** Rename `(TF-IDF)` to `Sublinear TF Cosine` and widen bullet extraction patterns for HTML/LaTeX-exported PDFs.
- [ ] **Tighten Matching & Upload Validation:** Add `%PDF-` magic-byte checks, exception logging, stemming, and stricter short-alias matching (`js`, `ts`, `dl`, `ml`, `py`).
- [ ] **Split UI Headlines:** Display **JD Fit** and **CV Quality** side-by-side above the overall score for clearer diagnostics.
- [ ] **Dense Semantic Matching:** Add optional `sentence-transformers` embeddings for deeper conceptual alignment between bullets and job descriptions.
- [ ] **Automated Test Suite & Calibration:** Add `pytest` fixtures (single-column, multi-column, scanned, font-quirky PDFs) and calibrate weights across 20–30 sample resumes.
- [ ] **DOCX & OCR Support:** Extend `app/parser.py` to parse `.docx` resumes and optionally OCR scanned PDFs.
- [ ] **Production Deployment:** Pin dependency versions, add `gunicorn`, and ship a multi-stage `Dockerfile`.

---

## Author

**Ahmed Magd** (`BY | AHMED MAGD`)  
Artificial Intelligence Student, Faculty of Artificial Intelligence — Kafrelsheikh University  
GitHub: [@I7xiiq](https://github.com/I7xiiq)

---

## License

MIT License — feel free to fork, study, and build on this project. *(Add a `LICENSE` file if distributing publicly.)*

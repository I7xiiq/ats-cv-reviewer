<div align="center">

# SIGNALCV

**Local-first, explainable ATS resume reviewer for tech, data, and AI roles.**

Upload a PDF resume, paste a job description, and get a transparent score, the exact skills you're missing, and a prioritized edit checklist, all on your own machine.

![Python](https://img.shields.io/badge/Python-3.10%2B-0b0b0b?style=flat-square&logo=python&logoColor=f4f1ea)
![Flask](https://img.shields.io/badge/Flask-3.1-0b0b0b?style=flat-square&logo=flask&logoColor=f4f1ea)
![PyMuPDF](https://img.shields.io/badge/PyMuPDF-PDF%20Engine-0b0b0b?style=flat-square)
![Skills](https://img.shields.io/badge/Skills%20Taxonomy-129%20Tech%20%26%20AI-0b0b0b?style=flat-square)
![Privacy](https://img.shields.io/badge/Privacy-Local--First-0b0b0b?style=flat-square)
![License](https://img.shields.io/badge/License-MIT-0b0b0b?style=flat-square)

[Demo](#demo) · [Features](#key-features) · [How it works](#how-it-works) · [Scoring](#scoring-methodology) · [Quick Start](#quick-start) · [API](#api-reference) · [Limitations](#known-limitations) · [Roadmap](#roadmap)

</div>

---

## Why SIGNALCV?

Most online "ATS checkers" are black boxes: they upload your resume to a server, return a number, and never explain it. SIGNALCV takes the opposite approach:

- **Private:** your resume never leaves your computer. No external APIs, no stored files.
- **Explainable:** every point of the score traces back to a rule, a weight, or a matched skill you can see.
- **Actionable:** instead of just "62%", you get the specific skills to add, the weak bullets to rewrite, and the parsing problems to fix.
- **Built for tech resumes:** a 129-skill taxonomy covering software, data, and AI/ML, with alias handling (`k8s` = `Kubernetes`, `sklearn` = `scikit-learn`).

> **Note:** SIGNALCV is a heuristic *resume readiness* tool. Real ATS platforms (Workday, Greenhouse, Lever...) don't publish a universal scoring formula, so treat the score as guidance for improving your resume, not as a prediction of any specific employer's system.

---

## Demo

Demo run using a synthetic sample resume (`Sample ATS Resume - Karim Hassan.pdf`: 1 page, 364 words, 0 images) scored against a 92-word *Data Platform & MLOps Engineer* job description. Result: **50%, Moderate Match**.

### 1. Workspace: resume upload and job description

Drag and drop a PDF, paste a job description (or pick a built-in sample: *AI / ML Intern*, *Data Analyst*, *Python Backend*), and run the analysis.

![SIGNALCV workspace with PDF upload and job description input](docs/workspace.png)

### 2. Score breakdown and skill gap analysis

The overall score is split into four weighted dimensions, followed by the skills the job asks for that your resume is missing (12 of 22 here) and the ones it already covers.

![SIGNALCV score report showing 50% moderate match with matched and missing skills](docs/report-score.png)

### 3. Prioritized edits and parsing audit

Edits are ranked `HIGH` / `MEDIUM` / `LOW`, and a parsing audit shows what the parser actually saw: scanned or not, sections found, missing essentials, and the raw extracted text.

![SIGNALCV action plan with prioritized edits and section audit](docs/report-audit.png)

---

## Key Features

- **Block-level PDF parsing (PyMuPDF):** extracts text blocks in visual reading order, counts embedded images, and flags scanned or image-only PDFs that ATS parsers typically drop.
- **Multi-column detection:** identifies two-column layouts (sidebar designs) and reorders blocks column by column so sections don't get interleaved. The report exposes an `is_multi_column` flag.
- **Resilient section segmentation:** normalizes unicode ligatures, spaced-out headings, and trailing dates/delimiters to detect `summary`, `education`, `experience`, `projects`, `skills`, `certifications`, and `activities`.
- **Alias-aware skill matching (129 canonical skills):** recognizes equivalents such as `NLP` ↔ `Natural Language Processing`, `RAG` ↔ `Retrieval-Augmented Generation`, `k8s` ↔ `Kubernetes`. Short or ambiguous tokens (`C`, `R`, `Go`, `JS`, `TS`, `ML`, `DL`, `BI`) use strict case-sensitive patterns to avoid false positives.
- **PDF font-glitch repair:** fixes common extraction errors like `Al` → `AI` and `GPT-40` → `GPT-4o` before matching.
- **Context similarity engine:** sublinear TF cosine similarity over stemmed unigrams and bigrams, blended with JD term recall, to measure alignment beyond exact skill tags.
- **Harvard and Google XYZ bullet auditor:** checks action verbs, measurable metrics (`%`, `$`, multipliers, counts, latency), bullet length, passive phrases, repeated words, and contact links.
- **Prioritized action plan:** categorized edits with the weakest bullets flagged for rewriting.
- **Two modes:** *JD-Match* (resume + job description) and *CV-Only Audit* (resume alone).
- **Safe upload handling:** `%PDF-` magic-byte validation, empty/corrupted/password-protected PDF detection, 10 MB cap, and structured error logging.

---

## How it works

```text
  PDF Upload + Optional Job Description
                   │
                   ▼
        ┌─────────────────────┐
        │   Flask (server.py) │   POST /analyze  (max 10 MB, %PDF- check)
        └──────────┬──────────┘
                   ▼
     ┌────────────────────────────┐
     │ 1. app/parser.py           │   Blocks, column ordering, images, scanned flag
     └─────────────┬──────────────┘
                   ▼
     ┌────────────────────────────┐
     │ 2. app/sections.py         │   Normalize headings, report missing essentials
     └─────────────┬──────────────┘
                   ▼
     ┌────────────────────────────┐
     │ 3. app/keywords.py         │   129-skill taxonomy, aliases, section weighting
     ├────────────────────────────┤
     │ 4. app/matcher.py          │   Stemmed sublinear TF cosine + term recall
     ├────────────────────────────┤
     │ 5. app/rules.py            │   Action verbs, XYZ metrics, layout, proofreading
     └─────────────┬──────────────┘
                   ▼
     ┌────────────────────────────┐
     │ 6. app/scorer.py           │   Weighted score, verdict, prioritized edits
     └─────────────┬──────────────┘
                   ▼
       JSON report → minimal web UI
       (templates/index.html)
```

---

## Scoring Methodology

### JD-Match mode (PDF + job description)

| Dimension | Weight | What it evaluates |
| :--- | :---: | :--- |
| **Keyword & Skill Match** | `35%` | Matched vs. missing JD skills from the taxonomy. Skills found in Experience / Projects / Summary count `1.0`; elsewhere `0.85`. |
| **Context & JD Match** | `25%` | `0.60 × term_recall + 0.40 × min(1, raw_cosine / 0.38)`, using sublinear TF (`1 + log(tf)`) over stemmed unigrams and bigrams. |
| **Impact & XYZ Bullets** | `20%` | Strong action verbs (`35%`), measurable metrics (`45%`), concise length ≤ 38 words (`20%`), minus passive-phrase penalties. Falls back to `25` if no bullets are detected. |
| **Parsing & Section Structure** | `20%` | Starts at `100`, with deductions for scanned PDFs (`-55`), missing essential sections, many images, excessive length, and missing contact links. |

### CV-Only mode (PDF only)

Without a job description, weights shift to resume quality directly: **Impact & XYZ Bullets** `50%`, **Parsing & Section Structure** `35%`, **Skill Coverage** `15%`.

### Verdicts

| Score | Verdict |
| :---: | :--- |
| `80–100` | `STRONG MATCH` |
| `60–79` | `GOOD MATCH` |
| `40–59` | `MODERATE MATCH` |
| `0–39` | `LOW MATCH` |
| no JD | `CV AUDIT ONLY` |

### Worked example (from the demo above)

```text
Keyword & Skill Match   45 × 0.35 = 15.75
Context & JD Match      38 × 0.25 =  9.50
Impact & XYZ Bullets    25 × 0.20 =  5.00
Parsing & Structure    100 × 0.20 = 20.00
                                   ─────
Overall                             50.25 → 50%  (MODERATE MATCH)
```

> The weights and thresholds are heuristic defaults and have **not** yet been calibrated against a labeled benchmark of resumes. They are defined as named constants in the code so they're easy to tune.

---

## Project Structure

```text
ats-cv-reviewer/
├── app/
│   ├── __init__.py
│   ├── parser.py            # PDF extraction, validation, column ordering, scanned detection
│   ├── sections.py          # Heading normalization and section splitting
│   ├── keywords.py          # Font-quirk repair and alias-aware skill matching
│   ├── rules.py             # Action verbs, XYZ metrics, layout and typo auditing
│   ├── matcher.py           # Stemming, sublinear TF cosine, term recall
│   └── scorer.py            # Scoring engine and recommendation builder
├── data/
│   ├── sample_jd.txt        # Sample job description
│   └── skills_taxonomy.json # 129 canonical tech, data and AI skills with aliases
├── docs/
│   ├── workspace.png
│   ├── report-score.png
│   └── report-audit.png
├── templates/
│   └── index.html           # Minimal off-white UI (Inter + JetBrains Mono)
├── main.py                  # CLI check for parser and sections
├── server.py                # Flask app: UI + POST /analyze
├── requirements.txt         # pymupdf, flask (pinned)
└── .gitignore               # .venv, __pycache__, .env, data/*.pdf, data/*.docx
```

---

## Quick Start

**Prerequisites:** Python 3.10+ and `pip`.

### 1. Clone

```bash
git clone https://github.com/I7xiiq/ats-cv-reviewer.git
cd ats-cv-reviewer
```

### 2. Create a virtual environment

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

### 4. Run

```bash
python server.py
```

Open **http://127.0.0.1:5000**, drop in a PDF resume, optionally paste a job description, and click **Run ATS Analysis**.

To enable Flask's debug mode during development:

```bash
# Windows (PowerShell)
$env:FLASK_DEBUG="1"; python server.py

# macOS / Linux
FLASK_DEBUG=1 python server.py
```

### Optional: CLI parser check

Put a test PDF at `data/sample_cv.pdf` (ignored by Git) and run:

```bash
python main.py
```

---

## API Reference

### `POST /analyze`

Accepts `multipart/form-data`:

| Field | Type | Required | Notes |
| :--- | :--- | :---: | :--- |
| `cv` | File (`.pdf`) | Yes | Max `10 MB`; content must start with `%PDF-` |
| `jd` | String | No | Target job description text |

**Example request:**

```bash
curl -X POST http://127.0.0.1:5000/analyze \
  -F "cv=@path/to/resume.pdf" \
  -F "jd=Data Platform & MLOps Engineer..."
```

**Example response (from the demo run, truncated):**

```json
{
  "filename": "Sample ATS Resume - Karim Hassan.pdf",
  "page_count": 1,
  "image_count": 0,
  "is_scanned": false,
  "is_multi_column": false,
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

**Errors:** `400` for missing/empty/invalid/corrupted/password-protected PDFs (with a specific message), `413` above 10 MB, `500` for unexpected server errors (logged server-side).

---

## Privacy & Security

- Uploaded PDFs are written to a temporary file, parsed in-process, and deleted in a `finally` block. Nothing is stored permanently.
- No resume text is sent to any external service. The only external requests the UI makes are Google Fonts for typography.
- `.gitignore` excludes `data/*.pdf`, `data/*.docx`, `.env`, and `.venv/` to prevent accidentally committing personal resumes or secrets.
- Uploads are capped at `10 MB` and validated by extension **and** `%PDF-` file signature.
- Debug mode is off by default and only enabled with `FLASK_DEBUG=1`. The server binds to `127.0.0.1` only.

---

## Known Limitations

- **Bullet detection on some exports:** PDFs whose list bullets use non-standard glyphs (HTML or LaTeX exports, some Canva designs) can miss bullet detection, which drops the Impact score to its `25` baseline. This is visible in the demo run above, where the Impact score is low and the report asks for "structured bullet points" even though the resume has them.
- **Complex layouts:** the column detector targets common two-column resumes. Highly decorative layouts, text boxes, or many vector icons can still merge unrelated lines.
- **Label accuracy:** the context score is sublinear TF cosine plus term recall, with no IDF corpus and no embeddings, yet the UI label still reads `TF-IDF`. A rename is on the roadmap.
- **Uncalibrated weights:** the `35 / 25 / 20 / 20` split and the verdict thresholds haven't been validated against a labeled set of resumes.
- **Coverage:** English PDFs only. No `.docx`, no OCR for scanned PDFs (they're flagged, not read), and no Arabic resume support yet.
- **Not a real ATS:** see the note at the top. The score is a heuristic.

---

## Roadmap

- [ ] Rename the `(TF-IDF)` label to `Sublinear TF Cosine` (or add a real IDF corpus).
- [ ] Widen bullet detection for HTML/LaTeX-exported PDFs so the Impact score stops under-reporting.
- [ ] Automated tests with `pytest` fixtures: single-column, multi-column, scanned, and font-quirky PDFs.
- [ ] Calibrate weights and thresholds on 20-30 sample resumes.
- [ ] Show **JD Fit** and **CV Quality** side by side above the overall score.
- [ ] Optional semantic matching with `sentence-transformers` embeddings.
- [ ] `.docx` parsing and optional OCR for scanned PDFs.
- [ ] Arabic resume support.
- [ ] Production deployment: `gunicorn` and a multi-stage `Dockerfile`.

---

## Author

**Ahmed Magd**
Artificial Intelligence student, Faculty of Artificial Intelligence, Kafrelsheikh University
GitHub: [@I7xiiq](https://github.com/I7xiiq)

---

## License

MIT. Add a `LICENSE` file to the repository root so the license is enforceable.

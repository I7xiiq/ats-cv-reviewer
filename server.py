import logging
import os
import shutil
import tempfile
from pathlib import Path

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import RequestEntityTooLarge

from app.parser import PDF_MAGIC, InvalidPDFError, extract_text_from_pdf
from app.scorer import run_ats_review
from app.sections import get_section_status, split_into_sections

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024


@app.errorhandler(RequestEntityTooLarge)
def handle_file_too_large(_error):
    return jsonify({"error": "File exceeds the 10 MB limit."}), 413


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/analyze", methods=["POST"])
def analyze():
    uploaded = request.files.get("cv")
    jd_text = request.form.get("jd", "").strip()

    if not uploaded or not uploaded.filename:
        return jsonify({"error": "No PDF file provided."}), 400

    if not uploaded.filename.lower().endswith(".pdf"):
        return jsonify({"error": "Only PDF files are supported."}), 400

    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            temp_path = tmp.name
            first_bytes = uploaded.stream.read(len(PDF_MAGIC))
            if not first_bytes:
                return jsonify({"error": "Uploaded file is empty."}), 400
            if first_bytes != PDF_MAGIC:
                return jsonify({"error": "Invalid PDF file: file content does not start with %PDF-."}), 400
            tmp.write(first_bytes)
            shutil.copyfileobj(uploaded.stream, tmp)

        parsed = extract_text_from_pdf(temp_path)
        sections = split_into_sections(parsed["text"])
        status = get_section_status(sections)
        review = run_ats_review(parsed, sections, status, jd_text)

        section_previews = {
            name: {
                "chars": len(content),
                "preview": content[:300],
            }
            for name, content in sections.items()
        }

        return jsonify({
            "filename": Path(uploaded.filename).name,
            "page_count": parsed["page_count"],
            "image_count": parsed["image_count"],
            "is_scanned": parsed["is_scanned"],
            "is_multi_column": parsed["is_multi_column"],
            "cv_word_count": len(parsed["text"].split()),
            "jd_word_count": len(jd_text.split()),
            "found_sections": status["found"],
            "missing_sections": status["missing"],
            "sections": section_previews,
            "raw_text_preview": parsed["text"][:600],
            "review": review,
        })
    except InvalidPDFError as exc:
        app.logger.warning("Rejected invalid PDF (%s): %s", uploaded.filename, exc)
        return jsonify({"error": str(exc)}), 400
    except Exception:
        app.logger.exception("Unexpected error during /analyze")
        return jsonify({"error": "Internal server error while analyzing the resume."}), 500
    finally:
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                app.logger.warning("Could not delete temp file: %s", temp_path)


if __name__ == "__main__":
    debug_mode = os.getenv("FLASK_DEBUG", "0") == "1"
    app.run(host="127.0.0.1", port=5000, debug=debug_mode)
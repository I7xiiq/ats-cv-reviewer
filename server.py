import os
import tempfile
from pathlib import Path

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import RequestEntityTooLarge

from app.parser import extract_text_from_pdf
from app.scorer import run_ats_review
from app.sections import get_section_status, split_into_sections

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
        uploaded.save(temp_path)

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
            "cv_word_count": len(parsed["text"].split()),
            "jd_word_count": len(jd_text.split()),
            "found_sections": status["found"],
            "missing_sections": status["missing"],
            "sections": section_previews,
            "raw_text_preview": parsed["text"][:600],
            "review": review,
        })
    except Exception:
        return jsonify({"error": "Could not read this PDF. Check if it is corrupted or password-protected."}), 400
    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
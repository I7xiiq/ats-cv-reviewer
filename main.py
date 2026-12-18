import sys

from app.parser import InvalidPDFError, extract_text_from_pdf
from app.sections import get_section_status, split_into_sections


def main() -> int:
    pdf_path = sys.argv[1] if len(sys.argv) > 1 else "data/sample_cv.pdf"

    try:
        result = extract_text_from_pdf(pdf_path)
    except FileNotFoundError:
        print(f"File not found: {pdf_path}")
        print("Place a PDF at data/sample_cv.pdf (ignored by Git) or pass a path:")
        print("  python main.py path/to/resume.pdf")
        return 1
    except InvalidPDFError as exc:
        print(f"Invalid PDF: {exc}")
        return 1

    print("Pages:", result["page_count"])
    print("Images:", result["image_count"])
    print("Is scanned:", result["is_scanned"])
    print("Multi-column:", result["is_multi_column"])
    print("-" * 40)

    sections = split_into_sections(result["text"])
    status = get_section_status(sections)

    print("Found sections:", status["found"])
    print("Missing essential:", status["missing"])
    print("-" * 40)

    for name, content in sections.items():
        print(f"[{name.upper()}] ({len(content)} chars)")
        print(content[:250])
        print("-" * 40)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
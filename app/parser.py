import pymupdf


def extract_text_from_pdf(pdf_path: str) -> dict:
    doc = pymupdf.open(pdf_path)
    pages_text = []
    image_count = 0

    try:
        for page in doc:
            image_count += len(page.get_images())
            blocks = page.get_text("blocks")
            text_blocks = [b for b in blocks if b[6] == 0 and b[4].strip()]
            text_blocks.sort(key=lambda b: (round(b[1] / 10) * 10, b[0]))
            page_content = "\n".join(b[4].strip() for b in text_blocks)
            pages_text.append(page_content)
    finally:
        doc.close()

    full_text = "\n\n".join(pages_text).strip()

    return {
        "text": full_text,
        "page_count": len(pages_text),
        "image_count": image_count,
        "is_scanned": len(full_text) < 100,
    }
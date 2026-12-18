import os

import pymupdf

PDF_MAGIC = b"%PDF-"
SCANNED_CHAR_THRESHOLD = 100
MIN_COLUMN_OVERLAP_PT = 120.0
COLUMN_SPLIT_RATIOS = (0.34, 0.38, 0.42, 0.46, 0.50)
COLUMN_SEAM_TOLERANCE_PT = 8.0
MIN_LEFT_WORDS = 15
MIN_RIGHT_WORDS = 25
MIN_RIGHT_LONG_BLOCK_WORDS = 6
BLOCK_LINE_BUCKET_PT = 10


class InvalidPDFError(ValueError):
    """Raised when an input file is not a valid, readable PDF document."""


def _order_page_blocks(text_blocks: list, page_width: float) -> tuple[list, bool]:
    default_sorted = sorted(
        text_blocks,
        key=lambda b: (round(b[1] / BLOCK_LINE_BUCKET_PT) * BLOCK_LINE_BUCKET_PT, b[0]),
    )
    if len(text_blocks) < 4 or page_width <= 0:
        return default_sorted, False

    for ratio in COLUMN_SPLIT_RATIOS:
        split_x = page_width * ratio
        left, right, crossing = [], [], []

        for block in text_blocks:
            x0, x1 = block[0], block[2]
            if x1 <= split_x + COLUMN_SEAM_TOLERANCE_PT:
                left.append(block)
            elif x0 >= split_x - COLUMN_SEAM_TOLERANCE_PT:
                right.append(block)
            else:
                crossing.append(block)

        if len(left) < 2 or len(right) < 2:
            continue

        left_words = sum(len(b[4].split()) for b in left)
        right_words = sum(len(b[4].split()) for b in right)
        right_long_blocks = sum(1 for b in right if len(b[4].split()) >= MIN_RIGHT_LONG_BLOCK_WORDS)
        if left_words < MIN_LEFT_WORDS or right_words < MIN_RIGHT_WORDS or right_long_blocks == 0:
            continue

        col_top = max(min(b[1] for b in left), min(b[1] for b in right))
        col_bottom = min(max(b[3] for b in left), max(b[3] for b in right))
        if col_bottom - col_top < MIN_COLUMN_OVERLAP_PT:
            continue

        body_crossing = [
            b for b in crossing if b[3] > col_top + 10 and b[1] < col_bottom - 10
        ]
        if body_crossing:
            continue

        headers = sorted([b for b in crossing if b[3] <= col_top + 10], key=lambda b: (b[1], b[0]))
        footers = sorted([b for b in crossing if b[1] >= col_bottom - 10], key=lambda b: (b[1], b[0]))
        left_sorted = sorted(left, key=lambda b: (b[1], b[0]))
        right_sorted = sorted(right, key=lambda b: (b[1], b[0]))
        return headers + left_sorted + right_sorted + footers, True

    return default_sorted, False


def extract_text_from_pdf(pdf_path: str) -> dict:
    if not os.path.isfile(pdf_path):
        raise FileNotFoundError(f"PDF file not found: {pdf_path}")

    if os.path.getsize(pdf_path) == 0:
        raise InvalidPDFError("The PDF file is empty.")

    with open(pdf_path, "rb") as f:
        header = f.read(len(PDF_MAGIC))
    if header != PDF_MAGIC:
        raise InvalidPDFError("Invalid file format: missing PDF header (%PDF-).")

    file_data_error = getattr(pymupdf, "FileDataError", RuntimeError)
    doc = None
    pages_text = []
    image_count = 0
    is_multi_column = False

    try:
        try:
            doc = pymupdf.open(pdf_path)
        except (file_data_error, RuntimeError, ValueError) as exc:
            raise InvalidPDFError("Corrupted or unreadable PDF file.") from exc

        if doc.needs_pass:
            raise InvalidPDFError("This PDF is password-protected. Remove the password and try again.")

        if doc.page_count == 0:
            raise InvalidPDFError("This PDF contains no pages.")

        for page in doc:
            try:
                image_count += len(page.get_images())
                blocks = page.get_text("blocks")
            except (file_data_error, RuntimeError, ValueError) as exc:
                raise InvalidPDFError("This PDF contains corrupted page data.") from exc

            text_blocks = [b for b in blocks if len(b) >= 7 and b[6] == 0 and b[4].strip()]
            ordered_blocks, page_is_multi = _order_page_blocks(text_blocks, float(page.rect.width))
            if page_is_multi:
                is_multi_column = True

            pages_text.append("\n".join(b[4].strip() for b in ordered_blocks))
    finally:
        if doc is not None:
            doc.close()

    full_text = "\n\n".join(pages_text).strip()
    if not full_text and image_count == 0:
        raise InvalidPDFError("This PDF contains no extractable text or images.")

    return {
        "text": full_text,
        "page_count": len(pages_text),
        "image_count": image_count,
        "is_scanned": len(full_text) < SCANNED_CHAR_THRESHOLD,
        "is_multi_column": is_multi_column,
    }
from app.parser import extract_text_from_pdf

result = extract_text_from_pdf("data/sample_cv.pdf")

print("Pages:", result["page_count"])
print("Images:", result["image_count"])
print("Is scanned:", result["is_scanned"])
print("-" * 40)
print(result["text"][:1500])
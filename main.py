from app.parser import extract_text_from_pdf
from app.sections import get_section_status, split_into_sections

result = extract_text_from_pdf("data/sample_cv.pdf")

print("Pages:", result["page_count"])
print("Images:", result["image_count"])
print("Is scanned:", result["is_scanned"])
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
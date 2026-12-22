"""Extract text page-by-page from PDF files, with optional OCR fallback."""
import fitz


def extract_pdf_pages(file_bytes: bytes, use_ocr: bool = False) -> list[dict]:
    pages = []
    doc = fitz.open(stream=file_bytes, filetype="pdf")
    for index, page in enumerate(doc, start=1):
        text = page.get_text("text").strip()
        if use_ocr and len(text) < 30:
            try:
                import pytesseract
                from PIL import Image
                import io
                pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
                image = Image.open(io.BytesIO(pix.tobytes("png")))
                text = pytesseract.image_to_string(image).strip()
            except Exception as exc:
                text = text + f"\n[OCR unavailable: {exc}]"
        pages.append({"page": index, "text": text})
    return pages

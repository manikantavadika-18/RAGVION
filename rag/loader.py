import io
import os
import re

from docx import Document
from google import genai
from google.genai import types
from pypdf import PdfReader


def load_txt(file_bytes):
    return [{"text": file_bytes.decode("utf-8", errors="ignore"), "page": None}]


def load_docx(file_bytes):
    doc = Document(io.BytesIO(file_bytes))
    text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    return [{"text": text, "page": None}]


def _ocr_pdf_with_gemini(file_bytes):
    """OCR a scanned PDF using Gemini (replaces PyMuPDF + Tesseract)."""
    # Reads GEMINI_API_KEY / GOOGLE_API_KEY from the environment.
    # If your key lives in config.py, use genai.Client(api_key=YOUR_KEY).
    client = genai.Client()

    prompt = (
        "Extract all text from this PDF. Put the marker line "
        "'=====PAGE N=====' (N = page number, starting at 1) before the text "
        "of each page. Return only the extracted text and markers."
    )
    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=[
            types.Part.from_bytes(data=file_bytes, mime_type="application/pdf"),
            prompt,
        ],
    )
    raw = response.text or ""

    # Split on the page markers: ["", "1", text1, "2", text2, ...]
    parts = re.split(r"=====PAGE\s+(\d+)=====", raw)
    pages = []
    for i in range(1, len(parts) - 1, 2):
        pages.append({"text": parts[i + 1].strip(), "page": int(parts[i])})

    # If the model ignored the markers, keep the whole text as one entry.
    if not pages and raw.strip():
        pages = [{"text": raw.strip(), "page": None}]
    return pages


def load_pdf(file_bytes):
    pages = []

    reader = PdfReader(io.BytesIO(file_bytes))
    for number, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        pages.append({"text": text, "page": number})

    if sum(len(p["text"].strip()) for p in pages) > 100:
        return pages

    # OCR fallback for scanned/image-only PDFs.
    return _ocr_pdf_with_gemini(file_bytes)


def load_file(filename, file_bytes):
    ext = os.path.splitext(filename)[1].lower()

    if ext == ".pdf":
        return load_pdf(file_bytes)
    if ext == ".txt":
        return load_txt(file_bytes)
    if ext == ".docx":
        return load_docx(file_bytes)

    raise ValueError("Unsupported file type.")
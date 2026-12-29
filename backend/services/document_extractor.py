from pathlib import Path
from io import BytesIO

from pypdf import PdfReader
from docx import Document


def extract_text(file_name, file_content):
    extension = Path(file_name).suffix.lower()

    if extension == ".pdf":
        reader = PdfReader(BytesIO(file_content))

        text = "\n".join(
            page.extract_text() or ""
            for page in reader.pages
        )

    elif extension == ".docx":
        document = Document(BytesIO(file_content))

        text = "\n".join(
            paragraph.text
            for paragraph in document.paragraphs
        )

    elif extension == ".txt":
        text = file_content.decode(
            "utf-8-sig",
            errors="replace"
        )

    else:
        raise ValueError(
            "Unsupported file type. Upload PDF, DOCX, or TXT."
        )

    text = text.strip()

    if not text:
        raise ValueError(
            "No readable text found in the uploaded document."
        )

    return text
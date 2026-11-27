from io import BytesIO

from docx import Document as DocxDocument
from fastapi import HTTPException, UploadFile, status
from pypdf import PdfReader


async def extract_text(upload: UploadFile, content: bytes) -> str:
    filename = (upload.filename or "").lower()
    if filename.endswith(".md") or filename.endswith(".markdown"):
        text = content.decode("utf-8-sig")
    elif filename.endswith(".pdf"):
        reader = PdfReader(BytesIO(content))
        text = "\n\n".join(page.extract_text() or "" for page in reader.pages)
    elif filename.endswith(".docx"):
        document = DocxDocument(BytesIO(content))
        parts = []
        for paragraph in document.paragraphs:
            if not paragraph.text.strip():
                continue
            style_name = paragraph.style.name.lower() if paragraph.style else ""
            if style_name.startswith("heading"):
                level = "1"
                digits = "".join(character for character in style_name if character.isdigit())
                if digits:
                    level = digits[0]
                parts.append(f"{'#' * min(int(level), 6)} {paragraph.text}")
            else:
                parts.append(paragraph.text)
        for table in document.tables:
            parts.extend("\t".join(cell.text for cell in row.cells) for row in table.rows)
        text = "\n".join(parts)
    else:
        raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                            detail="Supported file types are PDF, DOCX, Markdown (.md).")

    text = text.strip()
    if not text:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                            detail="No text could be extracted from this file.")
    return text

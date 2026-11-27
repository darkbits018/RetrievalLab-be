from dataclasses import dataclass, field
from io import BytesIO

from docx import Document as DocxDocument
from fastapi import HTTPException, UploadFile, status
from pypdf import PdfReader

from app.core.config import settings
from app.schemas.document import PageSpan


@dataclass
class ExtractedDocument:
    text: str
    page_spans: list[PageSpan] = field(default_factory=list)


def _ocr_page(page_image) -> str:
    try:
        from rapidocr import RapidOCR
        import numpy as np
    except ImportError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="OCR dependencies are missing. Install the backend requirements to process scanned PDFs.",
        ) from error
    try:
        if not hasattr(_ocr_page, "engine"):
            _ocr_page.engine = RapidOCR()
        result = _ocr_page.engine(page_image)
    except Exception as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="PDF OCR could not start. Check that the OCR runtime is installed and available.",
        ) from error
    return "\n".join(result.txts or [])


async def extract_document(upload: UploadFile, content: bytes) -> ExtractedDocument:
    filename = (upload.filename or "").lower()
    page_spans: list[PageSpan] = []
    if filename.endswith(".md") or filename.endswith(".markdown"):
        text = content.decode("utf-8-sig")
    elif filename.endswith(".pdf"):
        try:
            reader = PdfReader(BytesIO(content))
        except Exception as error:
            raise HTTPException(status_code=422, detail="The uploaded PDF could not be opened.") from error
        pdf = None
        parts: list[str] = []
        offset = 0
        try:
            for page_number, page in enumerate(reader.pages, start=1):
                page_text = (page.extract_text() or "").strip()
                if len(page_text) < 20 and settings.enable_pdf_ocr:
                    try:
                        import numpy as np
                        import pymupdf

                        if pdf is None:
                            pdf = pymupdf.open(stream=content, filetype="pdf")
                        rendered = pdf[page_number - 1].get_pixmap(dpi=180, alpha=False)
                        image = np.frombuffer(rendered.samples, dtype=np.uint8).reshape(
                            rendered.height, rendered.width, rendered.n
                        )
                        page_text = _ocr_page(image).strip()
                    except ImportError as error:
                        raise HTTPException(status_code=503, detail="PDF OCR dependencies are missing. Install the backend requirements.") from error
                if not page_text:
                    continue
                if parts:
                    parts.append("\n\n")
                    offset += 2
                start = offset
                parts.append(page_text)
                offset += len(page_text)
                page_spans.append(PageSpan(page_number=page_number, start_char=start, end_char=offset))
        except HTTPException:
            raise
        except Exception as error:
            raise HTTPException(status_code=422, detail="The uploaded PDF could not be extracted.") from error
        finally:
            if pdf is not None:
                pdf.close()
        text = "".join(parts)
    elif filename.endswith(".docx"):
        document = DocxDocument(BytesIO(content))
        parts = []
        for paragraph in document.paragraphs:
            if not paragraph.text.strip():
                continue
            style_name = paragraph.style.name.lower() if paragraph.style else ""
            if style_name.startswith("heading"):
                digits = "".join(character for character in style_name if character.isdigit())
                level = min(int(digits[0]), 6) if digits else 1
                parts.append(f"{'#' * level} {paragraph.text}")
            else:
                parts.append(paragraph.text)
        for table in document.tables:
            parts.extend("\t".join(cell.text for cell in row.cells) for row in table.rows)
        text = "\n".join(parts)
    else:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Supported file types are PDF, DOCX, Markdown (.md).",
        )

    text = text.strip()
    if not text:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No text could be extracted from this file.",
        )
    return ExtractedDocument(text=text, page_spans=page_spans)


async def extract_text(upload: UploadFile, content: bytes) -> str:
    """Compatibility helper for callers that only need extracted text."""
    return (await extract_document(upload, content)).text

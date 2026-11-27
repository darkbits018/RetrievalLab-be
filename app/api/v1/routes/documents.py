from fastapi import APIRouter, File, HTTPException, UploadFile, status

from app.core.config import settings
from app.ingestion.extract import extract_document
from app.schemas.document import DocumentDetail, DocumentList
from app.services.documents import document_store

router = APIRouter()
ALLOWED_SUFFIXES = {".pdf", ".docx", ".md", ".markdown"}


@router.post("", response_model=DocumentDetail, status_code=status.HTTP_201_CREATED)
async def upload_document(file: UploadFile = File(...)) -> DocumentDetail:
    filename = file.filename or ""
    suffix = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(status_code=415, detail="Supported file types are PDF, DOCX, Markdown (.md).")
    content = await file.read(settings.max_upload_bytes + 1)
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail="File exceeds the configured upload size limit.")
    extracted = await extract_document(file, content)
    return document_store.create(filename, file.content_type or "", len(content), extracted.text, extracted.page_spans)


@router.get("", response_model=DocumentList)
def list_documents() -> DocumentList:
    return document_store.list()


@router.get("/{document_id}", response_model=DocumentDetail)
def get_document(document_id: str) -> DocumentDetail:
    document = document_store.get(document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    return document

from fastapi import APIRouter, File, HTTPException, Request, UploadFile, status

from app.core.config import settings
from app.ingestion.extract import extract_document
from app.schemas.document import DocumentDetail, DocumentList
from app.services.documents import get_document_store

router = APIRouter()
ALLOWED_SUFFIXES = {".pdf", ".docx", ".md", ".markdown"}


@router.post("", response_model=DocumentDetail, status_code=status.HTTP_201_CREATED)
async def upload_document(request: Request, file: UploadFile = File(...)) -> DocumentDetail:
    filename = file.filename or ""
    suffix = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(status_code=415, detail="Supported file types are PDF, DOCX, Markdown (.md).")
    content = await file.read(settings.max_upload_bytes + 1)
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail="File exceeds the configured upload size limit.")
    extracted = await extract_document(file, content)
    store = get_document_store(request.state.workspace_id)
    return store.create(filename, file.content_type or "", len(content), extracted.text, extracted.page_spans)


@router.get("", response_model=DocumentList)
def list_documents(request: Request) -> DocumentList:
    return get_document_store(request.state.workspace_id).list()


@router.get("/{document_id}", response_model=DocumentDetail)
def get_document(document_id: str, request: Request) -> DocumentDetail:
    document = get_document_store(request.state.workspace_id).get(document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    return document

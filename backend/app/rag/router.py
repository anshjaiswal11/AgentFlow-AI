"""
FastAPI router for RAG (Document Understanding) System.
Allows file uploads (PDF, TXT, MD, CSV), processing status tracking, and semantic search Q&A.
"""
from __future__ import annotations

import os
import shutil
import uuid
from typing import List, Optional

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.auth.models import User
from app.config import settings
from app.database import get_db, AsyncSessionLocal
from app.rag.models import Document, DocumentChunk, DocumentStatus, FileType
from app.rag.schemas import (
    DocumentResponse,
    DocumentListResponse,
    ChunkResponse,
    RAGQueryRequest,
    RAGQueryResponse,
)
from app.rag import service as rag_service

router = APIRouter()


async def _run_process_document_bg(doc_id: uuid.UUID) -> None:
    async with AsyncSessionLocal() as session:
        await rag_service.process_document(session, doc_id)


@router.post("/documents", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    agent_id: Optional[uuid.UUID] = Form(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Upload a document (PDF, TXT, MD, CSV) for RAG processing.
    Extracts text, splits into chunks, and computes semantic embeddings in the background.
    """
    orig_name = file.filename or "unknown"
    ext = orig_name.rsplit(".", 1)[-1].upper() if "." in orig_name else ""

    if ext not in [ft.value for ft in FileType]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file format '{ext}'. Allowed formats: PDF, TXT, MD, CSV.",
        )

    file_type = FileType(ext)
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)

    # Generate secure unique filename
    unique_filename = f"{uuid.uuid4()}_{os.path.basename(orig_name)}"
    dest_path = os.path.join(settings.UPLOAD_DIR, unique_filename)

    file_size = 0
    with open(dest_path, "wb") as buffer:
        while content := await file.read(1024 * 1024):  # 1MB chunks
            file_size += len(content)
            if file_size > settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
                os.remove(dest_path)
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail=f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB}MB.",
                )
            buffer.write(content)

    doc = Document(
        user_id=current_user.id,
        agent_id=agent_id,
        filename=unique_filename,
        original_filename=orig_name,
        file_type=file_type,
        file_size=file_size,
        file_path=dest_path,
        status=DocumentStatus.PENDING,
        chunk_count=0,
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)

    # Enqueue background text extraction, chunking, and vector embedding
    background_tasks.add_task(_run_process_document_bg, doc.id)

    return DocumentResponse.model_validate(doc)


@router.get("/documents", response_model=DocumentListResponse)
async def list_documents(
    agent_id: Optional[uuid.UUID] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List all uploaded documents for the authenticated user."""
    items, total = await rag_service.list_documents(db, current_user.id, agent_id=agent_id, page=page, page_size=page_size)
    return DocumentListResponse(
        items=[DocumentResponse.model_validate(d) for d in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/documents/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get document status and details."""
    doc = await rag_service.get_document(db, current_user.id, document_id)
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    return DocumentResponse.model_validate(doc)


@router.delete("/documents/{document_id}", status_code=status.HTTP_200_OK)
async def delete_document(
    document_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a document and all its embedded chunks."""
    success = await rag_service.delete_document(db, current_user.id, document_id)
    if not success:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")
    return {"message": "Document deleted successfully."}


@router.get("/documents/{document_id}/chunks", response_model=List[ChunkResponse])
async def list_document_chunks(
    document_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Inspect the generated chunks of a processed document."""
    doc = await rag_service.get_document(db, current_user.id, document_id)
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found.")

    res = await db.execute(
        select(DocumentChunk)
        .where(DocumentChunk.document_id == document_id)
        .order_by(DocumentChunk.chunk_index.asc())
    )
    chunks = res.scalars().all()
    return [
        ChunkResponse(
            id=c.id,
            document_id=c.document_id,
            chunk_index=c.chunk_index,
            content=c.content,
            token_count=c.token_count,
            page_number=c.page_number,
            metadata=c.chunk_metadata or {},
        )
        for c in chunks
    ]


@router.post("/query", response_model=RAGQueryResponse)
async def query_documents(
    payload: RAGQueryRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Ask a question across uploaded documents.
    Retrieves the most semantically relevant chunks and generates an answer with source citations.
    """
    result = await rag_service.query_documents(
        db=db,
        user_id=current_user.id,
        query=payload.query,
        document_ids=payload.document_ids,
        limit=payload.limit,
        threshold=payload.threshold,
    )
    return RAGQueryResponse(
        answer=result["answer"],
        sources=result["sources"],
        tokens_used=result["tokens_used"],
    )

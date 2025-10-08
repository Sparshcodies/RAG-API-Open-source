# app/routes/docs_routes.py
from fastapi import APIRouter, Depends, File, UploadFile, BackgroundTasks, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import time
import os

from app.schemas import DocumentOut
from app.models import Document, User
from app.database import get_db
from app.auth import get_current_user
from app.config import settings
from app.vector_store import vector_store
from app.rag_utils import load_text_from_file, prepare_documents_for_upsert

router = APIRouter(prefix="/documents", tags=["documents"])

def save_upload_file_tmp(upload_file: UploadFile, destination: str):
    """Save an uploaded file to a destination path (blocking I/O)."""
    with open(destination, "wb") as buffer:
        content = upload_file.file.read()
        buffer.write(content)
    return destination

@router.post("/upload", response_model=dict)
async def upload_document(file: UploadFile = File(...), current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    fname = f"{int(time.time())}_{file.filename}"
    dest = os.path.join(settings.upload_dir, fname)
    save_upload_file_tmp(file, dest)
    doc = Document(owner_id=current_user.id, filename=file.filename, content_type=file.content_type, storage_path=dest)
    db.add(doc)
    await db.commit()
    await db.refresh(doc)
    return {"document_id": doc.id, "filename": doc.filename, "status": doc.status}

@router.post("/{doc_id}/embed")
async def embed_document(doc_id: int, background_tasks: BackgroundTasks, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    q = await db.execute(select(Document).where(Document.id == doc_id))
    doc = q.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if doc.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not allowed")
    # schedule background embedding task
    background_tasks.add_task(_process_and_embed, doc.id, doc.storage_path)
    doc.status = "processing"
    db.add(doc)
    await db.commit()
    return {"message": "Embedding started in background.", "document_id": doc.id}

async def _process_and_embed(doc_id: int, storage_path: str):
    text = load_text_from_file(storage_path)
    if not text:
        # still create a tiny chunk so the doc is represented
        text = ""

    # prepare items (this performs embedding via sentence-transformers)
    items = prepare_documents_for_upsert(doc_id, text, chunk_size=1000, chunk_overlap=200)

    # upsert into vector store (your in-memory adapter supports upsert_many)
    if items:
        # drop the 'text' key as vector_store expects embedding+metadata; keep preview in metadata
        to_upsert = []
        for it in items:
            meta = it.get("metadata", {})
            # optionally store full text in meta (careful with DB size)
            # meta["full_text"] = it.get("text")
            to_upsert.append({"key": it["key"], "embedding": it["embedding"], "metadata": meta})
        vector_store.upsert_many(to_upsert)

    # update DB document status to 'embedded'
    from app.database import AsyncSessionLocal
    async with AsyncSessionLocal() as session:
        d = await session.get(Document, doc_id)
        if d:
            d.status = "embedded"
            session.add(d)
            await session.commit()

@router.get("/{doc_id}", response_model=DocumentOut)
async def get_document(doc_id: int, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    q = await db.execute(select(Document).where(Document.id == doc_id))
    doc = q.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if doc.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not allowed")
    return doc

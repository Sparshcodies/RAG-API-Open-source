# app/routes/ai_routes.py
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List

from app.schemas import QueryRequest, QueryResponse
from app.auth import get_current_user
from app.models import User
from app.vector_store import vector_store
from app.database import get_db
from app.models import QueryLog
from app.rag_utils import embed_text

router = APIRouter(prefix="/query", tags=["ai"])

@router.post("/", response_model=QueryResponse)
async def query_qa(payload: QueryRequest, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    query_text = payload.query
    top_k = payload.top_k or 5

    if not query_text or not query_text.strip():
        raise HTTPException(status_code=400, detail="Query text is empty")

    # compute embedding for query using sentence-transformers
    q_emb = embed_text(query_text)

    # query the vector store (returns list of {key, score, metadata})
    hits = vector_store.query(q_emb, top_k=top_k)

    # assemble context and sources
    context_pieces: List[str] = []
    sources: List[str] = []
    for h in hits:
        meta = h.get("metadata", {}) or {}
        preview = meta.get("text_preview", "")
        context_pieces.append(preview)
        sources.append(meta.get("doc_id"))

    # basic assembly of context; in production, call LangChain RetrievalQA here
    context = "\n\n".join(context_pieces) if context_pieces else ""

    # ====== LLM / LangChain integration point ======
    # Replace the block below with a LangChain RetrievalQA or direct LLM call.
    # Example (pseudo):
    #   answer = run_langchain_retrieval_llm(query_text, context)
    # For now we return a simple synthesized answer showing retrieved previews.
    if context:
        answer = f"Found {len(context_pieces)} relevant chunks. Context previews:\n\n{context[:2000]}"
    else:
        answer = "No relevant context found for the query."

    # log query
    try:
        qlog = QueryLog(user_id=current_user.id, query_text=query_text, response_text=answer)
        db.add(qlog)
        await db.commit()
    except Exception:
        pass

    # unique sources
    uniq_sources = list({s for s in sources if s is not None})

    return {"answer": answer, "sources": uniq_sources}

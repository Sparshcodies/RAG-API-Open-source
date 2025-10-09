# app/routes/ai_routes.py
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List

from app.schemas import QueryRequest, QueryResponse
from app.auth import get_current_user
from app.models import User, QueryLog
from app.vector_store import vector_store
from app.database import get_db
from app.models import QueryLog
from app.rag_utils import embed_text

from langchain_ollama.llms import OllamaLLM
from langchain.chains import create_retrieval_chain
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS
from langchain.chains.combine_documents import create_stuff_documents_chain
from langchain_core.prompts import ChatPromptTemplate
import os, torch

router = APIRouter(prefix="/query", tags=["ai"])

persist_directory = "faiss_db"
model_name = "all-mpnet-base-v2"
model_kwargs = {"device": "cuda" if torch.cuda.is_available() else "cpu"}
encode_kwargs = {"normalize_embeddings": True}
embeddings = HuggingFaceEmbeddings(model_name=model_name, model_kwargs=model_kwargs, encode_kwargs=encode_kwargs)

try:
    db_faiss = FAISS.load_local(persist_directory, embeddings, allow_dangerous_deserialization=True)
except Exception as e:
    db_faiss = None
    print(f"⚠️ Could not load FAISS DB: {e}")

@router.post("/", response_model=QueryResponse)
async def query_qa(payload: QueryRequest, current_user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    query_text = payload.query.strip()
    if not query_text:
        raise HTTPException(status_code=400, detail="Query text cannot be empty")

    # Create retriever
    retriever = db_faiss.as_retriever(search_type="mmr", search_kwargs={"k": payload.top_k or 5, "lambda_mult": 0.7})

    # Initialize Ollama LLM
    llm = OllamaLLM(model="llama3.2:3b")

    # Create prompt
    prompt = ChatPromptTemplate.from_template("""
You are an intelligent system which provides accurate, long and explanatory answers based on the context.
If the question is not in context then answer "I don't know."
<context>
{context}
</context>
Question: {input}""")

    # Create document and retrieval chain
    document_chain = create_stuff_documents_chain(llm, prompt)
    retrieval_chain = create_retrieval_chain(retriever, document_chain)

    # Get response
    try:
        response = retrieval_chain.invoke({"input": query_text})
        answer = response.get("answer", "I don't know.")
        sources = [doc.metadata.get("source", "") for doc in response.get("context", []) if hasattr(doc, "metadata")]
        sources = [s for s in sources if s] or ["Unknown"]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"RAG processing failed: {e}")

    # Log query
    try:
        log = QueryLog(user_id=current_user.id, query_text=query_text, response_text=answer)
        db.add(log)
        await db.commit()
    except Exception:
        pass

    return {"answer": answer, "sources": sources}
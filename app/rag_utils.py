
from typing import List
from sentence_transformers import SentenceTransformer
from langchain.text_splitter import RecursiveCharacterTextSplitter
import PyPDF2
import docx
from app.config import settings


def embed_text(text: str):
    """
    Return the embedding vector (list[float]) for given text using sentence-transformers.
    """
    model = SentenceTransformer(settings.embedding_model)
    vec = model.encode(text, show_progress_bar=False)
    # convert to python list for JSON-compat, storage, etc.
    return vec.tolist() if hasattr(vec, "tolist") else list(vec)

def load_text_from_file(path: str) -> str:
    path = str(path)
    ext = path.lower().split(".")[-1]
    content = ""
    try:
        if ext == "pdf":
            with open(path, "rb") as f:
                reader = PyPDF2.PdfReader(f)
                pages = []
                for p in reader.pages:
                    try:
                        pages.append(p.extract_text() or "")
                    except Exception:
                        pages.append("")
                content = "\n\n".join(pages)
        elif ext in ("docx", "doc"):
            doc = docx.Document(path)
            paragraphs = [p.text for p in doc.paragraphs if p.text]
            content = "\n\n".join(paragraphs)
        elif ext == "txt":
            with open(path, "rb") as f:
                raw = f.read()
                content = raw.decode("utf-8", errors="ignore")
        return content
    except Exception as e:
        print("Error:", e)

def chunk_text(text: str, chunk_size: int = 1000, chunk_overlap: int = 200) -> List[str]:
    if not text:
        return []
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", " ", ""],
    )
    docs = splitter.split_text(text)
    return [d for d in docs if d and d.strip()]

def prepare_documents_for_upsert(doc_id: int, text: str, chunk_size: int = 1000, chunk_overlap: int = 200):
    chunks = chunk_text(text, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    items = []
    for idx, chunk in enumerate(chunks):
        key = f"{doc_id}:{idx}"
        emb = embed_text(chunk)
        meta = {"doc_id": doc_id, "chunk_idx": idx, "text_preview": chunk[:500]}
        items.append({"key": key, "embedding": emb, "metadata": meta, "text": chunk})
    return items

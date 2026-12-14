import os
from pathlib import Path
from typing import List, Optional
from google import genai
from pypdf import PdfReader
from jarvis.database.hybrid_db import HybridDatabase

class RAGService:
    def __init__(self, db: HybridDatabase):
        self.db = db
        api_key = os.getenv("GEMINI_API_KEY", "")
        self.use_embeddings = bool(api_key and api_key != "paste_your_aistudio_key_here")
        self.client = genai.Client(api_key=api_key) if self.use_embeddings else None

    def embed_text(self, text: str) -> Optional[List[float]]:
        if not self.client:
            return None
        try:
            res = self.client.models.embed_content(
                model="gemini-embedding-001",
                contents=text,
            )
            return list(res.embeddings[0].values)
        except Exception:
            return None

    @staticmethod
    def _chunk_text(text: str, chunk_size: int = 800, overlap: int = 120) -> List[str]:
        cleaned = " ".join(text.split())
        if not cleaned:
            return []
        chunks = []
        start = 0
        while start < len(cleaned):
            end = start + chunk_size
            chunks.append(cleaned[start:end])
            start += chunk_size - overlap
        return chunks

    def ingest_file(self, file_path: Path) -> int:
        if not file_path.exists():
            raise FileNotFoundError(f"Document not found: {file_path}")

        suffix = file_path.suffix.lower()
        if suffix == ".pdf":
            reader = PdfReader(str(file_path))
            raw_text = "\n".join(page.extract_text() or "" for page in reader.pages)
        elif suffix in {".txt", ".md", ".py", ".json", ".yaml"}:
            raw_text = file_path.read_text(encoding="utf-8", errors="ignore")
        else:
            raise ValueError(f"Unsupported file type: {suffix}")

        chunks = self._chunk_text(raw_text)
        for idx, chunk in enumerate(chunks):
            emb = self.embed_text(chunk)
            self.db.add_doc_chunk(source=file_path.name, chunk_index=idx, content=chunk, embedding=emb)
        return len(chunks)

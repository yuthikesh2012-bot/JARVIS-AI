import json
import math
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

class HybridDatabase:
    def __init__(self, db_path: Path = Path("data/database/jarvis.db")):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            # 1. Long-term facts & episodic memory
            conn.execute("""
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    category TEXT NOT NULL,
                    content TEXT NOT NULL,
                    embedding_json TEXT,
                    created_at TEXT NOT NULL
                );
            """)
            conn.execute("""
                CREATE VIRTUAL TABLE IF NOT EXISTS memories_fts
                USING fts5(content, category, content='memories', content_rowid='id');
            """)
            conn.execute("""
                CREATE TRIGGER IF NOT EXISTS memories_ai AFTER INSERT ON memories BEGIN
                    INSERT INTO memories_fts(rowid, content, category)
                    VALUES (new.id, new.content, new.category);
                END;
            """)

            # 2. Entity Knowledge Graph
            conn.execute("""
                CREATE TABLE IF NOT EXISTS graph_edges (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    subject TEXT NOT NULL,
                    predicate TEXT NOT NULL,
                    object TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    UNIQUE(subject, predicate, object)
                );
            """)

            # 3. Document RAG Chunks
            conn.execute("""
                CREATE TABLE IF NOT EXISTS doc_chunks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source TEXT NOT NULL,
                    chunk_index INTEGER NOT NULL,
                    content TEXT NOT NULL,
                    embedding_json TEXT,
                    created_at TEXT NOT NULL
                );
            """)
            conn.execute("""
                CREATE VIRTUAL TABLE IF NOT EXISTS doc_chunks_fts
                USING fts5(content, source, content='doc_chunks', content_rowid='id');
            """)
            conn.execute("""
                CREATE TRIGGER IF NOT EXISTS doc_chunks_ai AFTER INSERT ON doc_chunks BEGIN
                    INSERT INTO doc_chunks_fts(rowid, content, source)
                    VALUES (new.id, new.content, new.source);
                END;
            """)

    @staticmethod
    def _cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
        if not vec_a or not vec_b or len(vec_a) != len(vec_b):
            return 0.0
        dot = sum(a * b for a, b in zip(vec_a, vec_b))
        norm_a = math.sqrt(sum(a * a for a in vec_a))
        norm_b = math.sqrt(sum(b * b for b in vec_b))
        return dot / (norm_a * norm_b) if (norm_a and norm_b) else 0.0

    def add_memory(self, content: str, category: str = "fact", embedding: Optional[List[float]] = None) -> int:
        now = datetime.now(timezone.utc).isoformat()
        emb_str = json.dumps(embedding) if embedding else None
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO memories (category, content, embedding_json, created_at) VALUES (?, ?, ?, ?)",
                (category, content, emb_str, now),
            )
            return int(cur.lastrowid)

    def add_graph_edge(self, subject: str, predicate: str, obj: str) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO graph_edges (subject, predicate, object, created_at) VALUES (?, ?, ?, ?)",
                (subject.strip(), predicate.strip(), obj.strip(), now),
            )

    def add_doc_chunk(self, source: str, chunk_index: int, content: str, embedding: Optional[List[float]] = None) -> None:
        now = datetime.now(timezone.utc).isoformat()
        emb_str = json.dumps(embedding) if embedding else None
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO doc_chunks (source, chunk_index, content, embedding_json, created_at) VALUES (?, ?, ?, ?, ?)",
                (source, chunk_index, content, emb_str, now),
            )

    def search_hybrid(
        self,
        query: str,
        query_embedding: Optional[List[float]] = None,
        top_k: int = 5,
    ) -> Dict[str, Any]:
        safe_fts = " ".join(w for w in query.replace('"', "").split() if w.isalnum())
        scored_items: Dict[str, Dict[str, Any]] = {}

        with self._connect() as conn:
            # A. FTS5 Keyword Search (Memories + Docs)
            if safe_fts:
                fts_query = " OR ".join(safe_fts.split())
                mem_rows = conn.execute(
                    "SELECT m.id, m.category, m.content FROM memories_fts f JOIN memories m ON f.rowid = m.id WHERE memories_fts MATCH ? LIMIT ?",
                    (fts_query, top_k * 2),
                ).fetchall()
                for rank, r in enumerate(mem_rows):
                    key = f"mem:{r['id']}"
                    scored_items[key] = {
                        "type": f"memory ({r['category']})",
                        "content": r["content"],
                        "score": 1.0 / (60 + rank),
                    }

                doc_rows = conn.execute(
                    "SELECT d.id, d.source, d.content FROM doc_chunks_fts f JOIN doc_chunks d ON f.rowid = d.id WHERE doc_chunks_fts MATCH ? LIMIT ?",
                    (fts_query, top_k * 2),
                ).fetchall()
                for rank, r in enumerate(doc_rows):
                    key = f"doc:{r['id']}"
                    scored_items[key] = {
                        "type": f"document ({r['source']})",
                        "content": r["content"],
                        "score": 1.0 / (60 + rank),
                    }

            # B. Dense Vector Cosine Search (if embeddings exist)
            if query_embedding:
                all_mems = conn.execute("SELECT id, category, content, embedding_json FROM memories WHERE embedding_json IS NOT NULL").fetchall()
                vec_ranked = []
                for r in all_mems:
                    sim = self._cosine_similarity(query_embedding, json.loads(r["embedding_json"]))
                    vec_ranked.append((sim, f"mem:{r['id']}", f"memory ({r['category']})", r["content"]))

                all_docs = conn.execute("SELECT id, source, content, embedding_json FROM doc_chunks WHERE embedding_json IS NOT NULL").fetchall()
                for r in all_docs:
                    sim = self._cosine_similarity(query_embedding, json.loads(r["embedding_json"]))
                    vec_ranked.append((sim, f"doc:{r['id']}", f"document ({r['source']})", r["content"]))

                vec_ranked.sort(key=lambda x: x[0], reverse=True)
                for rank, (sim, key, item_type, content) in enumerate(vec_ranked[: top_k * 2]):
                    if sim < 0.35:
                        continue
                    if key in scored_items:
                        scored_items[key]["score"] += 1.0 / (60 + rank)
                    else:
                        scored_items[key] = {"type": item_type, "content": content, "score": 1.0 / (60 + rank)}

            # C. Knowledge Graph Lookup
            graph_matches = []
            for word in safe_fts.split():
                if len(word) < 3:
                    continue
                edges = conn.execute(
                    "SELECT subject, predicate, object FROM graph_edges WHERE subject LIKE ? OR object LIKE ? LIMIT 10",
                    (f"%{word}%", f"%{word}%"),
                ).fetchall()
                for e in edges:
                    triple = f"{e['subject']} --[{e['predicate']}]--> {e['object']}"
                    if triple not in graph_matches:
                        graph_matches.append(triple)

        ranked_results = sorted(scored_items.values(), key=lambda x: x["score"], reverse=True)[:top_k]
        return {
            "results": [{"source": r["type"], "content": r["content"]} for r in ranked_results],
            "knowledge_graph": graph_matches[:top_k],
        }

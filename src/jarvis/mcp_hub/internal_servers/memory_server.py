from pathlib import Path
from dotenv import load_dotenv
from mcp.server.mcpserver import MCPServer
from jarvis.database.hybrid_db import HybridDatabase
from jarvis.knowledge.rag_service import RAGService

load_dotenv()

mcp = MCPServer("jarvis-memory-rag")
DOCS_DIR = Path("./data/documents").resolve()
DOCS_DIR.mkdir(parents=True, exist_ok=True)

db = HybridDatabase()
rag = RAGService(db)

@mcp.tool()
def remember_fact(fact: str, category: str = "preference") -> str:
    """Save a long-term user fact, project detail, or preference to persistent memory."""
    emb = rag.embed_text(fact)
    mem_id = db.add_memory(content=fact, category=category, embedding=emb)
    return f"Stored memory #{mem_id} under '{category}'."

@mcp.tool()
def add_knowledge_relation(subject: str, predicate: str, obj: str) -> str:
    """Store a structured relationship in the knowledge graph (e.g., 'JARVIS', 'uses', 'SQLite')."""
    db.add_graph_edge(subject, predicate, obj)
    return f"Linked: {subject} --[{predicate}]--> {obj}"

@mcp.tool()
def recall_memory(query: str, top_k: int = 5) -> dict:
    """Search long-term memories, knowledge graph edges, and ingested documents."""
    emb = rag.embed_text(query)
    return db.search_hybrid(query=query, query_embedding=emb, top_k=top_k)

@mcp.tool()
def ingest_document(filename: str) -> str:
    """Index a PDF, Markdown, or text file located inside ./data/documents into the RAG knowledge base."""
    target = (DOCS_DIR / filename).resolve()
    if not str(target).startswith(str(DOCS_DIR)):
        raise ValueError("Path traversal blocked: document must reside inside ./data/documents.")
    count = rag.ingest_file(target)
    return f"Successfully indexed '{target.name}' into {count} searchable chunks."

if __name__ == "__main__":
    mcp.run(transport="stdio")

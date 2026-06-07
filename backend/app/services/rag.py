import os
import json
import hashlib
import httpx
from typing import List, Dict, Any, Tuple
from app.config import settings
from app.models.schema import SchemaDocument

def calculate_schema_hash(schemas: List[SchemaDocument]) -> str:
    """Computes a deterministic SHA-256 fingerprint hash of the database schema layout."""
    # Sort schemas by table name to be deterministic
    sorted_schemas = sorted(schemas, key=lambda s: s.table_name)
    serialized_parts = []
    
    for schema in sorted_schemas:
        # Sort column schemas, primary keys, and relationships to prevent ordering discrepancies
        cols = sorted([
            f"{c.name}:{c.type}:{c.is_primary_key}:{c.is_foreign_key}:{c.reference_table or ''}:{c.reference_column or ''}"
            for c in schema.columns
        ])
        fks = sorted([
            f"{fk['column']}->{fk['reference_table']}({fk['reference_column']})"
            for fk in schema.foreign_keys
        ])
        rels = sorted(schema.relationships)
        
        part = {
            "table": schema.table_name,
            "columns": cols,
            "fks": fks,
            "relationships": rels
        }
        serialized_parts.append(part)
        
    # Serialize to standard JSON string with sorted keys
    deterministic_string = json.dumps(serialized_parts, sort_keys=True)
    return hashlib.sha256(deterministic_string.encode("utf-8")).hexdigest()

def keyword_overlap_similarity(query: str, doc_text: str) -> float:
    """Simple Jaccard-like keyword overlap similarity score for search fallback."""
    query_words = set(query.lower().split())
    doc_words = set(doc_text.lower().split())
    if not query_words:
        return 0.0
    return len(query_words.intersection(doc_words)) / len(query_words)

class SchemaRAGService:
    def __init__(self, db_id: int):
        self.db_id = db_id
        self.index_path = f"shared_data/rag_index_{db_id}.json"
        self.documents: List[SchemaDocument] = []
        self.embeddings: List[List[float]] = []

    async def _get_embedding(self, text: str) -> List[float]:
        """Fetches vector embedding from OpenAI for the text block."""
        if not settings.OPENAI_API_KEY or settings.OPENAI_API_KEY == "sk-PASTE_YOUR_REAL_KEY_HERE":
            return []
            
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.post(
                    "https://api.openai.com/v1/embeddings",
                    headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
                    json={"input": text, "model": "text-embedding-3-small"}
                )
                if response.status_code == 200:
                    return response.json()["data"][0]["embedding"]
        except Exception:
            pass
        return []

    def _serialize_document(self, doc: SchemaDocument) -> str:
        """Serializes a schema document to descriptive text representing the database table state."""
        cols_str = ", ".join([f"{c.name} ({c.type})" for c in doc.columns])
        sample_str = ""
        if doc.sample_rows:
            sample_str = " Sample rows: " + json.dumps(doc.sample_rows[:2])
        rel_str = ""
        if doc.relationships:
            rel_str = " Relationships: " + ", ".join(doc.relationships)
        return f"Table: {doc.table_name}. Columns: {cols_str}. Description: {doc.description}.{sample_str}{rel_str}"

    async def build_index(self, schemas: List[SchemaDocument]) -> None:
        """Generates embeddings and builds the search index."""
        self.documents = schemas
        self.embeddings = []
        
        for doc in schemas:
            text = self._serialize_document(doc)
            emb = await self._get_embedding(text)
            self.embeddings.append(emb)
            
        self.save()

    def save(self) -> None:
        """Saves current index metadata and embedding arrays to disk."""
        os.makedirs(os.path.dirname(os.path.abspath(self.index_path)), exist_ok=True)
        data = {
            "documents": [doc.model_dump() for doc in self.documents],
            "embeddings": self.embeddings
        }
        with open(self.index_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def load(self) -> bool:
        """Loads index metadata and embedding arrays from disk."""
        if not os.path.exists(self.index_path):
            return False
        try:
            with open(self.index_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.documents = [SchemaDocument(**doc) for doc in data["documents"]]
            self.embeddings = data["embeddings"]
            return True
        except Exception:
            return False

    async def retrieve_relevant_schemas(self, query: str, top_k: int = 3) -> List[SchemaDocument]:
        """Searches index schemas, returning top K table schemas based on similarity."""
        if not self.documents:
            self.load()
            if not self.documents:
                return []
                
        # Embed query search term
        query_emb = await self._get_embedding(query)
        
        scored_docs: List[Tuple[float, SchemaDocument]] = []
        # Fallback if vector embedding query fails or is empty
        has_vectors = len(query_emb) > 0 and len(self.embeddings) == len(self.documents) and all(len(e) > 0 for e in self.embeddings)
        
        for idx, doc in enumerate(self.documents):
            if has_vectors:
                doc_emb = self.embeddings[idx]
                dot_product = sum(q * d for q, d in zip(query_emb, doc_emb))
                q_norm = sum(q * q for q in query_emb) ** 0.5
                d_norm = sum(d * d for d in doc_emb) ** 0.5
                similarity = dot_product / (q_norm * d_norm) if q_norm * d_norm > 0 else 0.0
            else:
                similarity = keyword_overlap_similarity(query, self._serialize_document(doc))
                
            scored_docs.append((similarity, doc))
            
        scored_docs.sort(key=lambda x: x[0], reverse=True)
        return [doc for score, doc in scored_docs[:top_k]]

from dataclasses import dataclass, field
import json
from typing import Any

from app.core.config import get_settings


@dataclass
class VectorDocument:
    id: str
    content: str
    embedding: list[float]
    metadata: dict[str, Any] = field(default_factory=dict)
    score: float | None = None


class MilvusVectorStore:
    def __init__(self, collection_name: str | None = None):
        self.settings = get_settings()
        self.collection_name = collection_name or self.settings.milvus_collection_name
        self._client = None

    def available(self) -> bool:
        try:
            self._get_client()
            return True
        except Exception:
            return False

    def add_documents(self, documents: list[VectorDocument]) -> None:
        client = self._get_client()
        rows = [
            {
                "id": doc.id,
                "content": doc.content,
                "embedding": doc.embedding,
                "metadata": doc.metadata,
            }
            for doc in documents
        ]
        if rows:
            client.insert(collection_name=self.collection_name, data=rows)

    def delete_document(self, document_id: str) -> None:
        self.delete_documents([document_id])

    def delete_documents(self, document_ids: list[str]) -> None:
        if not document_ids:
            return
        client = self._get_client()
        quoted_ids = ", ".join(f'"{document_id}"' for document_id in document_ids)
        client.delete(collection_name=self.collection_name, filter=f"id in [{quoted_ids}]")

    def similarity_search(self, embedding: list[float], top_k: int = 5) -> list[VectorDocument]:
        client = self._get_client()
        result = client.search(
            collection_name=self.collection_name,
            data=[embedding],
            limit=top_k,
            output_fields=["id", "content", "metadata"],
        )
        documents: list[VectorDocument] = []
        for hits in result:
            for hit in hits:
                entity = hit.get("entity", {})
                documents.append(
                    VectorDocument(
                        id=str(entity.get("id", hit.get("id", ""))),
                        content=entity.get("content", ""),
                        embedding=[],
                        metadata=_metadata(entity.get("metadata")),
                        score=_score(hit),
                    )
                )
        return documents

    def _get_client(self):
        if self._client is None:
            from pymilvus import MilvusClient

            self._client = MilvusClient(uri=f"http://{self.settings.milvus_host}:{self.settings.milvus_port}")
        return self._client


def _metadata(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if isinstance(value, str) and value:
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


def _score(hit: Any) -> float | None:
    for key in ("score", "distance"):
        if isinstance(hit, dict) and key in hit:
            try:
                return float(hit[key])
            except (TypeError, ValueError):
                return None
    return None

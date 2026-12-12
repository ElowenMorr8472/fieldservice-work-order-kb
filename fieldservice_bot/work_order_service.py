from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

from .infrai_client import stable_vector_id


class DispatchStatus(str, Enum):
    QUEUED = "queued"
    DISPATCHED = "dispatched"
    ON_SITE = "on_site"
    COMPLETED = "completed"


class WorkOrderRecord(BaseModel):
    work_order_id: str = Field(min_length=1, max_length=80)
    site_label: str = Field(min_length=1, max_length=120)
    dispatch_status: DispatchStatus
    photo_observations: list[str] = Field(default_factory=list, max_length=12)
    technician_follow_up: str | None = Field(default=None, max_length=500)


class KnowledgeQuestion(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    top_k: int = Field(default=4, ge=1, le=10)


class IndexResult(BaseModel):
    work_order_id: str
    disposition: str


class KnowledgeAnswer(BaseModel):
    answer: str
    source_work_orders: list[str]


class WorkOrderKnowledgeService:
    def __init__(
        self,
        backend: Any,
        collection: str,
        embedding_model: str,
        chat_model: str,
    ) -> None:
        self._backend = backend
        self._collection = collection
        self._embedding_model = embedding_model
        self._chat_model = chat_model

    def index(self, record: WorkOrderRecord) -> IndexResult:
        disposition = decide_disposition(record)
        text = render_record(record, disposition)
        embedding = self._backend.embed(text, self._embedding_model)
        vector_id = stable_vector_id(record.work_order_id)
        self._backend.upsert(
            self._collection,
            [
                {
                    "id": vector_id,
                    "values": embedding,
                    "metadata": {
                        "work_order_id": record.work_order_id,
                        "dispatch_status": record.dispatch_status.value,
                        "disposition": disposition,
                        "content": text,
                    },
                }
            ],
            operation_id=f"work-order:{vector_id}",
        )
        return IndexResult(work_order_id=record.work_order_id, disposition=disposition)

    def ask(self, request: KnowledgeQuestion) -> KnowledgeAnswer:
        embedding = self._backend.embed(request.question, self._embedding_model)
        result = self._backend.query(self._collection, embedding, request.top_k)
        matches = result.get("matches", result.get("vectors", []))
        metadata = [item.get("metadata", {}) for item in matches]
        context = "\n\n".join(str(item.get("content", "")) for item in metadata)
        answer = self._backend.answer(request.question, context, self._chat_model)
        sources = [str(item["work_order_id"]) for item in metadata if item.get("work_order_id")]
        return KnowledgeAnswer(answer=answer, source_work_orders=list(dict.fromkeys(sources)))


def decide_disposition(record: WorkOrderRecord) -> str:
    if record.technician_follow_up:
        return "follow_up_required"
    if record.dispatch_status == DispatchStatus.COMPLETED:
        return "closed"
    return "active"


def render_record(record: WorkOrderRecord, disposition: str) -> str:
    observations = "; ".join(record.photo_observations) or "none recorded"
    follow_up = record.technician_follow_up or "none"
    return (
        f"Work order: {record.work_order_id}\n"
        f"Site: {record.site_label}\n"
        f"Dispatch status: {record.dispatch_status.value}\n"
        f"Photo observations: {observations}\n"
        f"Technician follow-up: {follow_up}\n"
        f"Disposition: {disposition}"
    )

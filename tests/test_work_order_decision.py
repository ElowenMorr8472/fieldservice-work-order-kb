from typing import Any

from fieldservice_bot.work_order_service import WorkOrderKnowledgeService, WorkOrderRecord


class RecordingBackend:
    def __init__(self) -> None:
        self.vectors: list[dict[str, Any]] = []

    def embed(self, text: str, model: str) -> list[float]:
        return [0.1, 0.2, 0.3]

    def upsert(self, collection: str, vectors: list[dict[str, Any]], operation_id: str) -> dict[str, Any]:
        self.vectors = vectors
        return {"upserted": len(vectors)}

    def query(self, collection: str, embedding: list[float], top_k: int) -> dict[str, Any]:
        return {"matches": []}

    def answer(self, question: str, context: str, model: str) -> str:
        return ""


def test_completed_order_with_follow_up_stays_actionable() -> None:
    backend = RecordingBackend()
    service = WorkOrderKnowledgeService(backend, "orders", "embed-model", "chat-model")
    record = WorkOrderRecord(
        work_order_id="WO-1842",
        site_label="North Clinic AHU-2",
        dispatch_status="completed",
        photo_observations=["Panel is secured"],
        technician_follow_up="Confirm room pressure reading after 24 hours",
    )

    result = service.index(record)

    assert result.disposition == "follow_up_required"
    assert backend.vectors[0]["metadata"]["disposition"] == "follow_up_required"
    assert "Confirm room pressure" in backend.vectors[0]["metadata"]["content"]

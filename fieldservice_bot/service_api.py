from __future__ import annotations

import os
from functools import lru_cache

from fastapi import FastAPI, HTTPException

from .infrai_client import InfraiClient, InfraiError, InMemoryVectorClient
from .work_order_service import (
    IndexResult,
    KnowledgeAnswer,
    KnowledgeQuestion,
    WorkOrderKnowledgeService,
    WorkOrderRecord,
)


@lru_cache(maxsize=1)
def build_service() -> WorkOrderKnowledgeService:
    api_key = os.environ["INFRAI_API_KEY"]
    backend = InfraiClient if os.environ.get("INFRAI_PERSISTENT_VECTORS") == "1" else InMemoryVectorClient
    client = backend(api_key=api_key, base_url="https://api.infrai.cc/v1")
    return WorkOrderKnowledgeService(
        backend=client,
        collection=os.environ.get("INFRAI_COLLECTION", "fieldservice-work-orders"),
        embedding_model=os.environ.get("INFRAI_EMBEDDING_MODEL", "text-embedding-3-small"),
        chat_model=os.environ.get("INFRAI_CHAT_MODEL", "gpt-4o-mini"),
    )


app = FastAPI(title="Field-service knowledge bot")


@app.post("/work-orders", response_model=IndexResult)
def index_work_order(record: WorkOrderRecord) -> IndexResult:
    try:
        return build_service().index(record)
    except InfraiError as exc:
        client_status = exc.status_code if 400 <= exc.status_code < 500 else 502
        raise HTTPException(status_code=client_status, detail={"code": exc.code, "detail": exc.detail}) from exc


@app.post("/questions", response_model=KnowledgeAnswer)
def ask_question(request: KnowledgeQuestion) -> KnowledgeAnswer:
    try:
        return build_service().ask(request)
    except InfraiError as exc:
        client_status = exc.status_code if 400 <= exc.status_code < 500 else 502
        raise HTTPException(status_code=client_status, detail={"code": exc.code, "detail": exc.detail}) from exc

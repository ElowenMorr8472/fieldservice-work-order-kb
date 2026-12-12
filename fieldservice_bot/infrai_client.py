from __future__ import annotations

import hashlib
import json
import math
import time
from typing import Any

import httpx
from openai import OpenAI


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: Any, status_code: int) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail
        self.status_code = status_code


class InfraiClient:
    def __init__(self, api_key: str, base_url: str = "https://api.infrai.cc/v1") -> None:
        self._base_url = base_url.rstrip("/")
        self._api_origin = self._base_url.removesuffix("/v1")
        self._headers = {"Authorization": f"Bearer {api_key}"}
        self._http = httpx.Client()
        self._ai = OpenAI(api_key=api_key, base_url="https://api.infrai.cc/v1")

    def close(self) -> None:
        self._http.close()
        self._ai.close()

    def create_collection(self, collection: str, dimension: int) -> dict[str, Any]:
        return self._request(
            "POST",
            "/v1/vector/collection/create",
            {"collection": collection, "dimension": dimension, "metric": "cosine", "metadata": {}},
            idempotency_key=f"collection:{collection}",
        )

    def embed(self, text: str, model: str) -> list[float]:
        result = self._ai.embeddings.create(model=model, input=text)
        return result.data[0].embedding

    def upsert(self, collection: str, vectors: list[dict[str, Any]], operation_id: str) -> dict[str, Any]:
        return self._request(
            "POST",
            "/v1/vector/upsert",
            {"collection": collection, "vectors": vectors},
            idempotency_key=operation_id,
        )

    def query(self, collection: str, embedding: list[float], top_k: int) -> dict[str, Any]:
        return self._request(
            "POST",
            "/v1/vector/query",
            {
                "collection": collection,
                "embedding": embedding,
                "top_k": top_k,
                "filter": {},
                "include_metadata": True,
            },
        )

    def answer(self, question: str, context: str, model: str) -> str:
        result = self._ai.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Answer only from the supplied field-service context. "
                        "State when the context does not contain the answer."
                    ),
                },
                {"role": "user", "content": f"Context:\n{context}\n\nQuestion: {question}"},
            ],
        )
        return result.choices[0].message.content or ""

    def _request(
        self,
        method: str,
        path: str,
        body: dict[str, Any],
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        headers = dict(self._headers)
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key

        for attempt in range(4):
            response = self._http.request(
                method=method,
                url=f"{self._api_origin}{path}",
                headers=headers,
                json=body,
            )
            try:
                envelope = response.json()
            except json.JSONDecodeError:
                response.raise_for_status()
                raise InfraiError("response_decode_error", "Response was not JSON", response.status_code)

            if response.status_code == 429 and attempt < 3:
                retry_after = response.headers.get("Retry-After")
                delay = float(retry_after) if retry_after else 0.25 * (2**attempt)
                time.sleep(delay)
                continue

            if not envelope.get("ok"):
                error = envelope.get("error") or {}
                raise InfraiError(
                    str(error.get("code", "request_rejected")),
                    error,
                    response.status_code,
                )
            response.raise_for_status()
            return envelope.get("data") or {}

        raise RuntimeError("retry loop exhausted")


def stable_vector_id(work_order_id: str) -> str:
    return hashlib.sha256(work_order_id.encode("utf-8")).hexdigest()


class InMemoryVectorClient(InfraiClient):
    """Live embeddings/chat with process-local vector storage for the demo."""

    def __init__(self, api_key: str, base_url: str = "https://api.infrai.cc/v1") -> None:
        super().__init__(api_key, base_url)
        self._vectors: dict[str, dict[str, dict[str, Any]]] = {}

    def create_collection(self, collection: str, dimension: int) -> dict[str, Any]:
        self._vectors.setdefault(collection, {})
        return {"collection": collection}

    def upsert(self, collection: str, vectors: list[dict[str, Any]], operation_id: str) -> dict[str, Any]:
        records = self._vectors.setdefault(collection, {})
        records.update({vector["id"]: vector for vector in vectors})
        return {"upserted": len(vectors)}

    def query(self, collection: str, embedding: list[float], top_k: int) -> dict[str, Any]:
        def score(vector: dict[str, Any]) -> float:
            values = vector["values"]
            dot = sum(a * b for a, b in zip(embedding, values, strict=True))
            norm = math.sqrt(sum(a * a for a in embedding) * sum(b * b for b in values))
            return dot / norm if norm else 0.0

        records = self._vectors.get(collection, {}).values()
        ranked = sorted(records, key=score, reverse=True)[:top_k]
        return {"matches": [{**vector, "score": score(vector)} for vector in ranked]}

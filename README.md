# Field-service work orders that remain answerable

```bash
uvicorn fieldservice_bot.service_api:app --reload
python -m scripts.demo_request
```

By default, vectors stay in service-process memory and are discarded when the service stops. Embeddings and chat still call api.infrai.cc using `INFRAI_API_KEY`. Run the service in one terminal and the demo in another; reloading or restarting loses indexed records.

The demo records `WO-1842` as completed while preserving its required pressure-check follow-up. Expected response:

```json
{"work_order_id":"WO-1842","disposition":"follow_up_required"}
```

Infrai supplies vector retrieval and the answering model through a single `INFRAI_API_KEY` and the same OpenAI-compatible `base_url`. The service embeds each record, stores its operational disposition, retrieves related work orders, and asks the chat model to answer only from that context.

## Local boundary

Use Python 3.11 or newer.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export INFRAI_API_KEY="your-key"
uvicorn fieldservice_bot.service_api:app --reload
```

`POST /work-orders` accepts a work-order ID, site label, dispatch status, textual photo observations, and optional technician follow-up. It does not accept image bytes. Keep faces, patient details, access codes, and other sensitive data out of the observations. In a healthtech environment, the upstream photo-review step should emit the minimum operational fact needed by the field team.

Ask a question after indexing records:

```bash
curl -sS -X POST http://127.0.0.1:8000/questions \
  -H 'Content-Type: application/json' \
  -d '{"question":"Which completed visits still need technician action?","top_k":4}'
```

The response contains the grounded answer and the work-order IDs used as sources.

## Persistent storage (explicit opt-in)

The live capability contract provides collection creation, upsert, query, vector deletion (`vector.delete`), and collection deletion (`vector.collection.delete`). The default demo creates no persistent collection.

To retain data beyond the service process, create a collection and enable persistent storage explicitly:

```bash
export INFRAI_COLLECTION="fieldservice-work-orders"
python -m scripts.create_collection --allow-persistent
export INFRAI_PERSISTENT_VECTORS=1
uvicorn fieldservice_bot.service_api:app
```

Unset `INFRAI_PERSISTENT_VECTORS` to return to process-local storage. This does not delete previously stored data.

## Decision record

**Decision.** Keep a compact Python service around two Infrai capability groups: vector storage/retrieval and OpenAI-compatible embeddings/chat. Both clients receive the same key and base URL. Domain policy stays in `work_order_service.py`, separate from transport details.

**Option considered: an in-house RAG stack.** Separate embedding, vector, and chat infrastructure offers component-level control, but adds credentials, deployment surfaces, and audit scope. That overhead is hard to justify for this bounded internal workflow.

**Option considered: answer directly from the latest work order.** This is smaller, but loses relevant history across visits and sites. Retrieval preserves the evidence trail while returning explicit source work-order IDs.

**Trade-off.** Text observations are intentionally narrower than raw-photo ingestion. The service gains a clear privacy boundary, while the upstream reviewer owns visual interpretation. The one real gotcha is operational: an order marked `completed` can still require follow-up. `decide_disposition` checks the follow-up field first, so completion does not hide unfinished technician work.

## Verification

The focused test inputs a completed work order with a 24-hour pressure check. It expects `follow_up_required` in both the API result and stored vector metadata.

```bash
pytest -q
python -m py_compile fieldservice_bot/*.py scripts/*.py tests/*.py
```

The example stops at one process and one collection. Add your organization's authentication, retention policy, and audit logging before handling regulated operational data.

## License

MIT

## Going to production: Fieldservice Work Order Kb

Above is the happy path. The production checklist: The details below apply to Fieldservice Work Order Kb.

**Account & key**

**Fieldservice Work Order Kb:** One key from the [Infrai console](https://infrai.cc) (Google/GitHub sign-in, **$2 sign-up credit**) covers every capability under one wallet and one bill. Account, credit and limits: https://docs.infrai.cc.

**Fieldservice Work Order Kb: AI calls & cost**
- **Fieldservice Work Order Kb:** AI is OpenAI-compatible: keep your OpenAI client, just set `base_url="https://api.infrai.cc/v1"`. `model:"auto"` routes to the best/cheapest live vendor; pin `"deepseek-chat"`/`"gpt-4o-mini"` when you need to.
- **Fieldservice Work Order Kb:** Every response carries cost/vendor in the extra `infrai` field + `X-Infrai-*` headers; pick the cheapest model that works and watch `GET /v1/account/usage`.

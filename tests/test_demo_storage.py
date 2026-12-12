import httpx

from fieldservice_bot.infrai_client import InMemoryVectorClient


def test_demo_vectors_are_local_and_discarded_on_restart():
    client = InMemoryVectorClient(api_key="local-test")
    client._http.close()
    def reject_network(request):
        raise AssertionError("Vector storage must not call the API")
    client._http = httpx.Client(transport=httpx.MockTransport(reject_network))
    try:
        client.create_collection("demo", 2)
        client.upsert("demo", [
            {"id": "a", "values": [1., 0.], "metadata": {"work_order_id": "a"}},
            {"id": "b", "values": [0., 1.], "metadata": {"work_order_id": "b"}},
        ], "test")
        assert client.query("demo", [0., 1.], 1)["matches"][0]["id"] == "b"
        client.upsert("demo", [{"id": "b", "values": [0., 1.], "metadata": {"updated": True}}], "update")
        assert client.query("demo", [0., 1.], 1)["matches"][0]["metadata"] == {"updated": True}
        fresh = InMemoryVectorClient(api_key="local-test")
        try:
            assert fresh.query("demo", [0., 1.], 4) == {"matches": []}
        finally:
            fresh.close()
    finally:
        client.close()

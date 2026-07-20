from pdf_translate_workbench.model_catalog import ModelCatalog


class FakeResponse:
    def raise_for_status(self):
        return None

    def json(self):
        return {"data": [{"id": "B-model"}, {"id": "A-model"}, {"id": None}]}


class FakeClient:
    def __init__(self):
        self.calls = []

    def get(self, url, headers):
        self.calls.append((url, headers))
        return FakeResponse()


def test_model_catalog_fetches_sorted_model_ids_and_caches_them():
    client = FakeClient()
    catalog = ModelCatalog(client=client, clock=lambda: 100.0)

    assert catalog.list_models("sk-private") == ["A-model", "B-model"]
    assert catalog.list_models("sk-private") == ["A-model", "B-model"]
    assert len(client.calls) == 1
    assert client.calls[0][1]["Authorization"] == "Bearer sk-private"

from pdf_translate_workbench.model_catalog import ModelCatalog
import httpx
import pytest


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


def test_model_catalog_caches_by_profile_and_can_force_a_refresh():
    client = FakeClient()
    catalog = ModelCatalog(client=client, clock=lambda: 100.0)

    catalog.list_models("personal", "sk-personal")
    catalog.list_models("work", "sk-work")
    catalog.refresh("personal", "sk-personal")

    assert len(client.calls) == 3


def test_connection_check_does_not_report_success_when_siliconflow_is_unreachable():
    class FailingClient:
        def get(self, url, headers):
            raise httpx.ConnectError("network unavailable")

    catalog = ModelCatalog(client=FailingClient())

    with pytest.raises(RuntimeError, match="无法连接"):
        catalog.check_connection("personal", "sk-private")

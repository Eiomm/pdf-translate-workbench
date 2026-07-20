from fastapi.testclient import TestClient

from pdf_translate_workbench.app import create_app


class FakeKeyring:
    def __init__(self):
        self.values = {}

    def get_password(self, service, account):
        return self.values.get((service, account))

    def set_password(self, service, account, value):
        self.values[(service, account)] = value


def test_settings_never_reveal_the_api_key(tmp_path):
    app = create_app(data_dir=tmp_path, keyring_backend=FakeKeyring())
    client = TestClient(app)

    assert client.put("/api/settings", json={"api_key": "sk-private"}).status_code == 204
    assert client.get("/api/settings").json() == {
        "has_api_key": True,
        "model": "Qwen/Qwen2.5-7B-Instruct",
    }


def test_home_page_contains_translate_and_history_navigation(tmp_path):
    app = create_app(data_dir=tmp_path, keyring_backend=FakeKeyring())

    response = TestClient(app).get("/")

    assert response.status_code == 200
    assert "翻译" in response.text and "历史记录" in response.text
    assert 'id="model-input"' in response.text
    assert 'id="profile-workspace"' in response.text
    assert "API 配置" in response.text
    assert "<progress" in response.text


def test_completed_task_can_open_its_result_folder(tmp_path):
    opened = []
    app = create_app(
        data_dir=tmp_path,
        keyring_backend=FakeKeyring(),
        open_folder=lambda path: opened.append(path),
    )
    task = app.state.manager.history.create_task("paper.pdf", "en", "zh", "/tmp/paper", str(tmp_path))

    response = TestClient(app).post(f"/api/tasks/{task['id']}/open")

    assert response.status_code == 204
    assert opened == [tmp_path]


def test_models_are_fetched_server_side_after_a_key_is_saved(tmp_path):
    class Catalog:
        def list_models(self, api_key):
            assert api_key == "sk-private"
            return ["Qwen/Qwen2.5-7B-Instruct"]

    app = create_app(data_dir=tmp_path, keyring_backend=FakeKeyring(), model_catalog=Catalog())
    client = TestClient(app)
    client.put("/api/settings", json={"api_key": "sk-private"})

    assert client.get("/api/models").json() == {"models": ["Qwen/Qwen2.5-7B-Instruct"]}


def test_profiles_can_be_created_tested_and_activated_without_exposing_keys(tmp_path):
    class Catalog:
        def list_models(self, profile_id, api_key, force=False):
            assert api_key == "sk-private1234"
            return ["Qwen/Qwen3-8B"]

        def refresh(self, profile_id, api_key):
            return self.list_models(profile_id, api_key, force=True)

    app = create_app(data_dir=tmp_path, keyring_backend=FakeKeyring(), model_catalog=Catalog())
    client = TestClient(app)

    created = client.post("/api/profiles", json={"name": "个人", "api_key": "sk-private1234"})
    profile = created.json()
    assert created.status_code == 201
    assert profile["key_hint"] == "sk-••••1234"
    assert "api_key" not in profile
    assert client.post(f"/api/profiles/{profile['id']}/test").json()["status"] == "connected"
    assert client.post(f"/api/profiles/{profile['id']}/models/refresh").json() == {
        "models": ["Qwen/Qwen3-8B"]
    }
    assert client.put(f"/api/profiles/{profile['id']}", json={"name": "个人更新"}).json()["name"] == "个人更新"

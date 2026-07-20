from pdf_translate_workbench.profile_store import ProfileStore
from pdf_translate_workbench.settings_store import SettingsStore


class FakeKeyring:
    def __init__(self):
        self.values = {}

    def get_password(self, service, account):
        return self.values.get((service, account))

    def set_password(self, service, account, value):
        self.values[(service, account)] = value

    def delete_password(self, service, account):
        del self.values[(service, account)]


def test_first_profile_becomes_active_and_public_data_has_no_key(tmp_path):
    settings = SettingsStore(FakeKeyring())
    store = ProfileStore(tmp_path / "profiles.sqlite3", settings)

    profile = store.create("个人 SiliconFlow", "sk-abcdef12")

    assert profile["is_active"] is True
    assert profile["key_hint"] == "sk-••••ef12"
    assert "api_key" not in profile
    assert store.read_api_key(profile["id"]) == "sk-abcdef12"


def test_deleting_active_profile_activates_the_remaining_profile(tmp_path):
    settings = SettingsStore(FakeKeyring())
    store = ProfileStore(tmp_path / "profiles.sqlite3", settings)
    first = store.create("个人", "sk-first0001")
    second = store.create("工作", "sk-work0002")
    store.activate(second["id"])

    store.delete(second["id"])

    assert store.active()["id"] == first["id"]
    assert store.read_api_key(second["id"]) is None

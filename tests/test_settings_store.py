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


def test_key_is_written_and_never_returned_in_settings_payload():
    store = SettingsStore(FakeKeyring())
    store.save_api_key("sk-test")

    assert store.read_api_key() == "sk-test"
    assert store.public_settings() == {
        "has_api_key": True,
        "model": "Qwen/Qwen2.5-7B-Instruct",
    }


def test_saved_key_can_be_removed():
    store = SettingsStore(FakeKeyring())
    store.save_api_key("sk-test")

    store.delete_api_key()

    assert store.public_settings()["has_api_key"] is False


def test_profile_keys_use_an_account_unique_to_each_profile():
    store = SettingsStore(FakeKeyring())

    store.save_profile_api_key("profile-a", "sk-a")
    store.save_profile_api_key("profile-b", "sk-b")

    assert store.read_profile_api_key("profile-a") == "sk-a"
    assert store.read_profile_api_key("profile-b") == "sk-b"

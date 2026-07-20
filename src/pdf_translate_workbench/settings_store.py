SERVICE = "PDF Translate Workbench"
ACCOUNT = "siliconflow-api-key"
DEFAULT_MODEL = "Qwen/Qwen2.5-7B-Instruct"


class SettingsStore:
    def __init__(self, backend):
        self.backend = backend

    def save_api_key(self, api_key):
        self.backend.set_password(SERVICE, ACCOUNT, api_key.strip())

    def read_api_key(self):
        return self.backend.get_password(SERVICE, ACCOUNT)

    def save_profile_api_key(self, profile_id, api_key):
        self.backend.set_password(SERVICE, self.profile_account(profile_id), api_key.strip())

    def read_profile_api_key(self, profile_id):
        return self.backend.get_password(SERVICE, self.profile_account(profile_id))

    def delete_profile_api_key(self, profile_id):
        try:
            self.backend.delete_password(SERVICE, self.profile_account(profile_id))
        except Exception as error:
            if error.__class__.__name__ != "PasswordDeleteError":
                raise

    @staticmethod
    def profile_account(profile_id):
        return f"{ACCOUNT}:{profile_id}"

    def delete_api_key(self):
        try:
            self.backend.delete_password(SERVICE, ACCOUNT)
        except Exception as error:
            if error.__class__.__name__ != "PasswordDeleteError":
                raise

    def public_settings(self):
        return {"has_api_key": bool(self.read_api_key()), "model": DEFAULT_MODEL}

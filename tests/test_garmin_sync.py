"""Connexion Garmin depuis l'interface : règles de sécurité et enchaînement MFA (client simulé)."""
import pytest

from garmin_viz import garmin_sync


@pytest.mark.parametrize("url,expected", [
    ("http://localhost:8501", True),
    ("http://127.0.0.1:8501/", True),
    ("https://192.168.0.111:8501", True),
    ("http://192.168.0.111:8501", False),   # téléphone en HTTP : mot de passe en clair
    ("http://evil.example", False),
    ("", False),
])
def test_connection_is_safe(url, expected):
    assert garmin_sync.connection_is_safe(url) is expected


class FakeGarmin:
    needs_mfa = False
    calls = []

    def __init__(self, email=None, password=None, **kw):
        self.args = (email, password, kw)
        self.client = self

    def login(self):
        return ("needs_mfa", {"cookies": "x"}) if self.needs_mfa else (None, None)

    def resume_login(self, state, code):
        FakeGarmin.calls.append(("resume", state, code))

    def dump(self, path):
        FakeGarmin.calls.append(("dump", path))


@pytest.fixture(autouse=True)
def tokens(tmp_path, monkeypatch):
    monkeypatch.setattr(garmin_sync, "TOKENS", tmp_path / "tok")
    FakeGarmin.calls = []
    FakeGarmin.needs_mfa = False


def test_login_without_mfa_saves_token():
    assert garmin_sync.start_login("a@b.c", "pw", factory=FakeGarmin) == ("ok", None)
    assert FakeGarmin.calls == [("dump", str(garmin_sync.TOKENS))]


def test_login_with_mfa_then_code():
    FakeGarmin.needs_mfa = True
    status, state = garmin_sync.start_login("a@b.c", "pw", factory=FakeGarmin)
    assert status == "mfa" and FakeGarmin.calls == []   # rien d'enregistré avant le code
    garmin_sync.finish_login(state, " 123456 ", factory=FakeGarmin)
    assert FakeGarmin.calls == [("resume", {"cookies": "x"}, "123456"), ("dump", str(garmin_sync.TOKENS))]

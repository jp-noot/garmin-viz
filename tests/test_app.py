"""L'application démarre sur les données de démonstration."""
import subprocess
import sys
from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


def test_app_runs_on_demo_data(tmp_path, monkeypatch):
    subprocess.run([sys.executable, str(ROOT / "demo" / "make_demo.py"), str(tmp_path)], check=True)
    monkeypatch.setenv("GARMIN_VIZ_DATA", str(tmp_path))
    monkeypatch.setenv("GARMIN_VIZ_DEMO", "1")
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=120).run()
    assert not at.exception
    assert not at.text_input  # aucun champ de chemin dans la démo publique


def test_login_form_hidden_in_demo_and_blocked_when_unsafe(tmp_path, monkeypatch):
    """Démo : aucun formulaire Garmin. Hors démo : formulaire refusé tant que l'URL n'est pas sûre."""
    subprocess.run([sys.executable, str(ROOT / "demo" / "make_demo.py"), str(tmp_path)], check=True)
    monkeypatch.setenv("GARMIN_VIZ_DATA", str(tmp_path))
    monkeypatch.setenv("GARMIN_TOKENS", str(tmp_path / "pas_de_jeton"))
    monkeypatch.setenv("GARMIN_VIZ_DEMO", "1")
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=120).run()
    assert not any("Garmin" in e.label for e in at.sidebar.expander)

    monkeypatch.delenv("GARMIN_VIZ_DEMO")
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=120).run()
    assert not at.exception
    assert any(e.label == "Connexion Garmin" for e in at.sidebar.expander)
    assert not any(t.type == "password" for t in at.sidebar.text_input)  # URL de test non sûre : pas de champ mot de passe

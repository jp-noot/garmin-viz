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

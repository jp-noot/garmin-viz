"""Connexion à Garmin Connect depuis l'interface (e-mail, mot de passe, code MFA) et synchronisation.

Le mot de passe n'est ni écrit sur le disque ni conservé : seul le jeton est enregistré
dans ~/.garminconnect, comme avec `python download.py --email ...`.
"""
import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlparse

TOKENS = Path(os.environ.get("GARMIN_TOKENS", "~/.garminconnect")).expanduser()
ROOT = Path(__file__).resolve().parent.parent
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def connection_is_safe(url: str) -> bool:
    """Le mot de passe ne doit pas circuler en clair : HTTPS, ou navigateur sur la même machine."""
    u = urlparse(url or "")
    return u.scheme == "https" or u.hostname in LOCAL_HOSTS


def has_token() -> bool:
    return TOKENS.exists()


def _factory(factory):
    if factory is not None:
        return factory
    from garminconnect import Garmin
    return Garmin


def _save(garmin) -> None:
    garmin.client.dump(str(TOKENS))
    if TOKENS.is_dir():
        TOKENS.chmod(0o700)


def start_login(email: str, password: str, factory=None):
    """Retourne ("ok", None) ou ("mfa", état) : l'état sert à terminer la connexion avec le code."""
    garmin = _factory(factory)(email, password, return_on_mfa=True)
    status, state = garmin.login()
    if status == "needs_mfa":
        return "mfa", state
    _save(garmin)
    return "ok", None


def finish_login(state, code: str, factory=None) -> None:
    garmin = _factory(factory)()
    garmin.resume_login(state, code.strip())
    _save(garmin)


def sync(out: str, limit: int = 30, timeout: int = 900) -> tuple[bool, str]:
    """Lance download.py (nouvelles activités + VO2max). Retourne (succès, sortie)."""
    r = subprocess.run([sys.executable, "download.py", "--out", out, "--limit", str(limit)],
                       cwd=ROOT, capture_output=True, text=True, timeout=timeout)
    return r.returncode == 0, (r.stdout + r.stderr).strip()

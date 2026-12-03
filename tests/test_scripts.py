"""Scripts shell : syntaxe, portabilité Linux/macOS et arrêt automatique à la fermeture de l'onglet."""
import os
import re
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ["common.sh", "installer.sh", "lancer.sh", "veille.sh", "arreter.sh"]

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="scripts shell (Linux/macOS)")


@pytest.mark.parametrize("name", SCRIPTS)
def test_syntax(name):
    subprocess.run(["bash", "-n", str(ROOT / name)], check=True)


@pytest.mark.parametrize("name", [s for s in SCRIPTS if s != "common.sh"])
def test_no_linux_only_commands_outside_common(name):
    """readlink -f, xdg-open, setsid et ss n'existent pas (ou diffèrent) sous macOS."""
    code = re.sub(r"#.*", "", (ROOT / name).read_text())
    for forbidden in ("readlink -f", "xdg-open", "setsid", r"\bss -"):
        assert not re.search(forbidden, code), f"{name} : {forbidden} réservé à common.sh"


def run_bash(snippet: str, **kw):
    return subprocess.run(["bash", "-c", f". {ROOT}/common.sh; {snippet}"], capture_output=True, text=True, **kw)


def test_find_python_is_recent():
    out = run_bash("find_python").stdout.strip()
    assert out and subprocess.run([out, "-c", "import sys; sys.exit(sys.version_info < (3, 12))"]).returncode == 0


MACOS_NETSTAT = """\
Active Internet connections (including servers)
Proto Recv-Q Send-Q  Local Address          Foreign Address        (state)
tcp4       0      0  127.0.0.1.8501         127.0.0.1.52311        ESTABLISHED
tcp6       0      0  ::1.8501               ::1.52312              ESTABLISHED
tcp4       0      0  127.0.0.1.52311        127.0.0.1.8501         ESTABLISHED
tcp4       0      0  *.8501                 *.*                    LISTEN
tcp4       0      0  127.0.0.1.18501        127.0.0.1.52400        ESTABLISHED
"""


def test_connection_count_parses_macos_netstat():
    out = run_bash("count_established_netstat 8501", input=MACOS_NETSTAT).stdout
    assert out.strip() == "2"  # côté serveur uniquement ; ni LISTEN, ni le port 18501, ni le côté client


def test_veille_stops_server_when_browser_disconnects():
    """Faux serveur « streamlit » sur un port libre : veille.sh doit l'arrêter après la déconnexion."""
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    fake = subprocess.Popen([sys.executable, "-c", (
        "import socket,sys,time\n"
        "s=socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)\n"
        f"s.bind(('127.0.0.1',{port})); s.listen(5); conns=[]\n"
        "while True:\n"
        "    conns.append(s.accept()[0])\n"),
        f"streamlit run app.py --server.port {port}"])  # le texte sert de motif à veille.sh
    watcher = subprocess.Popen([str(ROOT / "veille.sh"), str(port), "4", "40"])
    try:
        time.sleep(1)
        client = socket.create_connection(("127.0.0.1", port))
        time.sleep(8)  # bien au-delà du délai : connecté, donc le serveur doit rester
        assert fake.poll() is None, "arrêté alors que le navigateur était connecté"
        client.close()
        fake.wait(timeout=30)  # veille.sh doit le tuer
        assert fake.returncode != 0
    finally:
        fake.kill()
        watcher.kill()


def test_https_certificate_contains_lan_address(tmp_path):
    """Le certificat auto-signé est créé hors du dépôt, en privé, et couvre localhost et l'adresse du PC."""
    script = ('lan_ip() { echo 192.168.1.50; }; . ./common.sh; lan_ip() { echo 192.168.1.50; }; '
              'ensure_cert && echo "$CERT_FILE" && echo "$KEY_FILE"')
    r = subprocess.run(["bash", "-c", script], cwd=ROOT, capture_output=True, text=True,
                       env={**os.environ, "HOME": str(tmp_path)})
    assert r.returncode == 0, r.stderr
    cert, key = r.stdout.split()
    assert Path(cert).parent == tmp_path / ".garmin-viz"
    assert oct(Path(key).stat().st_mode & 0o777) == "0o600"
    text = subprocess.run(["openssl", "x509", "-in", cert, "-noout", "-text"],
                          capture_output=True, text=True).stdout
    assert "192.168.1.50" in text and "127.0.0.1" in text

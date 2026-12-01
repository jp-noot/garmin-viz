#!/usr/bin/env bash
# Installe garmin-viz : environnement Python, connexion Garmin (facultative) et icône « Garmin Viz ».
# Peut être relancé sans risque.
cd "$(dirname "$(readlink -f "$0")")" || exit 1
DIR="$PWD"

fail() { echo; echo "ERREUR : $1" >&2; exit 1; }

echo "== 1/3 Python et paquets =="
command -v python3 >/dev/null || fail "python3 est introuvable (à installer avec le gestionnaire de paquets)."
python3 -c 'import sys; sys.exit(sys.version_info < (3, 12))' || fail "Python 3.12 ou plus récent est nécessaire."
command -v curl >/dev/null || fail "curl est introuvable (utilisé par lancer.sh)."
[ -x .venv/bin/pip ] || python3 -m venv --clear .venv || fail "impossible de créer .venv (paquet python3-venv installé ?)"
echo "Installation des paquets (quelques minutes la première fois)..."
.venv/bin/pip install -q -r requirements.txt || fail "installation des paquets impossible (réseau ?)"

echo
echo "== 2/3 Compte Garmin =="
if [ -e "${GARMIN_TOKENS:-$HOME/.garminconnect}" ]; then
    echo "Déjà connecté."
elif [ -t 0 ]; then
    read -r -p "E-mail Garmin Connect (Entrée pour passer) : " email
    if [ -n "$email" ]; then
        .venv/bin/python download.py --email "$email" ||
            echo "Connexion échouée. Réessaie plus tard : .venv/bin/python download.py --email TON_MAIL"
    else
        echo "Passé. Pour le faire plus tard : .venv/bin/python download.py --email TON_MAIL"
    fi
else
    echo "Pas de terminal interactif. À faire ensuite : .venv/bin/python download.py --email TON_MAIL"
fi

echo
echo "== 3/3 Icône dans le menu des applications =="
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$APPS" || fail "impossible de créer $APPS"
cat > "$APPS/garmin-viz.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Garmin Viz
Comment=Synchroniser Garmin Connect et ouvrir mes parcours en 3D
Exec="$DIR/lancer.sh"
Path=$DIR
Icon=$DIR/garmin-viz.svg
Terminal=true
Categories=Sports;Utility;
EOF
echo "Icône créée : $APPS/garmin-viz.desktop"

echo
echo "Installation terminée. Lance « Garmin Viz » depuis le menu des applications, ou ./lancer.sh"
echo "(Si tu déplaces ce dossier, relance ./installer.sh.)"

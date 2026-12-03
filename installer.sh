#!/usr/bin/env bash
# Installe garmin-viz (Linux et macOS) : environnement Python, connexion Garmin (facultative)
# et lanceur (icône du menu des applications sous Linux, « Garmin Viz.command » sous macOS).
# Peut être relancé sans risque.
SCRIPT=$0
while [ -L "$SCRIPT" ]; do
    DIR=$(cd "$(dirname "$SCRIPT")" && pwd)
    SCRIPT=$(readlink "$SCRIPT")
    case $SCRIPT in /*) ;; *) SCRIPT=$DIR/$SCRIPT ;; esac
done
cd "$(dirname "$SCRIPT")" || exit 1
DIR="$PWD"
. ./common.sh

fail() { echo; echo "ERREUR : $1" >&2; exit 1; }

echo "== 1/3 Python et paquets =="
command -v curl >/dev/null || fail "curl est introuvable (utilisé par lancer.sh)."
PY=$(find_python) || fail "$(python_help)"
echo "Python : $PY"
[ -x .venv/bin/pip ] || "$PY" -m venv --clear .venv || fail "impossible de créer .venv. $(python_help)"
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
if [ "$OS" = Darwin ]; then
    echo "== 3/3 Lanceur macOS =="
    APPS="$HOME/Applications"
    mkdir -p "$APPS" || fail "impossible de créer $APPS"
    LAUNCHER="$APPS/Garmin Viz.command"
    printf '#!/bin/bash\nexec "%s/lancer.sh"\n' "$DIR" > "$LAUNCHER"
    chmod +x "$LAUNCHER"
    echo "Lanceur créé : $LAUNCHER"
    echo "Double-clique dessus (il s'ouvre dans Terminal), ou glisse-le dans le Dock."
else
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
fi

echo
echo "Installation terminée. Lance « Garmin Viz », ou ./lancer.sh"
echo "(Si tu déplaces ce dossier, relance ./installer.sh.)"

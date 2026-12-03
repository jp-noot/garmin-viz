#!/usr/bin/env bash
# Répare l'environnement Python si besoin, synchronise Garmin, puis ouvre le tableau de bord.
# dossier réel du script, même appelé par un lien symbolique (readlink -f n'existe pas partout sous macOS)
SCRIPT=$0
while [ -L "$SCRIPT" ]; do
    DIR=$(cd "$(dirname "$SCRIPT")" && pwd)
    SCRIPT=$(readlink "$SCRIPT")
    case $SCRIPT in /*) ;; *) SCRIPT=$DIR/$SCRIPT ;; esac
done
cd "$(dirname "$SCRIPT")" || exit 1
. ./common.sh
PORT=8501
LOG=/tmp/garmin-viz.log

fail() {  # garde la fenêtre ouverte pour pouvoir lire l'erreur
    echo
    echo "ERREUR : $1"
    [ -t 0 ] && read -r -p "Appuie sur Entrée pour fermer..."
    exit 1
}

SCHEME=http
SSL_ARGS=()
if [ -n "$GARMIN_VIZ_HTTPS" ]; then  # HTTPS (certificat auto-signé) : requis pour saisir le mot de passe Garmin depuis un téléphone
    command -v openssl >/dev/null || fail "openssl est introuvable (nécessaire pour GARMIN_VIZ_HTTPS=1)."
    ensure_cert || fail "impossible de créer le certificat HTTPS."
    SCHEME=https
    SSL_ARGS=(--server.sslCertFile "$CERT_FILE" --server.sslKeyFile "$KEY_FILE")
fi
URL="$SCHEME://localhost:$PORT"

env_ok() {
    .venv/bin/python -c "import pandas, numpy, fitdecode, gpxpy, plotly, streamlit, garminconnect" 2>/dev/null
}

# Après une mise à jour du système (nouvelle version de Python), .venv ne retrouve plus ses paquets.
if ! env_ok; then
    echo "== Environnement Python absent ou cassé : reconstruction (quelques minutes) =="
    PY=$(find_python) || fail "$(python_help)"
    "$PY" -m venv --clear .venv || fail "impossible de créer .venv"
    .venv/bin/pip install -q -r requirements.txt || fail "installation des paquets impossible (réseau ?)"
    env_ok || fail "les paquets ne s'importent toujours pas"
    echo "Environnement reconstruit."
    echo
fi

echo "== Synchronisation Garmin Connect =="
if ! .venv/bin/python download.py; then
    echo
    echo "La synchro a échoué (voir message ci-dessus). Le tableau de bord s'ouvre quand même"
    echo "avec les activités déjà téléchargées."
fi

echo
echo "== Tableau de bord =="
if curl -sk -o /dev/null "$URL"; then
    echo "Déjà lancé."
else
    detach "$LOG" .venv/bin/streamlit run app.py --server.headless true --server.port "$PORT" \
        --browser.gatherUsageStats false "${SSL_ARGS[@]}"
    for _ in $(seq 1 60); do curl -sk -o /dev/null "$URL" && break; sleep 0.5; done
    curl -sk -o /dev/null "$URL" || { tail -15 "$LOG"; fail "le tableau de bord n'a pas démarré (journal : $LOG)"; }
fi
[ -z "$NO_BROWSER" ] && open_url "$URL"
# Arrêt automatique à la fermeture de l'onglet (désactiver : GARMIN_VIZ_KEEP=1 ./lancer.sh)
if [ -z "$NO_BROWSER" ] && [ -z "$GARMIN_VIZ_KEEP" ] && ! pgrep -f "veille.sh $PORT" >/dev/null; then
    detach /dev/null ./veille.sh "$PORT"
fi
IP=$(lan_ip)
[ -n "$IP" ] && echo "Sur un téléphone du même Wi-Fi : $SCHEME://$IP:$PORT"
echo "Ouvert : $URL   (s'arrête quand tu fermes l'onglet ; ou ./arreter.sh)"
sleep 3

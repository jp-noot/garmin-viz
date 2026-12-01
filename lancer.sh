#!/usr/bin/env bash
# Répare l'environnement Python si besoin, synchronise Garmin, puis ouvre le tableau de bord.
cd "$(dirname "$(readlink -f "$0")")" || exit 1
PORT=8501
URL="http://localhost:$PORT"
LOG=/tmp/garmin-viz.log

fail() {  # garde la fenêtre ouverte pour pouvoir lire l'erreur
    echo
    echo "ERREUR : $1"
    [ -t 0 ] && read -r -p "Appuie sur Entrée pour fermer..."
    exit 1
}

env_ok() {
    .venv/bin/python -c "import pandas, numpy, fitdecode, gpxpy, plotly, streamlit, garminconnect" 2>/dev/null
}

# Après une mise à jour du système (nouvelle version de Python), .venv ne retrouve plus ses paquets.
if ! env_ok; then
    echo "== Environnement Python absent ou cassé : reconstruction (quelques minutes) =="
    python3 -m venv --clear .venv || fail "impossible de créer .venv"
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
if curl -s -o /dev/null "$URL"; then
    echo "Déjà lancé."
else
    setsid nohup .venv/bin/streamlit run app.py --server.headless true --server.port "$PORT" \
        --browser.gatherUsageStats false >"$LOG" 2>&1 &
    for _ in $(seq 1 60); do curl -s -o /dev/null "$URL" && break; sleep 0.5; done
    curl -s -o /dev/null "$URL" || { tail -15 "$LOG"; fail "le tableau de bord n'a pas démarré (journal : $LOG)"; }
fi
[ -z "$NO_BROWSER" ] && xdg-open "$URL" >/dev/null 2>&1
# Arrêt automatique à la fermeture de l'onglet (désactiver : GARMIN_VIZ_KEEP=1 ./lancer.sh)
if [ -z "$NO_BROWSER" ] && [ -z "$GARMIN_VIZ_KEEP" ] && ! pgrep -f "veille.sh $PORT" >/dev/null; then
    setsid nohup ./veille.sh "$PORT" >/dev/null 2>&1 &
fi
echo "Ouvert : $URL   (s'arrête quand tu fermes l'onglet ; ou ./arreter.sh)"
sleep 3

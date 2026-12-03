#!/usr/bin/env bash
# Arrête le tableau de bord quand le navigateur n'est plus connecté (onglet fermé).
# Lancé automatiquement par lancer.sh.   Usage : veille.sh [port] [délai_s] [attente_première_connexion_s]
cd "$(dirname "$0")" || exit 1
. ./common.sh
PORT="${1:-8501}"; GRACE="${2:-20}"; FIRST="${3:-180}"
[ "$(connection_count "$PORT")" -ge 0 ] || exit 0   # impossible de mesurer : pas d'arrêt automatique
PATTERN="streamlit run app.py .*--server.port $PORT"
seen=0; idle=0
while sleep 2; do
    pgrep -f "$PATTERN" >/dev/null || exit 0                      # serveur déjà arrêté
    if [ "$(connection_count "$PORT")" -gt 0 ]; then
        seen=1; idle=0
    else
        idle=$((idle + 2))
    fi
    limit=$GRACE; [ "$seen" = 0 ] && limit=$FIRST
    if [ "$idle" -ge "$limit" ]; then pkill -f "$PATTERN"; exit 0; fi
done

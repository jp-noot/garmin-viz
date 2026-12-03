# Fonctions communes à installer.sh, lancer.sh et veille.sh (Linux et macOS).
# Compatible avec le bash 3.2 de macOS : à charger avec  . ./common.sh
OS=$(uname -s)

# Homebrew n'est pas toujours dans le PATH d'un script (Apple Silicon : /opt/homebrew)
[ "$OS" = Darwin ] && PATH="$PATH:/opt/homebrew/bin:/usr/local/bin"

# Affiche le premier Python >= 3.12 trouvé (le python3 du système macOS est trop ancien).
find_python() {
    local c p
    for c in python3.15 python3.14 python3.13 python3.12 python3 python; do
        p=$(command -v "$c") || continue
        if "$p" -c 'import sys; sys.exit(sys.version_info < (3, 12))' 2>/dev/null; then
            echo "$p"
            return 0
        fi
    done
    return 1
}

python_help() {
    if [ "$OS" = Darwin ]; then
        echo "Installe Python 3.12 ou plus récent : « brew install python » (https://brew.sh) ou https://www.python.org/downloads/"
    else
        echo "Installe Python 3.12 ou plus récent (et le paquet venv, ex. python3-venv sous Debian/Ubuntu)."
    fi
}

open_url() {
    if [ "$OS" = Darwin ]; then open "$1"; else xdg-open "$1"; fi >/dev/null 2>&1
}

# Lance une commande détachée du terminal :  detach FICHIER_JOURNAL commande args...
detach() {
    local log=$1
    shift
    if command -v setsid >/dev/null 2>&1; then
        setsid nohup "$@" >"$log" 2>&1 </dev/null &
    else  # macOS n'a pas setsid
        nohup "$@" >"$log" 2>&1 </dev/null &
    fi
}

# Nombre de connexions TCP établies vers le port local $1 (-1 si on ne sait pas le mesurer).
count_established_netstat() {  # lit « netstat -an -p tcp » (format macOS) sur l'entrée standard
    awk -v p="$1" '$NF == "ESTABLISHED" && $4 ~ ("[.:]" p "$") { n++ } END { print n + 0 }'
}

connection_count() {
    if command -v ss >/dev/null 2>&1; then
        ss -Htn state established "( sport = :$1 )" 2>/dev/null | awk 'END { print NR }'
    elif command -v netstat >/dev/null 2>&1; then
        netstat -an -p tcp 2>/dev/null | count_established_netstat "$1"
    else
        echo -1
    fi
}

lan_ip() {  # adresse du PC sur le réseau local (pour ouvrir l'app depuis un téléphone)
    if command -v ipconfig >/dev/null 2>&1 && [ "$(uname)" = Darwin ]; then
        ipconfig getifaddr en0 2>/dev/null || ipconfig getifaddr en1 2>/dev/null
    else
        hostname -I 2>/dev/null | awk '{print $1}'
    fi
}

ensure_cert() {  # certificat auto-signé pour HTTPS en réseau local ; renseigne CERT_FILE et KEY_FILE
    local dir="$HOME/.garmin-viz" ip
    ip=$(lan_ip)
    mkdir -p "$dir" && chmod 700 "$dir"
    # régénéré si l'adresse du PC a changé (le certificat doit la contenir)
    if [ ! -f "$dir/cert.pem" ] || [ "$(cat "$dir/cert.ip" 2>/dev/null)" != "$ip" ]; then
        local san="DNS:localhost,IP:127.0.0.1"
        [ -n "$ip" ] && san="$san,IP:$ip"
        openssl req -x509 -newkey rsa:2048 -nodes -days 825 -subj "/CN=garmin-viz" \
            -addext "subjectAltName=$san" -keyout "$dir/key.pem" -out "$dir/cert.pem" 2>/dev/null || return 1
        chmod 600 "$dir/key.pem"
        printf '%s' "$ip" > "$dir/cert.ip"
    fi
    CERT_FILE=$dir/cert.pem; KEY_FILE=$dir/key.pem
}

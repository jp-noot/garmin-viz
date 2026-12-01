# garmin-viz

Tableau de bord perso pour les données Garmin : historique des séances avec filtre par sport, carte **relief 3D**
avec survol animé (point + trait parcouru + compteur en direct), statistiques (vitesse, FC, zones,
allure par km) et évolution du **VO2max**.

## Prérequis
- **Linux** : `lancer.sh` et `arreter.sh` sont des scripts shell qui utilisent `setsid`, `xdg-open`, `pkill`
  et `curl`. Développé sous Fedora. Sur macOS ou Windows ils ne sont pas prévus : lancer les commandes
  Python à la main (non testé).
- **Python 3.12 ou plus récent** (exigé par `garminconnect`), avec le module `venv`. Testé avec Python 3.15.
- **git** et une connexion internet (synchro Garmin, fonds de carte et relief).
- Un compte **Garmin Connect** pour la synchro automatique (pas nécessaire avec des fichiers `.fit/.gpx`).

## Installation
    git clone https://github.com/jp-noot/garmin-viz.git
    cd garmin-viz
    python3 -m venv .venv
    source .venv/bin/activate          # Windows : .venv\Scripts\activate
    pip install -r requirements.txt

Les commandes `python` ci-dessous se lancent avec cet environnement activé, depuis le dossier du projet.

## Connecter son compte Garmin
La synchro utilise `garminconnect`, une API **non officielle** : elle peut cesser de fonctionner
si Garmin modifie son service.

1. La première fois, dans un terminal (le mot de passe et le code MFA éventuel sont demandés) :

        python download.py --email TON_MAIL

2. Un jeton est enregistré dans `~/.garminconnect`. Ensuite, plus rien à saisir :

        python download.py              # vérifie les 30 dernières activités
        python download.py --limit 200  # remonte plus loin dans l'historique

Les activités vont dans `data/activities/`, avec l'historique VO2max des 12 derniers mois.
Si le jeton n'est plus valide, relancer l'étape 1.
Ne partage jamais le dossier `~/.garminconnect` : il donne accès au compte.

## Sans synchro
- **Export complet** Garmin (garmin.com/account/datamanagement) : décompresser dans `data/`,
  puis `python extract_export.py` pour extraire les `.fit`. Évite de mélanger avec la synchro (doublons).
- **USB** : copier `GARMIN/Activity/*.fit` de la montre dans `data/activities/`. Les `.gpx` sont lus aussi.

## Lancer
    ./lancer.sh        # répare .venv si besoin, synchronise, démarre l'appli et ouvre le navigateur
    ./arreter.sh       # arrête l'appli
L'appli s'ouvre sur http://localhost:8501. Sans les scripts : `streamlit run app.py`.
Une icône de lancement (`.desktop`) peut pointer sur `lancer.sh`.

## Organisation
- `garmin_viz/loader.py` : lecture FIT/GPX -> DataFrame
- `garmin_viz/stats.py`, `plots.py`, `vo2max.py` : calculs et graphiques
- `garmin_viz/terrain.py` : carte 3D MapLibre (relief AWS, fonds Esri/OSM/OpenTopoMap)
- `app.py` : interface Streamlit
- `download.py` : synchro Garmin Connect ; `extract_export.py` : extraction de l'export complet
- `lancer.sh`, `arreter.sh` : démarrage et arrêt (Linux)

## Confidentialité
`data/` (traces GPS, export Garmin), les cartes générées et les fichiers `.fit/.gpx` sont exclus de git.
Ne jamais committer de données issues de l'export.

- Le serveur Streamlit écoute par défaut sur toutes les interfaces réseau : d'autres appareils peuvent
  accéder au tableau de bord si le pare-feu le permet. Pour le limiter à ton ordinateur :
  `streamlit run app.py --server.address localhost` (ou ajouter cette option dans `lancer.sh`).
- La carte charge ses fonds et son relief chez des services tiers (AWS, Esri, OSM, OpenTopoMap), qui
  voient donc les zones affichées.

## Licence
MIT, voir [LICENSE](LICENSE).

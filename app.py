"""Tableau de bord : streamlit run app.py"""
import hashlib
import os
from pathlib import Path

import pandas as pd
import streamlit as st

from garmin_viz import garmin_sync, plots, predictions, stats, vo2max
from garmin_viz.terrain import terrain_map_html
from garmin_viz.loader import activity_sport, list_activities, load_activity

STATIC = Path(__file__).parent / "static"
STATIC.mkdir(exist_ok=True)
DATA = os.environ.get("GARMIN_VIZ_DATA", "data")
# Démo publique : données synthétiques, et pas de champ permettant de parcourir les dossiers du serveur.
DEMO = os.environ.get("GARMIN_VIZ_DEMO") == "1"

st.set_page_config(page_title="Garmin Viz", layout="wide")
# Téléphone : marges réduites, titre plus petit, carte plus basse (iframe 720 px => 75 % de la hauteur d'écran)
st.markdown("""<style>
@media (max-width: 640px) {
  .block-container { padding: 3rem 0.6rem 1rem; }
  h1 { font-size: 1.6rem; }
  iframe { height: 75vh !important; }
}
</style>""", unsafe_allow_html=True)
st.title("Mes activités Garmin")

if DEMO:
    st.info("Démonstration : les parcours et les mesures affichés sont fictifs (générés par un script).")
    folder = f"{DATA}/activities"
else:
    folder = st.sidebar.text_input("Dossier des activités (.fit / .gpx)", f"{DATA}/activities")
hr_max = st.sidebar.number_input("FC max", 120, 230, 190)
hr_rest = st.sidebar.number_input("FC repos", 30, 100, 60)
metric = st.sidebar.selectbox("Couleur de la trace", list(plots.METRICS), format_func=lambda m: plots.METRICS[m][0])
basemap = st.sidebar.selectbox("Fond de carte", ["Satellite", "Plan OSM", "Topo"])
relief = st.sidebar.slider("Relief du terrain", 1.0, 3.0, 1.5, 0.1)
exag = st.sidebar.slider("Exagération du relief", 1.0, 10.0, 3.0)

if not DEMO:
    with st.sidebar.expander("Connexion Garmin", expanded=not garmin_sync.has_token()):
        if not garmin_sync.connection_is_safe(st.context.url):
            st.warning("Connexion désactivée : le mot de passe passerait en clair sur le réseau. "
                       "Lance `GARMIN_VIZ_HTTPS=1 ./lancer.sh` (HTTPS), ou ouvre l'app sur le PC (localhost).")
        else:
            if "garmin_mfa" in st.session_state:
                with st.form("garmin_mfa_form"):
                    code = st.text_input("Code MFA reçu par Garmin", max_chars=10)
                    if st.form_submit_button("Valider"):
                        try:
                            garmin_sync.finish_login(st.session_state.pop("garmin_mfa"), code)
                            st.rerun()
                        except Exception as e:
                            st.error(f"Échec : {e}")
            else:
                with st.form("garmin_login_form", clear_on_submit=True):
                    email = st.text_input("E-mail Garmin")
                    pwd = st.text_input("Mot de passe", type="password")
                    if st.form_submit_button("Se connecter"):
                        try:
                            status, state = garmin_sync.start_login(email, pwd)
                            if status == "mfa":
                                st.session_state["garmin_mfa"] = state
                            st.rerun()
                        except Exception as e:
                            st.error(f"Échec : {e}")
            if garmin_sync.has_token():
                st.caption("Compte connecté (jeton enregistré sur ce PC).")
                if st.button("Synchroniser maintenant"):
                    with st.spinner("Synchronisation..."):
                        ok, log = garmin_sync.sync(folder)
                    (st.success if ok else st.error)(log.splitlines()[-1] if log else "Terminé")
                    if ok:
                        st.rerun()

files = list_activities(folder)
if not files:
    st.info(f"Aucun fichier .fit/.gpx dans « {folder} ». Copie tes activités dedans.")
    st.stop()



@st.cache_data
def get(p, _mtime=0):
    return load_activity(p)


@st.cache_data
def build_history(paths_mtimes):
    rows = []
    for p, m in paths_mtimes:
        try:
            rows.append({**stats.history_row(get(p, m), Path(p).name), "sport": activity_sport(p)})
        except Exception:  # fichier FIT sans activité (réglages, suivi quotidien...)
            continue
    return pd.DataFrame(rows).sort_values("date").reset_index(drop=True) if rows else pd.DataFrame()


hist = build_history(tuple((str(p), p.stat().st_mtime) for p in files))
if hist.empty:
    st.info("Aucune activité exploitable (avec points GPS/temps) dans ce dossier.")
    st.stop()

@st.cache_data
def estimate_vo2(paths_mtimes, hr_max, hr_rest):
    rows = []
    for p, m in paths_mtimes:
        d = get(p, m)
        value, minutes = vo2max.from_heart_rate(d, hr_max, hr_rest)
        rows.append({"date": d["time"].iloc[0].tz_convert(None).normalize(), "fc": value,
                     "minutes": minutes, "vdot": vo2max.vdot(d)})
    return pd.DataFrame(rows).sort_values("date")


@st.cache_data
def best_efforts(paths_mtimes):
    """{distance_m: meilleur temps en s} sur l'ensemble des courses."""
    out = {}
    for dist in predictions.EFFORT_DISTANCES:
        times = [predictions.best_time(get(p, m), dist) for p, m in paths_mtimes]
        times = [t for t in times if t == t]
        if times:
            out[dist] = min(times)
    return out


is_run = hist.sport.isin(["Course à pied", "Trail"])  # avant le filtre par sport
runs, hist_runs_km = hist[is_run].fichier, hist[is_run].distance_km

ALL = "Tous les sports"
PACE_SPORTS = {"Course à pied", "Trail", "Marche", "Randonnée"}  # affichés en min/km
sport = st.sidebar.selectbox("Sport", [ALL] + sorted(hist.sport.unique()))
if sport != ALL:
    hist = hist[hist.sport == sport].reset_index(drop=True)


def describe(r):
    """Libellé court d'une séance, adapté au sport."""
    txt = f"{r.date:%d/%m/%Y %H:%M} · {r.sport}"
    if r.distance_km != r.distance_km:  # pas de distance
        return f"{txt} · {r.duree_min:.0f} min"
    txt += f" · {r.distance_km:g} km"
    if r.sport in PACE_SPORTS:
        return f"{txt} · {stats.pace_label(r.allure_min_km)}/km"
    return f"{txt} · {r.vitesse_kmh:.1f} km/h"


by_name = {p.name: p for p in files}
ordered = hist.sort_values("date", ascending=False)
labels = {r.fichier: describe(r) for r in ordered.itertuples()}
names = list(ordered.fichier)
if st.session_state.get("act") not in names:
    st.session_state["act"] = names[0]  # la plus récente par défaut


def pick_from_table():
    """Clic sur une ligne de l'historique -> sélectionne cette sortie."""
    rows = st.session_state["hist_table"]["selection"]["rows"]
    if rows:
        st.session_state["act"] = st.session_state["hist_names"][rows[0]]


name = st.selectbox("Séance affichée dans les onglets Carte, Trace et Statistiques",
                    names, format_func=labels.get, key="act")
path = by_name[name]

df = get(str(path), path.stat().st_mtime)
tabhist, tabmap, tab3d, tabstats, tabvo2, tabpred = st.tabs(["Historique", "Carte relief 3D", "Trace 3D", "Statistiques", "VO2max", "Prédictions"])

with tabhist:
    h = hist
    has_dist = h.distance_km.notna().any()
    pace = sport in PACE_SPORTS
    single = sport != ALL
    a, b, c, d = st.columns(4)
    a.metric("Séances", len(h))
    b.metric("Distance totale", f"{h.distance_km.sum():.1f} km" if has_dist else "-")
    c.metric("Temps total", f"{int(h.duree_min.sum() // 60)}h{int(h.duree_min.sum() % 60):02d}")
    # moyenne pondérée : temps total / distance totale (n'a de sens que pour un seul sport)
    moving = h[h.distance_km.notna()]
    if single and has_dist and pace:
        d.metric("Allure moyenne", stats.pace_label(moving.duree_min.sum() / moving.distance_km.sum()) + " /km")
    elif single and has_dist:
        d.metric("Vitesse moyenne", f"{moving.distance_km.sum() / moving.duree_min.sum() * 60:.1f} km/h")
    else:
        d.metric("FC moyenne", f"{h.fc_moy.mean():.0f} bpm" if h.fc_moy.notna().any() else "-")
    if len(h) > 1:
        c1, c2 = st.columns(2)
        c3, c4 = st.columns(2)
        if single and has_dist:
            c1.plotly_chart(plots.history_distance(h), width="stretch")
            c2.plotly_chart(plots.history_pace(h) if pace else plots.history_speed(h), width="stretch")
            c4.plotly_chart(plots.history_weekly(h), width="stretch")
        else:  # plusieurs sports, ou sport sans distance : on compare les durées
            c1.plotly_chart(plots.history_duration(h), width="stretch")
            c2.plotly_chart(plots.history_weekly(h, "duree_min", "Minutes d'activité par semaine", "min"),
                            width="stretch")
            if has_dist:
                c4.plotly_chart(plots.history_weekly(h), width="stretch")
        c3.plotly_chart(plots.history_hr(h), width="stretch")
    st.subheader("Toutes mes séances")
    table = h.sort_values("date", ascending=False).assign(
        allure=lambda x: [stats.pace_label(m) if s in PACE_SPORTS else "-" for m, s in zip(x.allure_min_km, x.sport)])
    st.session_state["hist_names"] = list(table.fichier)
    st.caption("Clique sur une ligne pour afficher cette sortie sur la carte 3D, la trace et les statistiques.")
    st.dataframe(
        table[["date", "sport", "distance_km", "duree_min", "allure", "vitesse_kmh", "fc_moy", "fc_max", "denivele_pos_m"]],
        hide_index=True, width="stretch", key="hist_table", on_select=pick_from_table,
        selection_mode="single-row",
        column_config={
            "date": st.column_config.DatetimeColumn("Date", format="DD/MM/YYYY HH:mm"), "sport": "Sport",
            "distance_km": "Distance (km)", "duree_min": "Durée (min)", "allure": "Allure (/km)",
            "vitesse_kmh": "Vitesse (km/h)", "fc_moy": "FC moy", "fc_max": "FC max", "denivele_pos_m": "D+ (m)"})
    if st.checkbox("Afficher toutes les sorties sur une carte (celles avec GPS)"):
        tracks = [(f"{r.date:%d/%m %H:%M} · {r.sport}", get(str(by_name[r.fichier]), by_name[r.fichier].stat().st_mtime))
                  for r in h.sort_values("date").itertuples()]
        st.plotly_chart(plots.all_tracks_map(tracks), width="stretch")

with tabmap:
    st.markdown(f"**Séance : {labels[name]}**")
    if df["lat"].notna().any():
        html = terrain_map_html(df, metric, basemap, relief)
        # La carte est servie comme une vraie page (URL propre) plutôt qu'en iframe "srcdoc" :
        # certains navigateurs (Firefox) y bloquent les Web Workers de MapLibre -> pas de tracé.
        key = hashlib.md5(html.encode()).hexdigest()[:10]
        page = STATIC / f"carte_{key}.html"
        if not page.exists():
            # garde les plus récentes : plusieurs visiteurs peuvent afficher des cartes différentes
            olds = sorted(STATIC.glob("carte_*.html"), key=lambda f: f.stat().st_mtime, reverse=True)
            for old in olds[50 if DEMO else 0:]:
                old.unlink(missing_ok=True)
            page.write_text(html, encoding="utf-8")
        url = f"/app/static/{page.name}"
        st.iframe(url, height=720)
        c1, c2 = st.columns(2)
        c1.link_button("Ouvrir dans un onglet", url)
        c2.download_button("Télécharger la carte (HTML autonome)", html,
                           file_name=f"{path.stem}_carte.html", mime="text/html")
        st.caption("Clic droit + glisser (ou Ctrl + glisser) pour pivoter / incliner. Molette pour zoomer.")
    else:
        st.warning("Pas de GPS dans cette activité (indoor ?).")

with tab3d:
    st.markdown(f"**Séance : {labels[name]}**")
    if df["lat"].notna().any():
        st.plotly_chart(plots.track_3d(df, metric, exag), width="stretch")
    else:
        st.warning("Pas de GPS dans cette activité (indoor ?).")

with tabstats:
    st.markdown(f"**Séance : {labels[name]}**")
    s = stats.summary(df)
    cols = st.columns(4)
    for i, (k, v) in enumerate(s.items()):
        cols[i % 4].metric(k, v if v is not None else "-")
    st.plotly_chart(plots.timeseries(df), width="stretch")
    if df["hr"].notna().any():
        st.plotly_chart(plots.zones_bar(stats.hr_zones(df, hr_max)), width="stretch")
    if df["distance"].max() > 0:
        st.subheader("Allure par km")
        st.dataframe(stats.km_splits(df), hide_index=True)

with tabvo2:
    export = DATA if DEMO else st.text_input("Dossier de l'export Garmin (zip décompressé)", DATA)
    garmin = vo2max.load_vo2max(export)
    garmin = garmin[garmin.sport.str.upper() == "RUNNING"]
    est = estimate_vo2(tuple((str(by_name[f]), by_name[f].stat().st_mtime) for f in runs),
                       hr_max, hr_rest) if len(runs) else pd.DataFrame(columns=["date", "fc", "minutes", "vdot"])

    names_ = {"garmin": "Garmin", "fc": "Calcul FC + allure", "vdot": "VDOT (performance)"}
    series = [garmin[["date", "vo2max"]].assign(source=names_["garmin"])]
    series += [est[["date", k]].rename(columns={k: "vo2max"}).assign(source=names_[k]) for k in ("fc", "vdot")]
    # tendance : médiane des 5 dernières courses exploitables (3 minimum), insensible à une séance atypique
    valid = est.dropna(subset=["fc"])
    series.append(valid[["date"]].assign(vo2max=valid.fc.rolling(5, min_periods=3).median(),
                                         source="Médiane 5 courses (FC + allure)"))
    series = [x.dropna() for x in series]
    series = [x for x in series if len(x)]
    if not series:
        st.info("Pas encore de course à pied exploitable ni de valeur Garmin.")
    else:
        st.plotly_chart(plots.vo2_line(pd.concat(series).sort_values("date")), width="stretch")
        table = est.merge(garmin[["date", "vo2max"]], on="date", how="left")
        table["ecart"] = table.fc - table.vo2max
        st.dataframe(
            table.sort_values("date", ascending=False)[["date", "fc", "minutes", "vdot", "vo2max", "ecart"]],
            hide_index=True, width="stretch",
            column_config={
                "date": st.column_config.DateColumn("Date", format="DD/MM/YYYY"),
                "fc": st.column_config.NumberColumn(names_["fc"], format="%.1f"),
                "minutes": "Minutes utilisées",
                "vdot": st.column_config.NumberColumn(names_["vdot"], format="%.1f"),
                "vo2max": st.column_config.NumberColumn(names_["garmin"], format="%.1f"),
                "ecart": st.column_config.NumberColumn("Écart FC − Garmin", format="%+.1f")})
    st.caption("Estimations, pas une mesure en laboratoire. Le calcul « FC + allure » dépend beaucoup de la "
               "FC max et de la FC repos (barre latérale). Le VDOT sous-estime la VO2max si la séance "
               "n'était pas courue à fond. La médiane des 5 dernières courses montre la tendance.")

with tabpred:
    if not len(runs):
        st.info("Il faut au moins une course à pied pour faire une prédiction.")
    else:
        efforts = best_efforts(tuple((str(by_name[f]), by_name[f].stat().st_mtime) for f in runs))
        fc = est.fc.dropna().tail(5)
        level = fc.median() if len(fc) >= 3 else float("nan")  # même règle que la courbe de médiane
        rows = []
        for label, dist in predictions.TARGETS.items():
            prudent, potential = predictions.riegel(efforts, dist), predictions.daniels(level, dist)
            rows.append({"Distance": label,
                         "Prudent (Riegel)": predictions.fmt_time(prudent),
                         "Potentiel (Daniels)": predictions.fmt_time(potential)})
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        if efforts:
            st.caption("Meilleurs efforts enregistrés : " + " · ".join(
                f"{d / 1000:g} km en {predictions.fmt_time(t)}" for d, t in efforts.items()))
        longest = hist_runs_km.max()
        st.caption(("VO2max utilisée pour le potentiel : "
                    f"{level:.1f} (médiane des 5 dernières courses). " if level == level else
                    "Potentiel indisponible : il faut 3 courses avec une VO2max calculée. ")
                   + f"Au-delà de ta plus longue sortie ({longest:.1f} km), l'extrapolation est fragile. "
                     "« Prudent » suppose que tes meilleurs efforts étaient proches du maximum ; un test "
                     "chronométré à fond rend les deux colonnes plus fiables.")

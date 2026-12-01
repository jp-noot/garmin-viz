"""VO2max : estimation à partir des séances, et lecture des valeurs Garmin (fichiers JSON).

Deux estimations indépendantes de Garmin, pour la course à pied (ml/kg/min) :
- from_heart_rate : coût en O2 de l'allure (équation ACSM) rapporté à la part de réserve cardiaque
  utilisée (%FCR ≈ %VO2R, Swain), minute par minute ; on garde la médiane.
- vdot : formule de Daniels & Gilbert sur le meilleur effort de 10 à 60 min. C'est un plancher
  si aucune séance n'a été courue à fond.

Valeurs Garmin :

Dans l'export : DI_CONNECT/DI-Connect-Metrics/MetricsMaxMetData_*.json
(la structure varie selon les versions : on cherche donc les clés de façon tolérante).
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

WARMUP_S = 360       # la FC n'est pas stabilisée au début
MIN_SPEED = 1.9      # m/s (~6,8 km/h) : en dessous, l'équation de course ne s'applique pas
MIN_MINUTES = 5      # nombre de minutes exploitables pour donner une estimation


def _per_second(df: pd.DataFrame) -> pd.DataFrame:
    """Rééchantillonne à 1 Hz ; les trous de plus de ~15 s (pauses) restent vides."""
    d = df.dropna(subset=["time"]).drop_duplicates("time").set_index("time")
    d = d[["hr", "speed", "alt", "distance"]].astype(float).resample("1s").mean()
    return d.interpolate(limit=15, limit_area="inside")


def from_heart_rate(df: pd.DataFrame, hr_max: float, hr_rest: float):
    """(VO2max estimé, nombre de minutes utilisées) ; (nan, n) si pas assez de données."""
    d = _per_second(df).iloc[WARMUP_S:]
    values = []
    for i in range(0, len(d) - 59, 60):
        m = d.iloc[i:i + 60]
        if m[["hr", "speed", "distance"]].isna().sum().max() > 5 or m["speed"].min() < MIN_SPEED:
            continue
        speed = m["speed"].mean()
        reserve = (m["hr"].mean() - hr_rest) / (hr_max - hr_rest)
        if not 0.5 <= reserve <= 0.95:  # hors de la zone où la relation reste à peu près linéaire
            continue
        grade = 0.0
        alt = m["alt"].dropna()
        run = m["distance"].dropna()
        if len(alt) > 1 and run.iloc[-1] > run.iloc[0]:
            ends = min(10, len(alt) // 2)
            grade = (alt.iloc[-ends:].mean() - alt.iloc[:ends].mean()) / (run.iloc[-1] - run.iloc[0])
        if grade < -0.02:  # l'équation ne vaut pas en descente
            continue
        v = speed * 60  # m/min
        vo2 = 3.5 + 0.2 * v + 0.9 * v * min(max(grade, 0.0), 0.10)
        values.append((vo2 - 3.5) / reserve + 3.5)
    if len(values) < MIN_MINUTES:
        return np.nan, len(values)
    return float(np.median(values)), len(values)


def daniels_vdot(distance: float, minutes: float) -> float:
    """VDOT (Daniels & Gilbert) pour `distance` mètres courus à fond en `minutes`."""
    v = distance / minutes  # m/min
    vo2 = -4.60 + 0.182258 * v + 0.000104 * v**2
    share = 0.8 + 0.1894393 * np.exp(-0.012778 * minutes) + 0.2989558 * np.exp(-0.1932605 * minutes)
    return float(vo2 / share)


def vdot(df: pd.DataFrame) -> float:
    """VDOT de Daniels sur le meilleur effort de 10 à 60 min (temps écoulé, pauses comprises)."""
    dist = df.dropna(subset=["time", "distance"]).drop_duplicates("time").set_index("time")["distance"]
    dist = dist.astype(float).resample("1s").mean().interpolate()
    best = np.nan
    for minutes in range(10, 61):
        covered = dist.diff(minutes * 60).max()
        if not covered > 0:
            continue
        best = np.nanmax([best, daniels_vdot(covered, minutes)])
    return float(best)


def _walk(obj):
    if isinstance(obj, dict):
        yield obj
        for v in obj.values():
            yield from _walk(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _walk(v)


def load_vo2max(export_folder) -> pd.DataFrame:
    rows = []
    for f in Path(export_folder).rglob("MetricsMaxMetData*.json"):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for d in _walk(data):
            precise = d.get("vo2MaxPreciseValue")  # fourni par l'API (ex. 46.3), absent de l'export (46)
            val = precise or d.get("vo2MaxValue") or d.get("vo2Max")
            date = d.get("calendarDate") or d.get("updateTimestamp") or d.get("date")
            if val and date:
                rows.append({"date": date, "vo2max": float(val),
                             "sport": d.get("sport") or "RUNNING", "precise": bool(precise)})
    if not rows:
        return pd.DataFrame(columns=["date", "vo2max", "sport"])
    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["date"], utc=True, errors="coerce").dt.tz_localize(None)
    df = df.dropna(subset=["date"]).sort_values("precise", ascending=False)  # préfère la valeur précise
    df["date"] = df["date"].dt.normalize()
    return (df.drop_duplicates(["date", "sport"]).drop(columns="precise")
              .sort_values("date").reset_index(drop=True))

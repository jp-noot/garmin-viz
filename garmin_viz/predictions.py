"""Prédictions de temps de course (5 km, 10 km, semi-marathon).

- riegel : t2 = t1 * (d2 / d1) ** 1.06, à partir des meilleurs efforts enregistrés (prudent si
  aucune séance n'a été courue à fond) ;
- daniels : temps correspondant à une VO2max donnée (formule de Daniels & Gilbert).
"""
import numpy as np
import pandas as pd

from .vo2max import daniels_vdot

TARGETS = {"5 km": 5000.0, "10 km": 10000.0, "Semi-marathon": 21097.5}
EFFORT_DISTANCES = (3000.0, 5000.0, 10000.0)
RIEGEL_EXPONENT = 1.06


def best_time(df: pd.DataFrame, distance: float) -> float:
    """Meilleur temps (s) pour couvrir `distance` m dans une séance ; nan si séance trop courte."""
    d = df.dropna(subset=["time", "distance"]).drop_duplicates("time")
    if len(d) < 2:
        return np.nan
    t = (d["time"] - d["time"].iloc[0]).dt.total_seconds().to_numpy()
    x = np.maximum.accumulate(d["distance"].to_numpy(float))
    starts = x + distance <= x[-1]
    if not starts.any():
        return np.nan
    # instant (interpolé) où la distance voulue est atteinte depuis chaque point de départ
    ends = np.interp(x[starts] + distance, x, t)
    return float((ends - t[starts]).min())


def riegel(efforts: dict, target: float) -> float:
    """Temps prédit (s) : le plus rapide parmi les extrapolations des efforts {distance_m: temps_s}."""
    times = [t * (target / d) ** RIEGEL_EXPONENT for d, t in efforts.items() if t > 0]
    return min(times) if times else np.nan


def daniels(vo2max: float, distance: float) -> float:
    """Temps (s) pour `distance` m à la VO2max donnée (recherche par dichotomie)."""
    if not vo2max > 0:
        return np.nan
    low, high = distance / 8.0, distance / 1.0  # entre 8 m/s et 1 m/s
    for _ in range(60):
        mid = (low + high) / 2
        if daniels_vdot(distance, mid / 60) > vo2max:  # trop rapide pour ce niveau
            low = mid
        else:
            high = mid
    return (low + high) / 2


def fmt_time(seconds: float) -> str:
    if seconds != seconds:
        return "-"
    h, rest = divmod(int(round(seconds)), 3600)
    m, s = divmod(rest, 60)
    return f"{h}h{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"

"""Génère des données de démonstration ENTIÈREMENT FICTIVES (aucune donnée réelle).

    python demo/make_demo.py [dossier_sortie]

Crée <sortie>/activities/*.gpx et une série de VO2max fictive.
"""
import json
import math
import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

CENTER = (45.8326, 6.8652)  # massif du Mont-Blanc : lieu public choisi pour le relief
STEP_S = 5


def activity(seed: int, start: datetime) -> str:
    rng = random.Random(seed)
    km = rng.uniform(6, 12)
    speed = rng.uniform(2.6, 3.2)  # m/s
    radius = km * 1000 / (2 * math.pi)
    n = int(km * 1000 / speed / STEP_S)
    points, angle0 = [], rng.uniform(0, 2 * math.pi)
    for i in range(n + 1):
        a = angle0 + 2 * math.pi * i / n
        r = radius * (1 + 0.15 * math.sin(3 * a))
        lat = CENTER[0] + r * math.sin(a) / 111_320
        lon = CENTER[1] + r * math.cos(a) / (111_320 * math.cos(math.radians(CENTER[0])))
        alt = 1200 + 40 * math.sin(a) + 8 * math.sin(5 * a)
        warm = min(1.0, i * STEP_S / 300)
        hr = 110 + warm * (38 + 8 * (speed - 2.6) / 0.6) + rng.gauss(0, 2)
        t = start + timedelta(seconds=i * STEP_S)
        points.append(
            f'<trkpt lat="{lat:.6f}" lon="{lon:.6f}"><ele>{alt:.1f}</ele><time>{t:%Y-%m-%dT%H:%M:%SZ}</time>'
            f"<extensions><hr>{hr:.0f}</hr><cad>{rng.randint(80, 88)}</cad></extensions></trkpt>")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<gpx version="1.1" creator="garmin-viz demo">'
            "<trk><type>running</type><trkseg>\n" + "\n".join(points) + "\n</trkseg></trk></gpx>\n")


def main(out: str = "demo_data") -> None:
    acts = Path(out) / "activities"
    acts.mkdir(parents=True, exist_ok=True)
    metrics = []
    first = datetime(2026, 1, 5, 8, 0, tzinfo=timezone.utc)
    for i in range(8):
        start = first + timedelta(days=4 * i)
        (acts / f"demo_{i + 1:02d}.gpx").write_text(activity(i, start), encoding="utf-8")
        metrics.append({"calendarDate": f"{start:%Y-%m-%d}", "vo2MaxPreciseValue": round(44 + 0.4 * i, 1),
                        "sport": "RUNNING"})
    (Path(out) / "MetricsMaxMetData_demo.json").write_text(json.dumps(metrics))


if __name__ == "__main__":
    main(*sys.argv[1:2])

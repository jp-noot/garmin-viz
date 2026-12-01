"""Tests des calculs sur des séances synthétiques."""
import numpy as np
import pandas as pd
import pytest

from garmin_viz import predictions, stats, vo2max


def run(seconds=1800, speed=3.0, hr=150.0, slope=0.0):
    """Séance à allure, FC et pente constantes, un point par seconde."""
    dist = speed * np.arange(seconds + 1)
    return pd.DataFrame({
        "time": pd.date_range("2026-01-01", periods=seconds + 1, freq="1s", tz="UTC"),
        "speed": speed, "hr": hr, "distance": dist, "alt": 100 + slope * dist,
        "lat": 45.0, "lon": 6.0, "cadence": 85.0, "temp": 15.0,
    })


# --- VO2max -----------------------------------------------------------------

def test_vo2max_flat_matches_acsm_and_swain():
    value, minutes = vo2max.from_heart_rate(run(), hr_max=190, hr_rest=60)
    expected = (0.2 * 180) / ((150 - 60) / (190 - 60)) + 3.5
    assert value == pytest.approx(expected, abs=0.01)
    assert minutes == 24  # 30 min moins 6 min d'échauffement


def test_vo2max_uphill_is_higher():
    flat, _ = vo2max.from_heart_rate(run(), 190, 60)
    uphill, _ = vo2max.from_heart_rate(run(slope=0.04), 190, 60)
    assert uphill > flat


@pytest.mark.parametrize("session", [
    run(seconds=500),      # trop courte
    run(speed=1.2),        # marche
    run(slope=-0.05),      # descente
    run(hr=90.0),          # effort trop faible
])
def test_vo2max_returns_nan_without_usable_data(session):
    value, _ = vo2max.from_heart_rate(session, 190, 60)
    assert np.isnan(value)


def test_daniels_vdot_reference_value():
    assert vo2max.daniels_vdot(5000, 20) == pytest.approx(49.8, abs=0.1)  # tables de Daniels


def test_vdot_needs_ten_minutes():
    assert np.isnan(vo2max.vdot(run(seconds=500)))


def test_load_vo2max_prefers_precise_value(tmp_path):
    (tmp_path / "MetricsMaxMetData_a.json").write_text('[{"calendarDate":"2026-01-01","vo2MaxValue":46}]')
    (tmp_path / "MetricsMaxMetData_b.json").write_text(
        '[{"calendarDate":"2026-01-01","vo2MaxPreciseValue":46.3}]')
    v = vo2max.load_vo2max(tmp_path)
    assert list(v.vo2max) == [46.3]


# --- Statistiques et vitesse par tronçon ------------------------------------

def test_summary():
    s = stats.summary(run())
    assert s["Distance (km)"] == 5.4
    assert s["Durée"] == "0h30"
    assert s["Vitesse moy (km/h)"] == 10.8
    assert s["Allure moy"] == "5:33 /km"


def test_km_splits_pace_per_section():
    fast, slow = run(seconds=250, speed=4.0), run(seconds=400, speed=2.5)
    slow = slow.iloc[1:].copy()
    slow["time"] += pd.Timedelta(seconds=250)
    slow["distance"] += 1000
    splits = stats.km_splits(pd.concat([fast, slow], ignore_index=True))
    assert list(splits["allure"][:2]) == ["4:10 /km", "6:40 /km"]


def test_hr_zones_total_time():
    zones = stats.hr_zones(run(seconds=600, hr=150), hr_max=200)  # 75 % : zone 3
    assert zones.set_index("zone").minutes["Z3 tempo"] == pytest.approx(10, abs=0.1)
    assert zones.minutes.sum() == pytest.approx(10, abs=0.1)


def test_elevation_ignores_noise():
    df = run(seconds=600)
    df["alt"] = 100 + np.where(np.arange(len(df)) % 2, 1.0, 0.0)
    assert stats.history_row(df, "x")["denivele_pos_m"] == 0


@pytest.mark.parametrize("minutes, label", [(5.5, "5:30"), (5.9999, "6:00"), (float("nan"), "-")])
def test_pace_label(minutes, label):
    assert stats.pace_label(minutes) == label


# --- Prédictions ------------------------------------------------------------

def test_best_time_finds_fastest_section():
    assert predictions.best_time(run(speed=4.0), 5000) == pytest.approx(1250)
    assert np.isnan(predictions.best_time(run(seconds=300), 5000))


def test_riegel():
    assert predictions.riegel({5000: 1200}, 10000) == pytest.approx(1200 * 2**1.06)
    assert np.isnan(predictions.riegel({}, 10000))


def test_daniels_is_inverse_of_vdot():
    t = predictions.daniels(50, 10000)
    assert vo2max.daniels_vdot(10000, t / 60) == pytest.approx(50, abs=0.01)
    assert np.isnan(predictions.daniels(float("nan"), 10000))


def test_fmt_time():
    assert predictions.fmt_time(1200) == "20:00"
    assert predictions.fmt_time(5405) == "1h30:05"

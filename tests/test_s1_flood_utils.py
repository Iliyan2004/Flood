"""Sentinel-1 change detection: threshold and classification logic (offline)."""
import numpy as np
import s1_flood_utils as s1


def test_otsu_splits_water_from_land():
    rng = np.random.default_rng(0)
    v = np.concatenate([rng.normal(-22, 1, 5000), rng.normal(-9, 1.5, 5000)])
    assert -19 < s1.otsu_db(v) < -12


def test_classify_needs_dark_and_a_drop():
    pre = np.array([[-9.0, -22.0, -9.0, np.nan]]); post = np.array([[-21.0, -22.0, -10.0, -21.0]])
    f, seen, thr, _ = s1.classify(pre, post)
    assert f.tolist() == [[True, False, False, False]]          # newly dark; always water; not dark; unobserved
    assert seen.tolist() == [[True, True, True, False]] and s1.THR_MIN <= thr <= s1.THR_MAX


def test_permanent_water_excluded_and_threshold_clamped():
    pre = np.full((1, 2), -8.0); post = np.full((1, 2), -25.0)
    f, _, thr, _ = s1.classify(pre, post, perm_water=np.array([[True, False]]))
    assert f.tolist() == [[False, True]] and thr <= s1.THR_MAX

"""Experimental NumPy temporal ranking, not a defect classifier or identity tracker."""
import numpy as np

FEATURES = (
    "raw_change_mean", "raw_change_p90", "aligned_residual_mean",
    "aligned_residual_p90", "aligned_residual_std", "shift_speed",
    "shift_jerk", "luminance_jerk", "edge_change", "histogram_change",
)
MAX_SAMPLES = 24
SHIFT = 2
ALPHA = 10.0


def features(frames):
    """Summarize appearance and coarse global shifts at ordinal sample positions.

    The 4x4 average filter reduces noise. The small translation search is not
    optical flow or object tracking; nonrigid motion and camera moves confound it.
    """
    if frames.ndim != 3 or frames.shape[1:] != (180, 320) or frames.dtype != np.uint8 or len(frames) < 4:
        raise ValueError("Expected at least four native 180x320 uint8 frames")
    idx = np.linspace(0, len(frames) - 1, min(MAX_SAMPLES, len(frames)), dtype=np.int64)
    reduced = frames[idx].reshape(len(idx), 45, 4, 80, 4).mean(axis=(2, 4), dtype=np.float32) / 255
    a, b = reduced[:-1], reduced[1:]
    delta = np.diff(idx).astype(np.float64)
    crop = a[:, SHIFT:-SHIFT, SHIFT:-SHIFT]
    raw = np.abs(b - a).mean(axis=(1, 2))
    options = [(0, 0)] + [(dy, dx) for dy in range(-SHIFT, SHIFT + 1)
                           for dx in range(-SHIFT, SHIFT + 1) if (dy, dx) != (0, 0)]
    residuals = np.stack([
        np.abs(crop - b[:, SHIFT+dy:45-SHIFT+dy, SHIFT+dx:80-SHIFT+dx]).mean(axis=(1, 2))
        for dy, dx in options
    ])
    winner = residuals.argmin(axis=0)
    residual = residuals.min(axis=0)
    shift = np.asarray(options, dtype=np.float64)[winner] / delta[:, None]
    # Native ordinal velocity, not seconds: varying cadence remains a confound.
    luma = reduced.mean(axis=(1, 2), dtype=np.float64)
    velocity = np.diff(luma) / delta
    edge = (np.abs(np.diff(reduced, axis=1)).mean(axis=(1, 2)) +
            np.abs(np.diff(reduced, axis=2)).mean(axis=(1, 2)))
    hist = np.asarray([np.histogram(frame, bins=16, range=(0, 1))[0] / frame.size
                       for frame in reduced])
    values = [
        raw.mean(), np.quantile(raw, .9), residual.mean(), np.quantile(residual, .9),
        residual.std(), np.linalg.norm(shift, axis=1).mean(),
        np.linalg.norm(np.diff(shift, axis=0), axis=1).mean(),
        np.abs(np.diff(velocity)).mean(), np.abs(np.diff(edge)).mean(),
        np.abs(np.diff(hist, axis=0)).sum(axis=1).mean() / 2,
    ]
    return np.asarray(values, dtype=np.float64)


def fit_ranker(x, ratings, groups):
    """Fixed L2 linear model: center scores within each training item.

    Feature scales and coefficients are computed from development data only.
    No model identity or human scores are used when predicting a new clip.
    """
    x, ratings, groups = np.asarray(x, dtype=float), np.asarray(ratings, dtype=float), np.asarray(groups)
    if x.ndim != 2 or x.shape[1] != len(FEATURES) or ratings.shape != (len(x),) or groups.shape != ratings.shape:
        raise ValueError("Invalid training shapes")
    if not len(x) or not np.isfinite(x).all() or not np.isfinite(ratings).all():
        raise ValueError("Invalid training values")
    center = x.mean(axis=0)
    scale = x.std(axis=0)
    scale = np.where(scale > 1e-8, scale, 1.)
    standardized = (x - center) / scale
    design = standardized.copy()
    target = ratings.copy()
    for group in np.unique(groups):
        mask = groups == group
        design[mask] -= design[mask].mean(axis=0)
        target[mask] -= target[mask].mean()
    # Scale regularization by the number of within-item observations.
    weights = np.linalg.solve(design.T @ design + ALPHA * np.eye(x.shape[1]), design.T @ target)
    return {"features": list(FEATURES), "alpha": ALPHA, "center": center.tolist(),
            "scale": scale.tolist(), "weights": weights.tolist()}


def predict(x, model):
    x = np.asarray(x, dtype=float)
    if x.ndim != 2 or x.shape[1] != len(FEATURES) or not np.isfinite(x).all():
        raise ValueError("Invalid feature matrix")
    return ((x - model["center"]) / model["scale"]) @ np.asarray(model["weights"])

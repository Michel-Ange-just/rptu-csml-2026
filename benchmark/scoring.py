import numpy as np
import pandas as pd

PHASE_COLS = ["p1", "p2", "p3", "p4", "p5"]


def _validate_inputs(probs: np.ndarray, y_true: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    p = np.asarray(probs, dtype=float)
    y = np.asarray(y_true, dtype=int)
    if p.ndim != 2 or p.shape[1] != 5:
        raise ValueError("probs must have shape (n, 5) for phases p1..p5")
    if y.ndim != 1 or len(y) != len(p):
        raise ValueError("y_true must be a 1D array matching probs length")
    if np.any((y < 1) | (y > 5)):
        raise ValueError("y_true phases must be integers in 1..5")
    return p, y


def ranked_probability_score(probs: np.ndarray, y_true: np.ndarray) -> np.ndarray:
    p, y = _validate_inputs(probs, y_true)
    cdf_p = np.cumsum(p, axis=1)[:, :4]
    obs_idx = y[:, None] - 1
    thresholds = np.arange(4)[None, :]
    cdf_y = (obs_idx <= thresholds).astype(float)
    return np.mean((cdf_p - cdf_y) ** 2, axis=1)


def log_score(probs: np.ndarray, y_true: np.ndarray, floor: float = 0.001) -> np.ndarray:
    p, y = _validate_inputs(probs, y_true)
    p_clipped = np.clip(p, floor, 1.0)
    p_clipped = p_clipped / p_clipped.sum(axis=1, keepdims=True)
    chosen = p_clipped[np.arange(len(y)), y - 1]
    return -np.log(chosen)


def phase3_plus_brier_score(probs: np.ndarray, y_true: np.ndarray) -> np.ndarray:
    p, y = _validate_inputs(probs, y_true)
    p_ge3 = np.sum(p[:, 2:5], axis=1)
    y_ge3 = (y >= 3).astype(float)
    return (p_ge3 - y_ge3) ** 2


def score_predictions(df: pd.DataFrame, y_col: str = "phase", prob_cols: list[str] = PHASE_COLS) -> dict[str, float]:
    probs = df[prob_cols].to_numpy(dtype=float)
    y_true = df[y_col].to_numpy(dtype=int)
    return {
        "rps": float(np.mean(ranked_probability_score(probs, y_true))),
        "log_score": float(np.mean(log_score(probs, y_true, floor=0.001))),
        "brier_phase3_plus": float(np.mean(phase3_plus_brier_score(probs, y_true))),
    }

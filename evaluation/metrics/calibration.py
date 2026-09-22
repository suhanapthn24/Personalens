"""
Calibration and predictive-performance metrics for the evaluation
framework (section 39 of the spec: F1, AUC, ECE, Brier score).

Implemented with numpy/scikit-learn only, so this module runs standalone
against logged experiment records (see app/api/routes/experiments.py)
without needing the rest of the stack running.
"""
from __future__ import annotations

import numpy as np


def brier_score(y_true: np.ndarray, y_prob: np.ndarray) -> float:
    """Mean squared error between predicted probability and binary outcome. Lower is better, range [0,1]."""
    y_true, y_prob = np.asarray(y_true, dtype=float), np.asarray(y_prob, dtype=float)
    return float(np.mean((y_prob - y_true) ** 2))


def expected_calibration_error(y_true: np.ndarray, y_prob: np.ndarray, n_bins: int = 10) -> float:
    """
    ECE: bin predictions by confidence, compare each bin's average
    predicted probability to its actual accuracy, weight by bin size.
    A well-calibrated model (e.g. "uncertainty=0.8" predictions really are
    wrong ~80% of the time) has ECE close to 0.
    """
    y_true, y_prob = np.asarray(y_true, dtype=float), np.asarray(y_prob, dtype=float)
    bin_edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = len(y_true)
    if n == 0:
        return 0.0
    for i in range(n_bins):
        lo, hi = bin_edges[i], bin_edges[i + 1]
        mask = (y_prob >= lo) & (y_prob < hi) if i < n_bins - 1 else (y_prob >= lo) & (y_prob <= hi)
        if not mask.any():
            continue
        bin_confidence = y_prob[mask].mean()
        bin_accuracy = y_true[mask].mean()
        ece += (mask.sum() / n) * abs(bin_confidence - bin_accuracy)
    return float(ece)


def accuracy_f1(y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    y_true, y_pred = np.asarray(y_true), np.asarray(y_pred)
    tp = int(np.sum((y_pred == 1) & (y_true == 1)))
    fp = int(np.sum((y_pred == 1) & (y_true == 0)))
    fn = int(np.sum((y_pred == 0) & (y_true == 1)))
    tn = int(np.sum((y_pred == 0) & (y_true == 0)))
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    accuracy = (tp + tn) / len(y_true) if len(y_true) else 0.0
    return {"accuracy": accuracy, "precision": precision, "recall": recall, "f1": f1}


def uncertainty_reduction(uncertainty_before: float, uncertainty_after: float) -> float:
    """RQ2 metric: how much did one probe reduce uncertainty (can be negative if it increased)."""
    return uncertainty_before - uncertainty_after

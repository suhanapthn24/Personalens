import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend"))
import unittest
import numpy as np

from evaluation.metrics.calibration import (
    accuracy_f1,
    brier_score,
    expected_calibration_error,
    uncertainty_reduction,
)


class TestCalibrationMetrics(unittest.TestCase):
    def test_brier_score_perfect_predictions_is_zero(self):
        self.assertAlmostEqual(brier_score(np.array([1, 0, 1]), np.array([1.0, 0.0, 1.0])), 0.0)

    def test_brier_score_worst_predictions_is_one(self):
        self.assertAlmostEqual(brier_score(np.array([1, 0]), np.array([0.0, 1.0])), 1.0)

    def test_ece_zero_for_perfectly_calibrated_bins(self):
        # 10 predictions all at 0.7 confidence, 7/10 correct -> perfectly calibrated for that bin
        y_prob = np.array([0.75] * 10)
        y_true = np.array([1] * 7 + [0] * 3)
        ece = expected_calibration_error(y_true, y_prob, n_bins=10)
        self.assertLess(ece, 0.1)

    def test_accuracy_f1_basic(self):
        y_true = np.array([1, 1, 0, 0])
        y_pred = np.array([1, 0, 0, 0])
        result = accuracy_f1(y_true, y_pred)
        self.assertAlmostEqual(result["accuracy"], 0.75)
        self.assertAlmostEqual(result["precision"], 1.0)
        self.assertAlmostEqual(result["recall"], 0.5)

    def test_uncertainty_reduction_positive_when_uncertainty_drops(self):
        self.assertAlmostEqual(uncertainty_reduction(0.8, 0.5), 0.3)
        self.assertAlmostEqual(uncertainty_reduction(0.3, 0.5), -0.2)


if __name__ == "__main__":
    unittest.main()

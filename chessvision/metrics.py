"""Scores for square-class predictions and complete chess positions.

Class IDs use the order in ``chessvision.config.CLASSES``. Confusion-matrix
rows are true classes; columns are predicted classes.
"""

from numbers import Integral

import numpy as np


def _labels(y_true, y_pred):
    true, pred = np.asarray(y_true), np.asarray(y_pred)
    if true.shape != pred.shape or not true.size:
        raise ValueError("Targets and predictions must have the same nonempty shape")
    if true.dtype.kind not in "iu" or pred.dtype.kind not in "iu":
        raise ValueError("Class labels must be integers")
    return true, pred


def confusion(y_true, y_pred, n_classes):
    """Count true/predicted class pairs; return an ``(C, C)`` integer matrix.

    Inputs may be flat square labels or equally shaped batches of boards.
    """
    if isinstance(n_classes, bool) or not isinstance(n_classes, Integral) or n_classes < 1:
        raise ValueError("n_classes must be a positive integer")
    true, pred = _labels(y_true, y_pred)
    if (np.any(true < 0) or np.any(pred < 0)
            or np.any(true >= n_classes) or np.any(pred >= n_classes)):
        raise ValueError("Class ID is outside 0..n_classes-1")
    counts = np.bincount(true.ravel().astype(np.int64) * n_classes + pred.ravel().astype(np.int64),
                         minlength=n_classes * n_classes)
    return counts.reshape(n_classes, n_classes)


def _matrix(matrix):
    matrix = np.asarray(matrix)
    if (matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1] or not matrix.size
            or matrix.dtype.kind not in "iu" or np.any(matrix < 0)):
        raise ValueError("Expected a square matrix of nonnegative integer counts")
    return matrix


def recall_per_class(matrix):
    """Return one recall per true class; absent classes have ``NaN`` recall."""
    matrix = _matrix(matrix)
    support = matrix.sum(axis=1)
    recall = np.full(len(support), np.nan, dtype=np.float64)
    np.divide(matrix.diagonal(), support, out=recall, where=support != 0)
    return recall


def balanced_accuracy(matrix):
    """Average recall across classes present in the true labels."""
    recall = recall_per_class(matrix)
    if np.isnan(recall).all():
        raise ValueError("Cannot score a confusion matrix with no examples")
    return float(np.nanmean(recall))


def board_accuracy(y_true, y_pred):
    """Share of frames whose complete 64-square prediction is correct.

    Inputs must each have shape ``(frames, 64)``. One wrong square makes that
    frame incorrect.
    """
    true, pred = _labels(y_true, y_pred)
    if true.ndim != 2 or true.shape[1] != 64:
        raise ValueError("Expected a batch of 64-square boards, shape (frames, 64)")
    if np.any(true < 0) or np.any(pred < 0):
        raise ValueError("Board labels must be nonnegative class IDs")
    return float(np.mean(np.all(true == pred, axis=1)))

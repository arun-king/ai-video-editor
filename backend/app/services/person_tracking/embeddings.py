"""
Project-local appearance embeddings for face crops.

These are deliberately *not* a face-recognition identity system.
Embeddings are only matched inside the current uploaded project.
"""

from __future__ import annotations

from typing import List, Sequence

import numpy as np


EMBED_SIZE = 96  # hist(72) + spatial(8) + texture(16)


def face_embedding_from_crop(crop_bgr: np.ndarray, bbox_norm: Sequence[float]) -> List[float]:
    """
    Build a compact appearance vector from a BGR face crop + normalized bbox.

    Features:
    - HSV histograms (project-local appearance, not biometric identity)
    - Relative size / position (framing prominence)
    - Simple grayscale texture energy
    """
    import cv2

    if crop_bgr is None or getattr(crop_bgr, "size", 0) == 0:
        return [0.0] * EMBED_SIZE

    small = cv2.resize(crop_bgr, (64, 64), interpolation=cv2.INTER_AREA)
    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
    hist_h = cv2.calcHist([hsv], [0], None, [24], [0, 180]).flatten()
    hist_s = cv2.calcHist([hsv], [1], None, [24], [0, 256]).flatten()
    hist_v = cv2.calcHist([hsv], [2], None, [24], [0, 256]).flatten()
    hist = np.concatenate([hist_h, hist_s, hist_v]).astype(np.float64)
    hist_sum = float(hist.sum()) or 1.0
    hist = hist / hist_sum

    x, y, w, h = [float(v) for v in bbox_norm[:4]]
    cx = x + w * 0.5
    cy = y + h * 0.5
    spatial = np.array(
        [
            w,
            h,
            w * h,
            cx,
            cy,
            abs(cx - 0.5),
            abs(cy - 0.5),
            1.0 - min(1.0, ((cx - 0.5) ** 2 + (cy - 0.5) ** 2) ** 0.5 * 2.0),
        ],
        dtype=np.float64,
    )

    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY).astype(np.float64) / 255.0
    # 4x4 block mean energies → 16 dims
    texture: List[float] = []
    for by in range(4):
        for bx in range(4):
            block = gray[by * 16 : (by + 1) * 16, bx * 16 : (bx + 1) * 16]
            texture.append(float(block.mean()))
    tex = np.asarray(texture, dtype=np.float64)

    vec = np.concatenate([hist, spatial, tex])
    # L2 normalize for cosine matching
    norm = float(np.linalg.norm(vec)) or 1.0
    return (vec / norm).astype(np.float64).tolist()


def cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    va = np.asarray(a, dtype=np.float64)
    vb = np.asarray(b, dtype=np.float64)
    na = float(np.linalg.norm(va))
    nb = float(np.linalg.norm(vb))
    if na <= 1e-9 or nb <= 1e-9:
        return 0.0
    return float(np.dot(va, vb) / (na * nb))


def mean_embedding(vectors: Sequence[Sequence[float]]) -> List[float]:
    if not vectors:
        return [0.0] * EMBED_SIZE
    arr = np.asarray(list(vectors), dtype=np.float64)
    mean = arr.mean(axis=0)
    norm = float(np.linalg.norm(mean)) or 1.0
    return (mean / norm).tolist()

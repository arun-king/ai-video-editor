"""
Face observation extraction for Person Tracking.

Uses MediaPipe Face Detection only. Does not call external identity APIs
and does not match faces outside the current project upload set.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict, List, Optional, Sequence

import numpy as np

from app.services.person_tracking.embeddings import face_embedding_from_crop
from app.services.person_tracking.models import FaceObservation
from app.services.timeline.models import Scene

logger = logging.getLogger(__name__)


class PersonTrackingError(RuntimeError):
    """Raised when person tracking cannot run (missing deps / bad media)."""


def _sample_frames_with_times(
    cap,
    start_sec: float,
    end_sec: float,
    sample_fps: float,
    max_frames: int = 16,
) -> list[tuple[float, "np.ndarray"]]:
    import cv2

    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    duration = max(0.0, end_sec - start_sec)
    if duration <= 0:
        return []

    n = int(max(1, min(max_frames, round(duration * sample_fps))))
    times = np.linspace(start_sec, max(start_sec, end_sec - 1.0 / fps), n)
    out: list[tuple[float, np.ndarray]] = []
    for t in times:
        cap.set(cv2.CAP_PROP_POS_MSEC, float(t) * 1000.0)
        ok, frame = cap.read()
        if not ok or frame is None:
            continue
        h, w = frame.shape[:2]
        if w > 640:
            scale = 640.0 / w
            frame = cv2.resize(frame, (640, int(h * scale)))
        out.append((float(t), frame))
    return out


def _scene_for_time(scenes: Sequence[Scene], video_id: str, t: float) -> Optional[str]:
    for sc in scenes:
        if str(getattr(sc, "video_id", None) or "") != video_id:
            continue
        if float(sc.start) - 0.05 <= t <= float(sc.end) + 0.05:
            return str(sc.id)
    return None


def collect_face_observations(
    sources: Sequence[Dict[str, str]],
    scenes: Sequence[Scene],
    *,
    sample_fps: float = 1.0,
    max_faces_per_frame: int = 6,
) -> List[FaceObservation]:
    """
    Detect faces across uploaded project clips and return observations.

    ``sources`` items: ``{id, path}`` — path must be a local project upload.
    """
    try:
        import cv2
        import mediapipe as mp
    except ImportError as exc:
        raise PersonTrackingError(
            "Person tracking requires opencv-python and mediapipe"
        ) from exc

    observations: List[FaceObservation] = []
    obs_i = 0
    mp_face = mp.solutions.face_detection

    with mp_face.FaceDetection(model_selection=1, min_detection_confidence=0.55) as detector:
        for src in sources:
            video_id = str(src["id"])
            path = Path(str(src["path"]))
            if not path.is_file():
                logger.warning("Person tracking skip missing video: %s", path)
                continue

            cap = cv2.VideoCapture(str(path))
            if not cap.isOpened():
                logger.warning("Person tracking cannot open: %s", path)
                continue

            try:
                video_scenes = [s for s in scenes if str(s.video_id or "") == video_id]
                if not video_scenes:
                    dur = float(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0) / max(
                        float(cap.get(cv2.CAP_PROP_FPS) or 30.0), 1.0
                    )
                    windows = [(0.0, max(1.0, dur))]
                else:
                    windows = [(float(s.start), float(s.end)) for s in video_scenes]

                for start, end in windows:
                    for t, frame in _sample_frames_with_times(
                        cap, start, end, sample_fps=sample_fps, max_frames=12
                    ):
                        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                        result = detector.process(rgb)
                        if not result.detections:
                            continue
                        fh, fw = frame.shape[:2]
                        dets = list(result.detections)[:max_faces_per_frame]
                        for det in dets:
                            rb = det.location_data.relative_bounding_box
                            x = float(max(0.0, rb.xmin))
                            y = float(max(0.0, rb.ymin))
                            w = float(max(0.0, min(1.0, rb.width)))
                            h = float(max(0.0, min(1.0, rb.height)))
                            if w * h < 0.002:
                                continue
                            x1 = int(max(0, x * fw))
                            y1 = int(max(0, y * fh))
                            x2 = int(min(fw, (x + w) * fw))
                            y2 = int(min(fh, (y + h) * fh))
                            if x2 <= x1 or y2 <= y1:
                                continue
                            crop = frame[y1:y2, x1:x2]
                            bbox = (x, y, w, h)
                            emb = face_embedding_from_crop(crop, bbox)
                            cx = x + w * 0.5
                            cy = y + h * 0.5
                            centrality = 1.0 - min(
                                1.0, ((cx - 0.5) ** 2 + (cy - 0.45) ** 2) ** 0.5 * 2.0
                            )
                            score = float(det.score[0]) if det.score else 0.5
                            obs_i += 1
                            observations.append(
                                FaceObservation(
                                    observation_id=f"obs_{obs_i:04d}",
                                    video_id=video_id,
                                    timestamp=round(t, 3),
                                    bbox=bbox,
                                    embedding=emb,
                                    area=round(w * h, 5),
                                    centrality=round(float(centrality), 4),
                                    confidence=round(score, 4),
                                    scene_id=_scene_for_time(scenes, video_id, t),
                                )
                            )
            finally:
                cap.release()

    return observations

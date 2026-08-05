"""
AI Highlight Detection — scores wedding video scenes with OpenCV + MediaPipe.

Detects:
  - Faces          (MediaPipe Face Detection)
  - Smiles         (MediaPipe Face Mesh mouth aspect ratio)
  - Emotion        (Happy / Romantic / Emotional / Calm / Celebration / Excited)
  - Dancing        (MediaPipe Pose limb motion energy)
  - Motion         (OpenCV optical flow, subject residual)
  - Camera movement (OpenCV global / median flow)

Assigns a quality score per scene and returns ranked highlights.

Emotion Detection is computed here (same MediaPipe pass) — not a separate
analysis module. See EMOTION_INTEGRATION.md.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, Optional

import cv2
import numpy as np
from fastapi import HTTPException

from app.services.scene_detection_service import (
    SceneDetectionError,
    detect_scenes,
    resolve_video_path,
)

logger = logging.getLogger(__name__)

# Weighted blend for wedding-highlight quality
WEIGHTS = {
    "faces": 0.25,
    "smiles": 0.25,
    "dancing": 0.20,
    "motion": 0.15,
    "camera_movement": 0.15,
}

EMOTION_KEYS = (
    "happy",
    "romantic",
    "emotional",
    "calm",
    "celebration",
    "excited",
)

# Face mesh landmark indices (MediaPipe Face Mesh)
MOUTH_LEFT = 61
MOUTH_RIGHT = 291
MOUTH_TOP = 13
MOUTH_BOTTOM = 14
# Eye aspect (left / right)
LEFT_EYE_TOP, LEFT_EYE_BOTTOM = 159, 145
LEFT_EYE_OUTER, LEFT_EYE_INNER = 33, 133
RIGHT_EYE_TOP, RIGHT_EYE_BOTTOM = 386, 374
RIGHT_EYE_OUTER, RIGHT_EYE_INNER = 263, 362
# Soft brow raise proxies
LEFT_BROW, LEFT_EYE_REF = 70, 159
RIGHT_BROW, RIGHT_EYE_REF = 300, 386

# Pose landmark indices
POSE_LEFT_WRIST = 15
POSE_RIGHT_WRIST = 16
POSE_LEFT_ANKLE = 27
POSE_RIGHT_ANKLE = 28
POSE_LEFT_HIP = 23
POSE_RIGHT_HIP = 24


class HighlightDetectionError(Exception):
    """Raised when highlight analysis fails."""


def _clamp01(value: float) -> float:
    return float(max(0.0, min(1.0, value)))


def _lm_xy(landmarks, idx: int, image_w: int, image_h: int) -> np.ndarray:
    lm = landmarks.landmark[idx]
    return np.array([lm.x * image_w, lm.y * image_h], dtype=np.float64)


def _mouth_aspect_ratio(landmarks, image_w: int, image_h: int) -> float:
    """Smile proxy: horizontal mouth width relative to vertical opening."""
    try:
        left = _lm_xy(landmarks, MOUTH_LEFT, image_w, image_h)
        right = _lm_xy(landmarks, MOUTH_RIGHT, image_w, image_h)
        top = _lm_xy(landmarks, MOUTH_TOP, image_w, image_h)
        bottom = _lm_xy(landmarks, MOUTH_BOTTOM, image_w, image_h)
    except (IndexError, AttributeError):
        return 0.0

    width = float(np.linalg.norm(right - left))
    height = float(np.linalg.norm(bottom - top))
    if width < 1e-6:
        return 0.0
    ratio = width / (height + 1e-6)
    return _clamp01((ratio - 2.0) / 4.0)


def _eye_aspect_ratio(landmarks, image_w: int, image_h: int) -> float:
    """Average eye openness (0 closed → 1 wide)."""
    try:

        def ear(top_i, bottom_i, outer_i, inner_i) -> float:
            top = _lm_xy(landmarks, top_i, image_w, image_h)
            bottom = _lm_xy(landmarks, bottom_i, image_w, image_h)
            outer = _lm_xy(landmarks, outer_i, image_w, image_h)
            inner = _lm_xy(landmarks, inner_i, image_w, image_h)
            vert = float(np.linalg.norm(top - bottom))
            horiz = float(np.linalg.norm(outer - inner)) + 1e-6
            return vert / horiz

        left = ear(LEFT_EYE_TOP, LEFT_EYE_BOTTOM, LEFT_EYE_OUTER, LEFT_EYE_INNER)
        right = ear(RIGHT_EYE_TOP, RIGHT_EYE_BOTTOM, RIGHT_EYE_OUTER, RIGHT_EYE_INNER)
    except (IndexError, AttributeError):
        return 0.35
    return _clamp01(((left + right) * 0.5 - 0.12) / 0.22)


def _brow_raise(landmarks, image_w: int, image_h: int) -> float:
    """Relative brow height above eye — soft surprise / intensity cue."""
    try:
        left = _lm_xy(landmarks, LEFT_EYE_REF, image_w, image_h)[1] - _lm_xy(
            landmarks, LEFT_BROW, image_w, image_h
        )[1]
        right = _lm_xy(landmarks, RIGHT_EYE_REF, image_w, image_h)[1] - _lm_xy(
            landmarks, RIGHT_BROW, image_w, image_h
        )[1]
        gap = (left + right) * 0.5
    except (IndexError, AttributeError):
        return 0.3
    return _clamp01((gap - 8.0) / 28.0)


def _face_affect_from_mesh(landmarks, image_w: int, image_h: int) -> Dict[str, float]:
    """Per-face affect cues from the same Face Mesh pass used for smiles."""
    return {
        "smile": _mouth_aspect_ratio(landmarks, image_w, image_h),
        "eye_open": _eye_aspect_ratio(landmarks, image_w, image_h),
        "brow_raise": _brow_raise(landmarks, image_w, image_h),
    }


def emotion_confidences(
    *,
    faces: float,
    smiles: float,
    dancing: float,
    motion: float,
    camera_movement: float,
    eye_open: float = 0.35,
    brow_raise: float = 0.3,
    face_count_avg: float = 0.0,
) -> Dict[str, float]:
    """
    Confidence scores for the six story emotions (0–1).

    Built from highlight signals + face-mesh affect — not a separate CV pipeline.
    """
    faces = _clamp01(faces)
    smiles = _clamp01(smiles)
    dancing = _clamp01(dancing)
    motion = _clamp01(motion)
    camera = _clamp01(camera_movement)
    eye_open = _clamp01(eye_open)
    brow = _clamp01(brow_raise)
    face_n = float(face_count_avg or 0.0)
    couple_like = (
        1.0
        if 1.2 <= face_n <= 2.6
        else (0.55 if 0.6 <= face_n <= 3.2 else 0.15)
    )
    soft_energy = _clamp01(1.0 - 0.55 * dancing - 0.35 * motion - 0.25 * camera)

    happy = _clamp01(0.55 * smiles + 0.20 * faces + 0.15 * eye_open - 0.15 * dancing)
    romantic = _clamp01(
        0.35 * smiles + 0.30 * couple_like + 0.20 * soft_energy + 0.15 * faces - 0.25 * dancing
    )
    emotional = _clamp01(
        0.30 * faces
        + 0.25 * (1.0 - eye_open)
        + 0.25 * soft_energy
        + 0.20 * smiles * soft_energy
        + 0.15 * couple_like
        - 0.20 * dancing
    )
    calm = _clamp01(
        0.40 * soft_energy
        + 0.25 * faces
        + 0.20 * (1.0 - camera)
        + 0.15 * (1.0 - motion)
        - 0.35 * dancing
        - 0.15 * brow
    )
    celebration = _clamp01(
        0.40 * dancing + 0.25 * smiles + 0.20 * faces + 0.15 * motion + 0.10 * brow
    )
    excited = _clamp01(
        0.35 * dancing
        + 0.25 * motion
        + 0.20 * camera
        + 0.15 * brow
        + 0.15 * eye_open
        + 0.10 * smiles
    )

    return {
        "happy": round(happy, 4),
        "romantic": round(romantic, 4),
        "emotional": round(emotional, 4),
        "calm": round(calm, 4),
        "celebration": round(celebration, 4),
        "excited": round(excited, 4),
    }


def dominant_emotion(emotions: Dict[str, float]) -> tuple[str, float]:
    if not emotions:
        return "calm", 0.0
    key = max(EMOTION_KEYS, key=lambda k: float(emotions.get(k, 0.0) or 0.0))
    return key, float(emotions.get(key, 0.0) or 0.0)


def _hand_focus_score(landmarks) -> float:
    """Hands prominent in lower frame — proxy for ring/detail shots."""
    lm = landmarks.landmark
    try:
        scores: list[float] = []
        for idx in (POSE_LEFT_WRIST, POSE_RIGHT_WRIST):
            w = lm[idx]
            if w.visibility < 0.45:
                continue
            # Lower third + away from hips → detail framing
            lower = _clamp01((w.y - 0.35) / 0.45)
            spread = _clamp01(abs(w.x - 0.5) * 1.2)
            scores.append(0.55 * lower + 0.45 * (1.0 - spread))
        return float(np.mean(scores)) if scores else 0.0
    except (IndexError, AttributeError):
        return 0.0


def _vision_signals_from_analysis(
    *,
    face_avg: float,
    faces_signal: float,
    eye_signal: float,
    motion_signal: float,
    camera_signal: float,
    dancing_signal: float,
    hand_focus_scores: list[float],
    face_area_scores: list[float],
    emotions: Dict[str, float],
) -> dict[str, float]:
    """Wedding-oriented vision cues for event recognition (MediaPipe-derived)."""
    hand_focus = _clamp01(float(np.mean(hand_focus_scores)) if hand_focus_scores else 0.0)
    closeup_face = _clamp01(float(np.mean(face_area_scores)) * 4.0 if face_area_scores else 0.0)
    romantic = float(emotions.get("romantic", 0.0) or 0.0)
    emotional = float(emotions.get("emotional", 0.0) or 0.0)
    celebration = float(emotions.get("celebration", 0.0) or 0.0)

    eye_contact = _clamp01(eye_signal * (0.65 + 0.35 * faces_signal))
    wide_crowd = _clamp01(max(0.0, (face_avg - 2.0) / 3.0)) if face_avg >= 2.5 else 0.0
    couple_frame = _clamp01(
        (0.5 if 1.0 <= face_avg <= 2.5 else 0.0) + 0.35 * romantic + 0.15 * emotional
    )
    walking_entry = _clamp01(
        0.35 * motion_signal
        + 0.25 * camera_signal
        + (0.35 if 0.8 <= face_avg <= 1.8 else 0.0)
        + 0.15 * emotional
    )
    detail_closeup = _clamp01(
        max(hand_focus, closeup_face) * (1.0 - 0.45 * motion_signal) + 0.2 * hand_focus
    )
    procession = _clamp01(dancing_signal * 0.55 + motion_signal * 0.35 + wide_crowd * 0.25)
    embrace = _clamp01(couple_frame * (0.5 + emotional) * (1.0 - 0.35 * celebration))

    return {
        "eye_contact": round(eye_contact, 4),
        "hand_focus": round(hand_focus, 4),
        "wide_crowd": round(wide_crowd, 4),
        "closeup_face": round(closeup_face, 4),
        "couple_frame": round(couple_frame, 4),
        "walking_entry": round(walking_entry, 4),
        "detail_closeup": round(detail_closeup, 4),
        "procession": round(procession, 4),
        "embrace": round(embrace, 4),
    }


def _labels_from_signals(
    signals: dict[str, float],
    emotions: Optional[Dict[str, float]] = None,
    *,
    vision: Optional[Dict[str, float]] = None,
) -> list[str]:
    labels = []
    if signals["faces"] >= 0.35:
        labels.append("faces")
    if signals["smiles"] >= 0.4:
        labels.append("smiles")
    if signals["dancing"] >= 0.4:
        labels.append("dancing")
    if signals["motion"] >= 0.4:
        labels.append("motion")
    if signals["camera_movement"] >= 0.35:
        labels.append("camera_movement")
    if emotions:
        dom, conf = dominant_emotion(emotions)
        if conf >= 0.45:
            labels.append(dom)
        if float(emotions.get("romantic", 0.0) or 0.0) >= 0.5:
            labels.append("romantic")
        if float(emotions.get("celebration", 0.0) or 0.0) >= 0.5 and "dancing" not in labels:
            labels.append("celebration")
    vis = vision or {}
    if float(vis.get("eye_contact", 0.0) or 0.0) >= 0.55:
        labels.append("eye_contact")
    if float(vis.get("detail_closeup", 0.0) or 0.0) >= 0.45:
        labels.append("closeup")
    if float(vis.get("hand_focus", 0.0) or 0.0) >= 0.45:
        labels.append("hands")
    if float(vis.get("wide_crowd", 0.0) or 0.0) >= 0.45:
        labels.append("crowd")
    if float(vis.get("embrace", 0.0) or 0.0) >= 0.45:
        labels.append("hug")
    if float(vis.get("walking_entry", 0.0) or 0.0) >= 0.45:
        labels.append("walking")
    if not labels:
        labels.append("ambient")
    seen = set()
    out = []
    for lab in labels:
        if lab not in seen:
            seen.add(lab)
            out.append(lab)
    return out


def _score_scene(signals: dict[str, float]) -> float:
    return _clamp01(sum(signals[k] * WEIGHTS[k] for k in WEIGHTS))


def _pose_energy(landmarks) -> float:
    """Average activity of wrists/ankles relative to hip center."""
    lm = landmarks.landmark
    try:
        hip = np.array(
            [
                (lm[POSE_LEFT_HIP].x + lm[POSE_RIGHT_HIP].x) / 2.0,
                (lm[POSE_LEFT_HIP].y + lm[POSE_RIGHT_HIP].y) / 2.0,
            ]
        )
        parts = [
            np.array([lm[i].x, lm[i].y]) - hip
            for i in (POSE_LEFT_WRIST, POSE_RIGHT_WRIST, POSE_LEFT_ANKLE, POSE_RIGHT_ANKLE)
            if lm[i].visibility > 0.4
        ]
    except (IndexError, AttributeError):
        return 0.0

    if not parts:
        return 0.0
    norms = [float(np.linalg.norm(p)) for p in parts]
    return float(np.mean(norms))


def _analyze_scene_frames(
    frames_bgr: list[np.ndarray],
    face_detector,
    face_mesh,
    pose,
) -> dict[str, Any]:
    """Run detectors across sampled frames for one scene (includes Emotion Detection)."""
    if not frames_bgr:
        empty = {k: 0.0 for k in WEIGHTS}
        emotions = emotion_confidences(
            faces=0.0, smiles=0.0, dancing=0.0, motion=0.0, camera_movement=0.0
        )
        return {
            "signals": empty,
            "emotions": emotions,
            "face_count_avg": 0.0,
            "sample_frames": 0,
            "quality_score": 0.0,
            "labels": ["ambient"],
            "vision": {},
        }

    face_counts: list[int] = []
    smile_scores: list[float] = []
    eye_scores: list[float] = []
    brow_scores: list[float] = []
    pose_energies: list[float] = []
    motion_mags: list[float] = []
    camera_mags: list[float] = []
    hand_focus_scores: list[float] = []
    face_area_scores: list[float] = []

    prev_gray: Optional[np.ndarray] = None

    for frame in frames_bgr:
        h, w = frame.shape[:2]
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        face_result = face_detector.process(rgb)
        n_faces = len(face_result.detections) if face_result.detections else 0
        face_counts.append(n_faces)
        if face_result.detections:
            areas = []
            for det in face_result.detections:
                bb = det.location_data.relative_bounding_box
                areas.append(float(max(0.0, bb.width * bb.height)))
            if areas:
                face_area_scores.append(max(areas))

        smile = 0.0
        eye_open = 0.35
        brow = 0.3
        mesh_result = face_mesh.process(rgb)
        if mesh_result.multi_face_landmarks:
            affects = [
                _face_affect_from_mesh(face_lms, w, h)
                for face_lms in mesh_result.multi_face_landmarks
            ]
            smile = float(np.mean([a["smile"] for a in affects]))
            eye_open = float(np.mean([a["eye_open"] for a in affects]))
            brow = float(np.mean([a["brow_raise"] for a in affects]))
        smile_scores.append(smile)
        eye_scores.append(eye_open)
        brow_scores.append(brow)

        pose_result = pose.process(rgb)
        energy = 0.0
        if pose_result.pose_landmarks:
            energy = _pose_energy(pose_result.pose_landmarks)
            hand_focus_scores.append(_hand_focus_score(pose_result.pose_landmarks))
        pose_energies.append(energy)

        if prev_gray is not None:
            flow = cv2.calcOpticalFlowFarneback(
                prev_gray,
                gray,
                None,
                0.5,
                3,
                15,
                3,
                5,
                1.2,
                0,
            )
            mag, _ang = cv2.cartToPolar(flow[..., 0], flow[..., 1])
            cam = float(np.median(mag))
            residual = float(np.mean(np.maximum(mag - cam, 0.0)))
            camera_mags.append(cam)
            motion_mags.append(residual)
        prev_gray = gray

    face_avg = float(np.mean(face_counts)) if face_counts else 0.0
    faces_signal = _clamp01(face_avg / 2.0)
    smiles_signal = _clamp01(float(np.mean(smile_scores)) if smile_scores else 0.0)
    eye_signal = _clamp01(float(np.mean(eye_scores)) if eye_scores else 0.35)
    brow_signal = _clamp01(float(np.mean(brow_scores)) if brow_scores else 0.3)

    if len(pose_energies) >= 2:
        dance = float(np.std(pose_energies) * 4.0 + np.mean(pose_energies))
    else:
        dance = float(pose_energies[0]) if pose_energies else 0.0
    dancing_signal = _clamp01(dance)

    motion_signal = _clamp01((float(np.mean(motion_mags)) if motion_mags else 0.0) / 3.0)
    camera_signal = _clamp01((float(np.mean(camera_mags)) if camera_mags else 0.0) / 4.0)

    signals = {
        "faces": round(faces_signal, 4),
        "smiles": round(smiles_signal, 4),
        "dancing": round(dancing_signal, 4),
        "motion": round(motion_signal, 4),
        "camera_movement": round(camera_signal, 4),
    }
    emotions = emotion_confidences(
        faces=faces_signal,
        smiles=smiles_signal,
        dancing=dancing_signal,
        motion=motion_signal,
        camera_movement=camera_signal,
        eye_open=eye_signal,
        brow_raise=brow_signal,
        face_count_avg=face_avg,
    )
    quality = round(_score_scene(signals), 4)
    vision = _vision_signals_from_analysis(
        face_avg=face_avg,
        faces_signal=faces_signal,
        eye_signal=eye_signal,
        motion_signal=motion_signal,
        camera_signal=camera_signal,
        dancing_signal=dancing_signal,
        hand_focus_scores=hand_focus_scores,
        face_area_scores=face_area_scores,
        emotions=emotions,
    )
    labels = _labels_from_signals(signals, emotions, vision=vision)

    return {
        "signals": signals,
        "emotions": emotions,
        "face_count_avg": round(face_avg, 3),
        "sample_frames": len(frames_bgr),
        "quality_score": quality,
        "labels": labels,
        "vision": vision,
    }


def _sample_frames(
    cap: cv2.VideoCapture,
    start_sec: float,
    end_sec: float,
    sample_fps: float,
    max_frames: int = 24,
) -> list[np.ndarray]:
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    duration = max(0.0, end_sec - start_sec)
    if duration <= 0:
        return []

    n = int(max(1, min(max_frames, round(duration * sample_fps))))
    times = np.linspace(start_sec, max(start_sec, end_sec - 1.0 / fps), n)
    frames: list[np.ndarray] = []
    for t in times:
        cap.set(cv2.CAP_PROP_POS_MSEC, float(t) * 1000.0)
        ok, frame = cap.read()
        if ok and frame is not None:
            h, w = frame.shape[:2]
            if w > 640:
                scale = 640.0 / w
                frame = cv2.resize(frame, (640, int(h * scale)))
            frames.append(frame)
    return frames


def detect_highlights(
    file_path: str | Path,
    *,
    scenes: Optional[list[dict]] = None,
    top_n: int = 10,
    sample_fps: float = 2.0,
    threshold: float = 27.0,
    min_scene_len: float = 0.5,
    min_score: float = 0.0,
) -> dict:
    """
    Analyze a video and return ranked highlight scenes with quality scores
    and Emotion Detection confidences.
    """
    path = Path(file_path)
    if not path.is_file():
        raise HighlightDetectionError(f"File not found: {path}")

    try:
        import mediapipe as mp
    except ImportError as exc:
        raise HighlightDetectionError(
            "MediaPipe is not installed. Run: pip install mediapipe==0.10.14"
        ) from exc

    if not scenes:
        try:
            detected = detect_scenes(
                path, threshold=threshold, min_scene_len=min_scene_len, split_clips=False
            )
            scenes = detected["scenes"]
        except SceneDetectionError as exc:
            raise HighlightDetectionError(str(exc)) from exc

    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise HighlightDetectionError(f"Cannot open video: {path}")

    mp_face = mp.solutions.face_detection
    mp_mesh = mp.solutions.face_mesh
    mp_pose = mp.solutions.pose

    scored: list[dict] = []
    try:
        with mp_face.FaceDetection(model_selection=0, min_detection_confidence=0.5) as face_detector, \
             mp_mesh.FaceMesh(
                 static_image_mode=True,
                 max_num_faces=4,
                 refine_landmarks=True,
                 min_detection_confidence=0.5,
             ) as face_mesh, \
             mp_pose.Pose(
                 static_image_mode=True,
                 model_complexity=1,
                 enable_segmentation=False,
                 min_detection_confidence=0.5,
             ) as pose:

            for scene in scenes:
                start = float(scene.get("start_time", 0.0))
                end = float(scene.get("end_time", start))
                frames = _sample_frames(cap, start, end, sample_fps)
                analysis = _analyze_scene_frames(frames, face_detector, face_mesh, pose)
                scored.append(
                    {
                        "scene_index": int(scene.get("index", len(scored))),
                        "start_time": start,
                        "end_time": end,
                        "duration": round(max(0.0, end - start), 3),
                        "quality_score": analysis["quality_score"],
                        "signals": analysis["signals"],
                        "emotions": analysis["emotions"],
                        "labels": analysis["labels"],
                        "face_count_avg": analysis["face_count_avg"],
                        "sample_frames": analysis["sample_frames"],
                    }
                )
    finally:
        cap.release()

    ranked = sorted(scored, key=lambda s: s["quality_score"], reverse=True)
    highlights = []
    for rank, item in enumerate(ranked, start=1):
        if item["quality_score"] < min_score:
            continue
        highlights.append({"rank": rank, **item})
        if len(highlights) >= top_n:
            break

    for i, h in enumerate(highlights, start=1):
        h["rank"] = i

    overall = float(np.mean([s["quality_score"] for s in scored])) if scored else 0.0

    return {
        "file_path": str(path),
        "scene_count": len(scenes),
        "highlight_count": len(highlights),
        "highlights": highlights,
        "overall_score": round(_clamp01(overall), 4),
        "all_scenes_scored": scored,
    }


def detect_highlights_safe(file_path: str | Path, **kwargs) -> dict:
    try:
        path = (
            resolve_video_path(str(file_path))
            if not Path(file_path).is_absolute()
            else Path(file_path)
        )
        return detect_highlights(path, **kwargs)
    except HighlightDetectionError as exc:
        logger.exception("Highlight detection failed for %s", file_path)
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except HTTPException:
        raise

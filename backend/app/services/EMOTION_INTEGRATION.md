# Emotion Detection — Integration Points (Phase 5)

Emotion Detection extends **existing Highlight Analysis**. It is **not** a
separate duplicate CV / analysis module.

Classes (confidence 0–1 each):

- Happy
- Romantic
- Emotional
- Calm
- Celebration
- Excited

Rendering and TimelinePlan are **not** modified.

## Where it lives

```
backend/app/services/highlight_detection_service.py
  emotion_confidences()      ← confidence scores
  dominant_emotion()
  _face_affect_from_mesh()   ← mouth / eye / brow cues (same Face Mesh pass)
  _analyze_scene_frames()    ← attaches `emotions` per scene
  detect_highlights()        ← returns emotions on each scored scene

backend/app/services/EMOTION_INTEGRATION.md   ← this document
```

## Pipeline

```
Uploads
  → Scene detection
  → Highlight Analysis (+ Emotion Detection, same MediaPipe pass)
  → scenes_from_highlights → Scene.emotions + Scene.emotion
  → scene_to_analysis → ClipAnalysis.emotions (EmotionFeatures)
  → Story Planner (score_clip_for_phase / arc reweight)
  → Candidate Scoring (_emotion_match)
  → TimelinePlan → Renderer   [UNCHANGED]
```

## Integration points

### 1. Highlight Analysis (producer)

**File:** `highlight_detection_service.py`

- Reuses Face Mesh already used for smiles
- Adds eye openness + brow raise affect cues
- Blends with faces / smiles / dancing / motion / camera → six confidences
- Each scored scene includes `"emotions": { happy, romantic, emotional, calm, celebration, excited }`

### 2. Highlight schema (additive)

**File:** `backend/app/schemas/highlight.py`

- Optional `EmotionConfidences` on `HighlightClip`
- Existing clients ignoring the field keep working

### 3. Scene carrier

**File:** `backend/app/services/timeline/models.py`

- `Scene.emotions: Dict[str, float]`
- Scalar `Scene.emotion` remains as aggregate for legacy scoring

**File:** `backend/app/services/timeline/generator.py` — `scenes_from_highlights`

- Maps highlight `emotions` → `Scene.emotions`
- Aggregates scalar `emotion` from class confidences (+ smiles fallback)

### 4. ClipAnalysis adapter

**File:** `backend/app/services/decision_engine/models.py` — `EmotionFeatures`

**File:** `backend/app/services/decision_engine/analysis.py` — `scene_to_analysis`

- Builds `ClipAnalysis.emotions`
- Feeds story affinity / romantic / celebration / scalar `scores.emotion`

### 5. Story Planning (consumer)

**File:** `backend/app/services/decision_engine/story.py`

- `score_clip_for_phase` — phase boosts from emotion classes
- `_reweight_shares_from_analyses` — arc nudges from pool class averages

### 6. Candidate Scoring (consumer)

**File:** `backend/app/services/decision_engine/candidates/scorer.py`

- `_emotion_match` matches soft vs energetic edit grammar to dominant emotion

## Explicit non-integrations

| Component | Status |
|-----------|--------|
| Separate `emotion_detection/` CV package | **Not created** (no duplicate analysis) |
| `timeline_plan/models.py` | **Not modified** |
| `render/engine.py` | **Not modified** |
| New public emotion API endpoint | **Not added** |

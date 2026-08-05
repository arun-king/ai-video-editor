# Music Structure — Integration Points (Phase 6)

Extends **existing Beat Detection**. Does **not** rewrite `detect_beats`.

Sections (with start/end timestamps):

- Intro
- Verse
- Pre-Chorus
- Chorus
- Bridge
- Drop
- Outro

Rendering and TimelinePlan are **not** modified.

## Where it lives

```
backend/app/services/beat_detection_service.py
  detect_beats()                    ← UNCHANGED core
  detect_beats_with_structure()     ← extension entry (reuses detect_beats)

backend/app/services/music_structure_service.py
  detect_music_structure()          ← section timestamps
  annotate_beats_with_structure()   ← stamps Beat.section
  detect_beats_with_structure()     ← beats + sections payload

backend/app/services/MUSIC_STRUCTURE_INTEGRATION.md
```

## Pipeline

```
Audio upload
  → detect_beats()                         [existing, unchanged]
  → detect_music_structure(beat_result=…)  [NEW extension]
  → annotate Beat.section from spans
  → scene_to_analysis → MusicFeatures.section + .structure
  → Story Planner (_music_for_phase / music_fit)
  → Candidate Scoring (_music_match)
  → TimelinePlan → Renderer                [UNCHANGED]
```

## Integration points

### 1. Beat Detection extension (producer)

**Files:** `beat_detection_service.py`, `music_structure_service.py`

- `detect_beats` algorithm untouched
- Structure uses energy / novelty on top of reused beat metadata
- Returns `sections: [{label, start, end}, ...]`

### 2. Beat API (additive)

**Files:** `schemas/beat.py`, `api/v1/endpoints/beats.py`

- Optional `sections` on `BeatDetectionResult`
- Endpoint calls `detect_beats_with_structure_safe`
- Persists `sections` inside `Music.beats` JSON

### 3. Event generate (call site)

**File:** `event_steps/generate.py`

- After `detect_beats`, runs `detect_music_structure(..., beat_result=…)`
- `_beats_from_detection(..., sections=…)` annotates beats
- Writes `{step_id}_music_structure.json` beside other artifacts

### 4. Shared beat builder

**File:** `timeline/music_analysis.py` — `beats_from_timestamps(..., sections=optional)`

### 5. Analysis adapter

**File:** `decision_engine/analysis.py`

- `MusicFeatures.structure` — full song spans
- `MusicFeatures.section` / `section_start` / `section_end` — active span at music time
- Prefers structure labels over progress heuristics

### 6. Story Planner (consumer)

**File:** `decision_engine/story.py` — `_music_for_phase` includes `pre-chorus` / `drop`

### 7. Candidate Scoring (consumer)

**File:** `decision_engine/candidates/scorer.py` — `_music_match` handles pre-chorus / drop / intro / structure presence

### 8. Critic alignment

**File:** `decision_engine/critic/critic.py` — `_STORY_MUSIC` updated for new labels

## Explicit non-integrations

| Component | Status |
|-----------|--------|
| `detect_beats` core algorithm | **Not rewritten** |
| `timeline_plan/models.py` | **Not modified** |
| `render/engine.py` | **Not modified** |

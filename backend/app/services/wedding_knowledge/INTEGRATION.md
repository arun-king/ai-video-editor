# Wedding Knowledge Engine — Integration

Teaches the editor to recognize **wedding events** (bride entry, pheras, vidaai, …)
instead of only generic CV scene types (`faces`, `dancing`, …).

Feeds Story Planning. Does **not** modify TimelinePlan or rendering.

## Detected event fields

Every recognized event includes:

| Field | Meaning |
|-------|---------|
| `event_type` | Wedding event id (`bride_entry`, `pheras`, …) |
| `importance` | Narrative importance (0–1) |
| `emotional_weight` | Emotional intensity (0–1) |
| `recommended_pacing` | `slow` \| `medium` \| `fast` |
| `preferred_transition_categories` | e.g. `soft`, `luxury`, `dynamic` |
| `preferred_camera_motion` | e.g. `slow_zoom`, `hold` |
| `recommended_clip_duration` | Preferred clip length (seconds) |

Also carries `story_phase` (+ secondary phases) for arc mapping.

## Package

```
wedding_knowledge/
  models.py       WeddingEventKnowledge, WeddingEventAnnotation
  catalog.py      Canonical knowledge base + step→event hints
  classifier.py   Scene → wedding event recognition
  __init__.py
```

## Pipeline wiring

```
Highlight Analysis (MediaPipe vision signals)
  → Person Tracking → Wedding Knowledge Engine (cue + vision fusion)
  → Scene enrichment → scene_to_analysis → ClipAnalysis.wedding_event
  → build_story_plan / score_clip_for_phase → DecisionOrchestrator
  → CandidateScorer (+ Cinematic Rules + Shot Grammar) → TimelinePlan
```

Vision signals (`eye_contact`, `hand_focus`, `detail_closeup`, `walking_entry`, …)
are computed in `highlight_detection_service.py` and fused in `wedding_knowledge/vision.py`.

## Story Planning integration

1. **`analysis.scene_to_analysis`** — boosts `phase_affinity` / `story_importance` from event metadata.
2. **`story.score_clip_for_phase`** — wedding event↔phase fit term.
3. **`story._reweight_shares_from_analyses`** — arc shares follow event→phase mass.
4. **`StoryPhasePlan`** (additive) — `event_types`, pacing, preferred transitions/motion, clip duration aggregated per phase.

## Non-goals

- No renderer / FFmpeg changes
- No TimelinePlan schema break
- Birthday / ear-piercing contexts get a soft `general` annotation (engine is wedding-focused)

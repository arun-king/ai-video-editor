# Editor Critic — Phase 8 Improvements

Improves the **existing** `EditorCritic` (does not replace it).

Public API stays compatible:

- `EditorCritic.critique(plan, profile=...)`
- `CriticReport` (additive: `regen_segments`)
- `clips_requiring_regeneration` (still populated; segment-capped)

## Detections

| Area | Issue codes (examples) |
|------|------------------------|
| Transition repetition | `transition_repetition`, `transition_adjacent_repeat` |
| Motion repetition | `motion_repetition`, `motion_adjacent_repeat` |
| Effect repetition | `effect_repetition`, `effect_adjacent_repeat` |
| Poor pacing | `poor_pacing`, `pacing_jump`, `phase_stuck` |
| Weak emotional flow | `weak_emotional_flow`, `emotional_bridge_weak`, `emotion_style_clash` |
| Weak music sync | `weak_music_sync`, `beat_offset` |
| Story inconsistencies | `story_inconsistency` |

## Segment-scoped regeneration

- Critic groups flagged clips into contiguous `RegenSegment`s.
- `max_regen_fraction` (~45%) caps how many clips can be flagged — never the whole timeline.
- Orchestrator re-decides **only** flagged slots; unflagged creative decisions and timeline windows stay.
- Plan meta: `regen_mode: segment_scoped`.

## Files

- `critic/models.py` — additive `RegenSegment` + `CriticReport.regen_segments`
- `critic/critic.py` — `editor_critic_v2` detections + segment grouping
- `orchestrator/orchestrator.py` — segment-scoped `_regenerate_flagged` guards

## Non-goals

- No renderer / FFmpeg / TimelinePlan schema breaks
- No full-timeline regeneration

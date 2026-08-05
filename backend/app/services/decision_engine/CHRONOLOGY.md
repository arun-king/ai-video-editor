# Chronological Story Arc — Integration

Orders story phases by **detected wedding events in footage time**
(``ClipAnalysis.source_start`` / ``source_end``), not only style ``arc_shares``.

## Flow

1. Wedding Knowledge tags each clip with ``story_phase`` + confidence
2. `chronology.py` aggregates duration-weighted shares per phase
3. Phases sort by earliest footage midpoint (prep → ceremony → dance → ending)
4. `build_story_plan` blends footage shares with style arc when confidence ≥ 0.2
5. `StoryPlan.phases` list follows chronological order → `assign_phase_for_time`
   maps output timeline **t** to narrative phases in day order

## StoryPlan fields (additive)

- `chronology_mode`: `style` | `blended` | `footage`
- `chronology_confidence`: 0–1
- `footage_phase_order`: phase ids sorted by source media time

## Fallback

When event detection is weak, behavior matches pre-chronology planning (style arc only).

## Non-goals

- No renderer / TimelinePlan schema changes
- Does not reorder source clips — only output story phase assignment

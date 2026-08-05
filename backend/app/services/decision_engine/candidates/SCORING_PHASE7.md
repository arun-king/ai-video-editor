# Candidate Scoring — Phase 7 Improvements

Improves the **existing** `CandidateScorer` (does not replace it).

Public API stays compatible:

- `score_candidate(...)`
- `score_candidates(...)`
- `score(...)` (legacy)
- `ScoreBreakdown` / `ScoredCandidate` (additive fields)

## New / improved dimensions

| Dimension | Field |
|-----------|--------|
| Story continuity | `story_continuity` |
| Person continuity | `person_continuity` |
| Emotion continuity | `emotion_continuity` |
| Music phrase alignment | `music_phrase_alignment` |
| Highlight importance | `highlight_importance` (improved) |
| Transition diversity | `transition_diversity` |
| Motion diversity | `motion_diversity` |
| Effect diversity | `effect_diversity` |

Original fields (`story_match`, `music_match`, `emotion_match`, `visual_continuity`,
`style_match`, `variety`, `camera_stability`, penalties) remain.

## Files

- `candidates/models.py` — additive `ScoreBreakdown` fields (defaults for compat)
- `candidates/scorer.py` — extended scoring + detailed breakdown
- `orchestrator/orchestrator.py` — passes `HistoryManager` into scorer so diversity works

## Non-goals

- No renderer / TimelinePlan changes
- No replacement of CandidateScorer class or method signatures

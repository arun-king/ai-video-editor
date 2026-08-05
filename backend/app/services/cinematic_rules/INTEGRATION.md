# Cinematic Rules Engine — Integration

Influences **Candidate Scoring** for cinematic wedding moments.

## Moments

- Emotional moments
- Eye contact
- Hugs
- Ring exchange
- Bride entry
- First dance

## Behavior

- Detects moments from ClipAnalysis (wedding events, emotions, labels, persons, phase)
- Adjusts candidate **scores** toward preferred transition *categories*, motions,
  duration, and against aggressive FX
- **Does not** hardcode or assign transition names
- **Does not** modify rendering / TimelinePlan

## Wiring

`CandidateScorer.score_candidate` applies `CinematicRulesEngine.adjust_score`
after the base weighted sum, then folds the signed delta into `final_score`.

Additive on `ScoreBreakdown`:

- `cinematic_rules_adjustment`
- `cinematic_rule_ids`

## Package

```
cinematic_rules/
  models.py
  rules.py
  engine.py
  __init__.py
```

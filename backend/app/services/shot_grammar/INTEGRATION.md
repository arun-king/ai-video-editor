# Shot Grammar Engine — Integration

Sequences **action → reaction** pairs by adjusting Candidate Scores only.

## Rules (examples)

| Pair | Effect |
|------|--------|
| ring_exchange → guest_reactions | Soft reaction cut after ring detail |
| vows/ceremony → guest_reactions | Audience tears / applause grammar |
| bride_entry → guest_reactions | Crowd faces after entrance |
| dance/celebration → emotional | Breath after energy peak |
| ceremony → ring_exchange | Detail insert on ring moment |
| reception → first_dance | Romantic couple dance grammar |

## Wiring

`CandidateScorer` applies `ShotGrammarEngine.adjust_score(..., previous_analysis=...)`
alongside Cinematic Rules. Additive on `ScoreBreakdown`:

- `shot_grammar_adjustment`
- `shot_grammar_rule_ids`

## Non-goals

- No hardcoded transition assignment
- No renderer / TimelinePlan changes

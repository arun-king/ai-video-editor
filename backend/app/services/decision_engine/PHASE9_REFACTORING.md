# Phase 9 — Duplicate Systems Consolidation Report

## Goal

Find duplicate style / selector / scoring / planning / history systems and
consolidate **shared data + adapters** into one implementation **without**
changing product behavior or breaking backward-compatible imports.

Canonical creative path remains:

`run_decision_flow` → `DecisionOrchestrator` → `TimelinePlan`

---

## What was analyzed

| Cluster | Duplicates found | Outcome |
|---------|------------------|---------|
| Style systems | `StyleProfile` vs `StylePreset` | **Not merged** (different jobs). Shared id normalization + common aliases only. |
| Selector systems | `selectors.py` + `selection/*` façades vs `CandidateGenerator` | Catalog unified; façades kept for BC; `TransitionSelector` phase kwarg fixed. |
| Scoring systems | `CandidateScorer` + `AntiRepetitionEngine` + `EditorCritic` + legacy `timeline.scoring` | **Not merged** (different stages / pipelines). Shared motion/FX token sets only. |
| Planning systems | Orchestrator vs `plan_edit` vs `/timeline` | **Not merged** (different outputs). Context stubs → adapters over single story/music helpers. |
| History systems | `EditHistory` vs `HistoryManager` | **Not merged**. Single `duration_band` + shared `HistoryView` adapter. |

---

## Changes made (every change)

### 1. New package: `decision_engine/shared/`

Single home for primitives that were copy-pasted:

| Module | Owns |
|--------|------|
| `shared/bands.py` | `duration_band()` |
| `shared/catalogs.py` | `TRANSITION_CATALOG` |
| `shared/tokens.py` | `SOFT_MOTIONS`, `ENERGY_MOTIONS`, `AGGRESSIVE_FX` |
| `shared/style_ids.py` | `normalize_style_key()`, `COMMON_STYLE_ALIASES` |
| `shared/history_view.py` | `HistoryView` (ex-`_HistoryView`) |

### 2. Transition catalog — one table

**Before:** identical dict in `selectors._TRANSITIONS` and `candidates/palettes.TRANSITION_CATALOG`.

**After:** catalog lives in `shared/catalogs.py`.

- `candidates/palettes.py` re-exports `TRANSITION_CATALOG`
- `selectors.py` sets `_TRANSITIONS = TRANSITION_CATALOG` (BC for any code poking `_TRANSITIONS`)

**Behavior:** unchanged (same tuples).

### 3. Duration band — one function

**Before:** `history.duration_band` and `HistoryRecord.duration_band` property duplicated thresholds (`<1.6` / `<3.2`).

**After:**

- Logic in `shared/bands.py`
- `history.duration_band` re-exports it (imports of `from ...history import duration_band` still work)
- `HistoryRecord.duration_band` calls the shared function

**Behavior:** unchanged.

### 4. History adapter — one class

**Before:** `_HistoryView` lived only inside `anti_repetition/engine.py`.

**After:** moved to `shared/history_view.py` as `HistoryView`; engine imports it as `_HistoryView` so all call sites keep working.

`shared/__init__.py` loads `HistoryView` lazily via `__getattr__` to avoid a circular import with `history.py`.

**Behavior:** method-for-method identical to the previous private class.

### 5. Shared edit tokens (identical subsets only)

**Before:** `SOFT_MOTIONS` / `ENERGY_MOTIONS` / `AGGRESSIVE_FX` duplicated in scorer + critic.

**After:** owned by `shared/tokens.py`; both modules import aliases.

**Intentionally NOT unified:** soft/hard **transition** frozensets (scorer puts `soft_cut` in both soft and hard; critic keeps them disjoint and includes `none` in soft). Unifying those would change scores/critic issues.

### 6. Style id normalization

**Before:** `get_profile` and `get_preset` each stripped/aliased style ids separately.

**After:**

- Shared `normalize_style_key` + `COMMON_STYLE_ALIASES` (`luxury`, `reel`, `cinema`, `film`)
- `get_profile` still falls back to `cinematic` and keeps profile-only ids
- `get_preset` still raises `KeyError` and keeps preset-only aliases (`wedding`, `instagram`, `ig`)

**Behavior:** resolving common aliases yields the same targets as before. Preset-only aliases were **not** added to `get_profile` (that would change creative fallbacks).

### 7. Selector façade fix (compat)

`TransitionSelector.select` previously forwarded `phase=` into `decide_transition`, which does not accept `phase` (would `TypeError` if called).

**After:** `phase` is accepted on the façade API but discarded (same pattern as `music`/`story`).

**Behavior:** orchestrator path unchanged (does not use this façade). Legacy façade now matches `decide_transition` signature.

### 8. Context adapters

- `StoryContext` delegates `phase_at` / `score_clip_for_phase` to `story.py`
- `MusicContext` delegates section/beat queries to `music_structure_service` + beat list

Still unused by the orchestrator; no production behavior change. Removes dead `NotImplementedError` stubs that duplicated story/music APIs.

### 9. Docs

- Package `__init__.py` layout notes `shared/`
- This report: `decision_engine/PHASE9_REFACTORING.md`

---

## Explicitly NOT changed (dangerous consolidations avoided)

1. **Did not merge** `CandidateScorer` + `AntiRepetitionEngine` + `EditorCritic` — different pipeline stages.
2. **Did not replace** `HistoryManager` with `EditHistory` (or delete either) — both still needed; bridge via `HistoryView`.
3. **Did not merge** `StyleProfile` into `StylePreset` — creative priors vs render/tech preset.
4. **Did not delete** `styles.variety` / `timeline.scoring` — live `/timeline` path.
5. **Did not unify** `TransitionDecision` ↔ `TransitionSpec` / `EditingPlan` ↔ `TimelinePlan` — adapters in `apply.py` remain.
6. **Did not collapse** orchestrator into `plan_edit` — v1 legacy export kept.
7. **Did not swap** `history.filter_*` with anti-rep soft reweight APIs.
8. **Did not modify** rendering / FFmpeg / TimelinePlan schema.

---

## Backward compatibility

| Import / API | Status |
|--------------|--------|
| `from ...history import duration_band` | Works (re-export) |
| `from ...candidates.palettes import TRANSITION_CATALOG` | Works (re-export) |
| `selectors._TRANSITIONS` | Works (alias to catalog) |
| `selection.TransitionSelector` etc. | Works (façades) |
| `plan_edit` / `EditingPlan` | Unchanged |
| `run_decision_flow` / `DecisionOrchestrator` | Unchanged |
| `get_profile` / `get_preset` | Same resolution outcomes for prior inputs |
| Public scorer / critic / anti-rep method signatures | Unchanged |

---

## Verification notes

Smoke checks should confirm:

1. `TRANSITION_CATALOG is selectors._TRANSITIONS` (same object)
2. `duration_band(1.0|2.0|4.0)` → short|medium|long from both `history` and `HistoryRecord`
3. `get_profile("luxury")` / `get_preset("luxury")` → `luxury_wedding`
4. `AntiRepetitionEngine` still constructs via shared `HistoryView`
5. Critic + scorer still import shared motion/FX tokens

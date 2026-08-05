# Person Tracking — Integration Points (Phase 4)

Person Tracking is **project-scoped only**. Faces are matched across clips
uploaded for the current project / generate run. There is **no** external
face-recognition gallery and **no** identity lookup outside the upload set.

TimelinePlan and the renderer are intentionally **not** modified in Phase 4.

## Package

```
backend/app/services/person_tracking/
  __init__.py          Public exports
  models.py            PersonRole, PersonTrack, PersonContinuity, ProjectPersonGraph
  embeddings.py        Project-local appearance vectors (HSV/spatial/texture)
  detector.py          MediaPipe face observations from local uploads
  matcher.py           Stable person_NNN IDs via cosine clustering
  roles.py             Bride / Groom / Family / Guests assignment
  continuity.py        Scene / ClipAnalysis continuity helpers
  tracker.py           track_project_people() entry point
  INTEGRATION.md       This document
```

## Pipeline position

```
Uploads (project clips)
  → Scene detection + Highlight Analysis          [existing]
  → Person Tracking (NEW)                         [this module]
  → Scene enrichment (person_ids / roles)         [Scene fields]
  → scene_to_analysis → ClipAnalysis.persons      [Decision Engine analysis]
  → Story Planner (build_story_plan / score_clip) [uses continuity]
  → Decision Orchestrator → TimelinePlan          [UNCHANGED schema]
  → Renderer                                      [UNCHANGED]
```

## Integration points

### 1. Event step generate (call site)

**File:** `backend/app/services/event_steps/generate.py`

After `_collect_scenes_for_sources(...)` and **before** `run_decision_flow(...)`:

- Resolve local paths for step video sources
- Call `track_project_people_safe(sources, scenes, project_id=..., step_id=..., event_type=...)`
- Optionally `save_person_graph(...)` beside step artifacts (`{step_id}_person_graph.json`)
- Scenes are mutated in-place with person continuity fields

No new HTTP API endpoints.

### 2. Scene model (analysis carrier)

**File:** `backend/app/services/timeline/models.py`

Optional fields (defaults keep older callers working):

- `person_ids: List[str]`
- `person_roles: List[str]`
- `person_continuity: float`
- `has_bride` / `has_groom` / `has_family` / `has_guests` / `couple_present`

These feed analysis only — they are **not** TimelinePlan fields.

### 3. ClipAnalysis (Story Planner input)

**File:** `backend/app/services/decision_engine/models.py`

- `PersonContinuity` re-exported / mirrored as `ClipAnalysis.persons`
- Populated by `scene_to_analysis` from Scene person fields

### 4. Analysis adapter

**File:** `backend/app/services/decision_engine/analysis.py`

`scene_to_analysis` copies Scene person fields into `ClipAnalysis.persons`
and lightly boosts story affinity when bride/groom/couple are present.

### 5. Story Planner (consumer)

**File:** `backend/app/services/decision_engine/story.py`

- `score_clip_for_phase` — continuity / role boosts (ceremony, emotional, ending, celebration, …)
- `_reweight_shares_from_analyses` — arc share nudges when the pool has bride/groom/family/guests

### 6. Explicit non-integrations (Phase 4)

| Component | Status |
|-----------|--------|
| `timeline_plan/models.py` | **Not modified** |
| `render/engine.py` | **Not modified** |
| Public REST APIs | **Not modified** |
| External face ID DB | **Not used** |

## Roles

| Role | Meaning inside project |
|------|-------------------------|
| `bride` | Most prominent / step-hinted primary subject (or wedding bride) |
| `groom` | Second primary / groom-hinted subject |
| `family` | Recurring mid-prominence people |
| `guests` | Remaining / crowd faces |

Step catalog IDs (`bride_entry_female`, `groom_individual`, `family_joy`, …)
supply soft priors only.

## Identity policy

1. Observations come only from paths in the current `sources` list.
2. Matching uses project-local appearance embeddings (not biometric FR).
3. Stable IDs (`person_001`, …) are valid only inside that `ProjectPersonGraph`.
4. Graphs from different projects must never be merged for identity.

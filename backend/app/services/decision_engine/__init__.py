"""
Decision Engine — sole creative authority for editing decisions.

Unified Decision Flow
---------------------
Analysis → Story Planner → Decision Engine → TimelinePlan → Renderer

Person Tracking (Phase 4) enriches Analysis / Story Planner inputs with
project-scoped person continuity (Bride/Groom/Family/Guests). TimelinePlan
and the renderer are unchanged.

Orchestrator execution order
----------------------------
Analysis → Story Planning → Candidate Generation → Candidate Scoring
→ Anti-Repetition → Timeline Builder → Editor Critic → TimelinePlan

Canonical entry point: ``decision_engine.flow.run_decision_flow``.

Package layout
--------------
flow.py             Unified Decision Flow entry + execution helpers
orchestrator/       DecisionOrchestrator — control plane
shared/             Single catalogs / bands / tokens / HistoryView (Phase 9)
context/            MusicContext, StoryContext (adapters over story/music)
history_manager/    HistoryManager
candidates/         CandidateGenerator, CandidateScorer
anti_repetition/    AntiRepetitionEngine
selection/          Legacy façades over selectors.py
timeline_plan/      TimelinePlan model + TimelineBuilder
trace/              DecisionTrace (why-explanations; wired via orchestrator)
critic/             EditorCritic
apply.py            TimelinePlan → RenderClip token translation only

Runtime compatibility
---------------------
``plan_edit`` / ``EditingPlan`` remain available for legacy callers.
New flows should use ``run_decision_flow`` → ``TimelinePlan``.
"""

from __future__ import annotations

from app.services.decision_engine.engine import plan_edit
from app.services.decision_engine.flow import (
    execution_render_options,
    run_decision_flow,
    timeline_plan_to_execution_clips,
)
from app.services.decision_engine.models import EditingPlan
from app.services.decision_engine.orchestrator import DecisionOrchestrator, OrchestratorResult
from app.services.decision_engine.timeline_plan import TimelineClipPlan, TimelinePlan

__all__ = [
    "plan_edit",
    "EditingPlan",
    "TimelinePlan",
    "TimelineClipPlan",
    "DecisionOrchestrator",
    "OrchestratorResult",
    "run_decision_flow",
    "timeline_plan_to_execution_clips",
    "execution_render_options",
]

"""Event type catalogs — guided step lists for wedding / birthday / ear piercing."""

from __future__ import annotations

from typing import Any, Dict, List


EVENT_CATALOG: Dict[str, Dict[str, Any]] = {
    "wedding": {
        "id": "wedding",
        "label": "Wedding",
        "description": "Eight-step wedding highlight — approve each step before the next.",
        "default_style": "cinematic",
        "steps": [
            {"id": "groom_entry_male", "index": 0, "title": "Groom entry (male)", "hint": "Groom walking in / baraat energy"},
            {"id": "bride_entry_female", "index": 1, "title": "Bride entry (female)", "hint": "Bride entrance / path / smile"},
            {"id": "stage_public", "index": 2, "title": "Couple on stage + guests", "hint": "Both on stage with the crowd"},
            {"id": "marriage", "index": 3, "title": "Marriage / ceremony", "hint": "Rituals, vows, tying the knot"},
            {"id": "rounding", "index": 4, "title": "Rounding / pheras", "hint": "Circling the fire / rounds"},
            {"id": "public", "index": 5, "title": "Public / guests", "hint": "Audience reactions, blessings"},
            {"id": "gifts", "index": 6, "title": "Gifts", "hint": "Gift exchange / envelopes"},
            {"id": "groom_individual", "index": 7, "title": "Individual groom", "hint": "Solo groom portrait / moments"},
        ],
    },
    "birthday": {
        "id": "birthday",
        "label": "Birthday",
        "description": "Birthday party steps — cake, fun, and friends.",
        "default_style": "instagram_reel",
        "steps": [
            {"id": "guest_arrival", "index": 0, "title": "Guest arrival", "hint": "Friends arriving / greetings"},
            {"id": "decor_venue", "index": 1, "title": "Decor & venue", "hint": "Setup, balloons, theme"},
            {"id": "birthday_entry", "index": 2, "title": "Birthday star entry", "hint": "Hero entrance"},
            {"id": "cake_cutting", "index": 3, "title": "Cake cutting", "hint": "Cake moment with family"},
            {"id": "wishes", "index": 4, "title": "Wishes & gifts", "hint": "Speeches, gifts, hugs"},
            {"id": "dance_fun", "index": 5, "title": "Dance & fun", "hint": "Party floor energy"},
            {"id": "group_photos", "index": 6, "title": "Group photos", "hint": "Friends & family poses"},
            {"id": "closing", "index": 7, "title": "Closing highlights", "hint": "Send-off / final smiles"},
        ],
    },
    "ear_piercing": {
        "id": "ear_piercing",
        "label": "Ear piercing",
        "description": "Traditional ear-piercing ceremony steps.",
        "default_style": "traditional",
        "steps": [
            {"id": "prep_home", "index": 0, "title": "Preparation at home", "hint": "Getting ready, jewellery, family"},
            {"id": "temple_arrival", "index": 1, "title": "Arrival", "hint": "Reaching the venue / temple"},
            {"id": "ritual_start", "index": 2, "title": "Ritual start", "hint": "Priest / elders begin"},
            {"id": "piercing_moment", "index": 3, "title": "Piercing moment", "hint": "The main ceremony beat"},
            {"id": "blessings", "index": 4, "title": "Blessings", "hint": "Elders blessing the child"},
            {"id": "family_joy", "index": 5, "title": "Family joy", "hint": "Reactions, smiles, tears"},
            {"id": "photos", "index": 6, "title": "Family photos", "hint": "Group and portrait shots"},
            {"id": "celebration", "index": 7, "title": "Celebration", "hint": "Sweets, music, wrap-up"},
        ],
    },
}


def list_events() -> List[Dict[str, Any]]:
    return [
        {
            "id": e["id"],
            "label": e["label"],
            "description": e["description"],
            "default_style": e["default_style"],
            "step_count": len(e["steps"]),
        }
        for e in EVENT_CATALOG.values()
    ]


def get_event(event_id: str) -> Dict[str, Any]:
    key = (event_id or "").strip().lower().replace(" ", "_").replace("-", "_")
    if key in ("earpiercing", "ear_piece", "earpiece"):
        key = "ear_piercing"
    if key in ("bday", "birth_day"):
        key = "birthday"
    if key not in EVENT_CATALOG:
        raise KeyError(f"Unknown event type: {event_id}")
    return EVENT_CATALOG[key]


def get_step(event_id: str, step_id: str) -> Dict[str, Any]:
    event = get_event(event_id)
    for step in event["steps"]:
        if step["id"] == step_id:
            return step
    raise KeyError(f"Unknown step {step_id} for event {event_id}")

"""Legal transition catalog — single source for selectors + candidate pools."""

from __future__ import annotations

from typing import Dict, List, Tuple

# category → list of (name, base_duration_sec)
TRANSITION_CATALOG: Dict[str, List[Tuple[str, float]]] = {
    "soft": [("crossfade", 0.45), ("dissolve", 0.55), ("soft_cut", 0.2)],
    "luxury": [("fade_to_black", 0.35), ("crossfade", 0.6), ("dissolve", 0.7)],
    "cinematic": [("hard_cut", 0.0), ("soft_cut", 0.15), ("whip_pan", 0.25), ("crossfade", 0.35)],
    "dynamic": [("hard_cut", 0.0), ("whip_pan", 0.2), ("flash_cut", 0.12), ("soft_cut", 0.1)],
    "flash": [("flash_cut", 0.1), ("hard_cut", 0.0), ("whip_pan", 0.18)],
    "documentary": [("hard_cut", 0.0), ("soft_cut", 0.12)],
}

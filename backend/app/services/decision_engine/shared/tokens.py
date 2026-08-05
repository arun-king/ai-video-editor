"""Shared edit-token sets used by scoring and critic (identical subsets only).

Module-specific transition soft/hard sets intentionally differ (scorer treats
``soft_cut`` as both soft and hard; critic keeps them disjoint and includes
``none`` in soft). Those stay local — do not force-unify them.
"""

from __future__ import annotations

SOFT_MOTIONS = frozenset({"hold", "soft_drift", "gentle_zoom", "slow_zoom", "pan_up"})
ENERGY_MOTIONS = frozenset(
    {"punch_zoom", "dynamic_zoom", "zoom_in", "film_push", "zoom_out", "pan_left", "pan_right"}
)
AGGRESSIVE_FX = frozenset({"shake", "flash_white", "zoom_blur"})

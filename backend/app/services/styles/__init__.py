"""styles package — editing style presets."""

from app.services.styles.presets import (
    STYLE_PRESETS,
    StylePreset,
    get_preset,
    list_presets,
    resolve_output_size,
)

__all__ = [
    "STYLE_PRESETS",
    "StylePreset",
    "get_preset",
    "list_presets",
    "resolve_output_size",
]

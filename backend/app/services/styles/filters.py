"""FFmpeg filter helpers for style color grading and motion effects."""

from __future__ import annotations

from typing import List, Optional, Sequence

from app.services.styles.presets import ColorGrade, MotionEffect


def color_grade_filter(grade: ColorGrade, *, per_clip_fx: bool = False) -> str:
    """Build a comma-joined filter chain for color grading (no brackets).

    When per_clip_fx=True, skip global grain/vignette/glow so each shot's
    own visualEffects stay distinct (otherwise every clip looks identical).
    """
    parts = [
        "eq="
        f"contrast={grade.contrast}:"
        f"brightness={grade.brightness}:"
        f"saturation={grade.saturation}:"
        f"gamma={grade.gamma}"
    ]
    if any(abs(v) > 1e-6 for v in (grade.rs, grade.gs, grade.bs)):
        scale = 0.45 if per_clip_fx else 1.0
        rs, gs, bs = grade.rs * scale, grade.gs * scale, grade.bs * scale
        parts.append(
            f"colorbalance=rs={rs}:gs={gs}:bs={bs}"
            f":rm={rs * 0.5}:gm={gs * 0.5}:bm={bs * 0.5}"
        )
    if not per_clip_fx:
        if grade.soft_glow:
            parts.append("gblur=sigma=0.85")
            parts.append("eq=brightness=0.015:saturation=1.04")
        if grade.film_grain and grade.film_grain > 0:
            strength = max(1, min(30, int(round(grade.film_grain))))
            parts.append(f"noise=alls={strength}:allf=t+u")
        if grade.vignette:
            parts.append(f"vignette=angle={grade.vignette_angle}")
    return ",".join(parts)


def motion_effect_filter(
    effect: MotionEffect | str,
    *,
    width: int,
    height: int,
    fps: int,
    duration: float,
    intensity: float = 1.0,
) -> Optional[str]:
    """
    Return a motion filter (no brackets) or None.

    Amounts are bold so pans / zooms read as different shot treatments.
    Expressions avoid commas — filter_complex treats bare commas as separators.
    """
    if effect in (None, "none", "hold") or duration <= 0:
        return None

    d = max(duration, 0.1)
    p = f"(1-exp(-3*t/{d:.4f}))"
    k = max(0.85, min(1.55, float(intensity or 1.0)))

    if effect == "slow_zoom":
        amount = 0.14 * k
        zoom_expr = f"1+{amount:.4f}*{p}"
        x_expr = "(in_w-out_w)/2"
        y_expr = "(in_h-out_h)/2"
    elif effect == "zoom_in":
        amount = 0.28 * k
        zoom_expr = f"1+{amount:.4f}*{p}"
        x_expr = "(in_w-out_w)/2"
        y_expr = f"(in_h-out_h)*(0.40+0.18*{p})"
    elif effect == "zoom_out":
        amount = 0.30 * k
        zoom_expr = f"1+{amount:.4f}-{amount:.4f}*{p}"
        x_expr = "(in_w-out_w)/2"
        y_expr = "(in_h-out_h)/2"
    elif effect == "pan_left":
        zoom_expr = f"1.20+{0.05 * k:.4f}*{p}"
        x_expr = f"(in_w-out_w)*(1-{p})"
        y_expr = "(in_h-out_h)/2"
    elif effect == "pan_right":
        zoom_expr = f"1.20+{0.05 * k:.4f}*{p}"
        x_expr = f"(in_w-out_w)*{p}"
        y_expr = "(in_h-out_h)/2"
    elif effect == "pan_up":
        zoom_expr = f"1.22+{0.04 * k:.4f}*{p}"
        x_expr = "(in_w-out_w)/2"
        y_expr = f"(in_h-out_h)*(1-0.92*{p})"
    elif effect == "gentle_zoom":
        zoom_expr = f"1+{0.16 * k:.4f}*{p}"
        x_expr = f"(in_w-out_w)*(0.28+0.44*{p})"
        y_expr = f"(in_h-out_h)*(0.45+0.12*sin(2*PI*t/{d:.4f}))"
    elif effect == "soft_drift":
        zoom_expr = f"1.10+{0.10 * k:.4f}*{p}"
        x_expr = f"(in_w-out_w)*(0.20+0.60*{p})"
        y_expr = f"(in_h-out_h)*(0.36+0.24*sin(2*PI*t/{d:.4f}))"
    elif effect == "film_push":
        zoom_expr = f"1+{0.36 * k:.4f}*{p}*{p}"
        x_expr = "(in_w-out_w)/2"
        y_expr = f"(in_h-out_h)*(0.58-0.18*{p})"
    elif effect == "punch_zoom":
        amount = 0.40 * k
        settle = 0.12 * k
        zoom_expr = f"1+{amount:.4f}*exp(-10*t)+{settle:.4f}*{p}"
        x_expr = "(in_w-out_w)/2"
        y_expr = f"(in_h-out_h)*(0.55-0.14*{p})"
    else:  # dynamic_zoom
        zoom_expr = f"1+{0.24 * k:.4f}*{p}"
        x_expr = f"(in_w-out_w)*(0.5+{0.22 * k:.4f}*sin(2*PI*t/{d:.4f}))"
        y_expr = f"(in_h-out_h)*(0.5+{0.15 * k:.4f}*cos(2*PI*t/{d:.4f}))"

    scaled_w = f"2*floor({width}*({zoom_expr})/2)"
    scaled_h = f"2*floor({height}*({zoom_expr})/2)"
    return (
        f"scale=w='{scaled_w}':h='{scaled_h}':eval=frame,"
        f"crop={width}:{height}:x='{x_expr}':y='{y_expr}'"
    )


def visual_effects_filter(
    effects: Sequence[str] | None,
    *,
    width: int,
    height: int,
    duration: float,
    intensity: float = 1.0,
) -> Optional[str]:
    """Layer looks after motion. Each FX must read clearly different on-screen."""
    if not effects:
        return None
    k = max(1.05, min(1.8, float(intensity or 1.0)))
    d = max(duration, 0.15)
    parts: List[str] = []

    for raw in effects:
        fx = (raw or "none").strip().lower()
        if fx in ("", "none"):
            continue
        if fx == "soft_glow":
            parts.append("gblur=sigma=1.6")
            parts.append("eq=brightness=0.08:saturation=1.18:contrast=0.92:gamma=1.08")
        elif fx == "dreamy":
            parts.append("gblur=sigma=2.4")
            parts.append("eq=brightness=0.10:contrast=0.78:saturation=1.20:gamma=1.22")
            parts.append("colorbalance=rs=0.10:bs=0.06")
        elif fx == "warm_bloom":
            parts.append("eq=brightness=0.08:saturation=1.55:contrast=1.15:gamma=1.05")
            parts.append("colorbalance=rs=0.38:gs=0.10:bs=-0.22:rm=0.18:bm=-0.10")
        elif fx == "cool_teal":
            parts.append("eq=contrast=1.28:saturation=0.68:gamma=0.86:brightness=-0.05")
            parts.append("colorbalance=rs=-0.08:gs=0.06:bs=-0.36:rm=-0.04:bm=-0.18")
        elif fx == "saturate_pop":
            parts.append(
                f"eq=contrast={1.30 + 0.08 * k:.3f}:saturation={1.65 + 0.2 * k:.3f}:brightness=0.06"
            )
        elif fx == "punch_contrast":
            parts.append(
                f"eq=contrast={1.60 + 0.12 * (k - 1):.3f}:brightness=-0.08:"
                f"saturation=0.95:gamma=0.80"
            )
        elif fx == "flash_white":
            flash_d = min(0.22, max(0.10, d * 0.12))
            parts.append(f"fade=t=in:st=0:d={flash_d:.3f}:color=white")
        elif fx == "flash_warm":
            flash_d = min(0.24, max(0.12, d * 0.13))
            parts.append(f"fade=t=in:st=0:d={flash_d:.3f}:color=0xFFD4A8")
        elif fx == "vignette_soft":
            parts.append("vignette=angle=PI/4")
            parts.append("eq=brightness=-0.02:contrast=1.08")
        elif fx == "light_leak":
            parts.append("eq=brightness=0.12:saturation=1.40:contrast=1.08")
            parts.append("colorbalance=rs=0.42:gs=0.14:bs=-0.20")
            parts.append("vignette=angle=0.35")
        elif fx == "shake":
            amp = max(8, int(round(12 * k)))
            parts.append(
                f"scale={width + amp * 2}:{height + amp * 2},"
                f"crop={width}:{height}:"
                f"x='{amp}+{amp}*sin(16*PI*t)':"
                f"y='{amp}+{amp}*cos(12*PI*t)'"
            )
        elif fx == "blur_ramp":
            parts.append("gblur=sigma=2.2")
            parts.append("eq=contrast=1.12:brightness=0.04:saturation=1.10")
        elif fx == "film_grain_clip":
            strength = max(18, min(36, int(round(24 * k))))
            parts.append(f"noise=alls={strength}:allf=t+u")
            parts.append("eq=saturation=0.85:contrast=1.12:gamma=0.95")
        elif fx == "desat_fade":
            parts.append("eq=saturation=0.28:contrast=0.88:brightness=0.05:gamma=1.10")
            parts.append("vignette=angle=0.95")
        elif fx == "neon_pop":
            parts.append(f"eq=contrast=1.42:saturation={1.75 + 0.1 * k:.3f}:brightness=0.05")
            parts.append("colorbalance=rs=0.22:bs=-0.16:rm=0.10")
        elif fx == "teal_orange":
            parts.append("eq=contrast=1.38:saturation=1.20:brightness=-0.03:gamma=0.88")
            parts.append("colorbalance=rs=0.36:gs=-0.06:bs=-0.32:rm=0.16:bm=-0.16")
        elif fx == "zoom_blur":
            parts.append("gblur=sigma=2.6")
            parts.append("eq=contrast=1.18:brightness=0.03:saturation=1.12")

    return ",".join(parts) if parts else None


_SAFE_XFADES = {
    "fade",
    "dissolve",
    "fadeblack",
    "fadewhite",
    "distance",
    "radial",
    "smoothleft",
    "smoothright",
    "wipeleft",
    "wiperight",
    "circlecrop",
    "horzopen",
    "vertopen",
    "diagtl",
    "diagtr",
}


def xfade_transition_name(transition_type: str) -> str:
    """Map style / clip transition to a safe xfade transition name."""
    t = (transition_type or "crossfade").lower().replace("-", "_")
    mapping = {
        "crossfade": "fade",
        "fade_black": "fadeblack",
        "fadeblack": "fadeblack",
        "cut": "fade",
        "softwipe": "smoothleft",
        "hlslice": "wipeleft",
        "hrslice": "wiperight",
        "pixelize": "distance",
        "zoomin": "fade",
        "hblur": "fade",
        "squeezeh": "horzopen",
        "squeezev": "vertopen",
    }
    name = mapping.get(t, t)
    if name in _SAFE_XFADES:
        return name
    return "fade"

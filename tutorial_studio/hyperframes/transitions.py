"""GSAP transition utilities for HyperFrames scenes."""

from __future__ import annotations

from typing import Any

VALID_TRANSITIONS = {
    "none", "fade", "hard_cut", "carried_left", "carried_right",
    "carried_up", "iris", "wipe_inset", "smoothleft",
}


def normalize_transition(trans: str) -> str:
    """Validate and normalize a transition name."""
    if trans not in VALID_TRANSITIONS:
        raise ValueError(f"Invalid transition: {trans!r}. Valid: {', '.join(sorted(VALID_TRANSITIONS))}")
    return trans


def resolve_scene_transitions(
    vis: dict[str, Any],
    *,
    kind: str,
    is_launch_template: bool,
    global_default: str | None = None,
) -> tuple[str, str]:
    """Resolve transition_in and transition_out for a scene."""
    if is_launch_template:
        # Launch templates default to carried_left for cinematic flow
        trans_in = str(vis.get("transition_in", "carried_left"))
        trans_out = str(vis.get("transition_out", "carried_left"))
        return trans_in, trans_out

    # Walkthrough scenes - default to none/fade for simpler behavior
    trans_in = str(vis.get("transition_in", "none"))
    trans_out = str(vis.get("transition_out", "fade"))
    return trans_in, trans_out


def build_transition_tweens(
    selector: str,
    duration: float,
    *,
    trans_in: str = "none",
    trans_out: str = "none",
    width: int = 1920,
    height: int = 1080,
) -> list[str]:
    """Build GSAP tween strings for transitions."""
    tweens: list[str] = []
    is_vertical = height > width

    # Entrance transitions
    if trans_in != "none":
        if trans_in == "hard_cut":
            # No entrance animation, just instant
            pass
        elif trans_in == "fade":
            tweens.append(
                f'.fromTo("{selector}", {{ opacity: 0 }}, {{ opacity: 1, duration: 0.4, ease: "power2.out" }}, 0)'
            )
        elif trans_in == "carried_left":
            x_from = -width * 0.6
            tweens.append(
                f'.fromTo("{selector}", {{ opacity: 0, x: {x_from} }}, {{ opacity: 1, x: 0, duration: 0.65, ease: "power3.out" }}, 0)'
            )
        elif trans_in == "carried_right":
            x_from = width * 0.6
            tweens.append(
                f'.fromTo("{selector}", {{ opacity: 0, x: {x_from} }}, {{ opacity: 1, x: 0, duration: 0.65, ease: "power3.out" }}, 0)'
            )
        elif trans_in == "carried_up":
            y_from = height * 0.4
            tweens.append(
                f'.fromTo("{selector}", {{ opacity: 0, y: {y_from} }}, {{ opacity: 1, y: 0, duration: 0.65, ease: "power3.out" }}, 0)'
            )
        elif trans_in == "iris":
            # Iris transition - clip-path circle expand
            tweens.append(
                f'.fromTo("{selector}", {{ opacity: 0, clipPath: "circle(0% at 50% 50%)" }}, {{ opacity: 1, clipPath: "circle(75% at 50% 50%)", duration: 0.7, ease: "power3.out" }}, 0)'
            )
        elif trans_in == "wipe_inset":
            # Wipe from edges
            tweens.append(
                f'.fromTo("{selector}", {{ opacity: 0, clipPath: "inset(50% 50% 50% 50%)" }}, {{ opacity: 1, clipPath: "inset(0% 0% 0% 0%)", duration: 0.6, ease: "power3.out" }}, 0)'
            )
        elif trans_in == "smoothleft":
            # Default smooth entrance
            tweens.append(
                f'.fromTo("{selector}", {{ opacity: 0, y: 30 }}, {{ opacity: 1, y: 0, duration: 0.55, ease: "power3.out" }}, 0)'
            )

    # Exit transitions
    if trans_out != "none":
        fade_out_at = max(0.3, duration - 0.35)
        if trans_out == "hard_cut":
            tweens.append(
                f'.fromTo("{selector}", {{ opacity: 1 }}, {{ opacity: 0, duration: 0.01, ease: "none", immediateRender: false }}, {fade_out_at:.2f})'
            )
        elif trans_out == "fade":
            tweens.append(
                f'.fromTo("{selector}", {{ opacity: 1 }}, {{ opacity: 0, duration: 0.35, ease: "power2.in", immediateRender: false }}, {fade_out_at:.2f})'
            )
        elif trans_out == "carried_left":
            x_to = -width * 0.6
            tweens.append(
                f'.fromTo("{selector}", {{ opacity: 1, x: 0 }}, {{ opacity: 0, x: {x_to}, duration: 0.45, ease: "power3.in", immediateRender: false }}, {fade_out_at:.2f})'
            )
        elif trans_out == "carried_right":
            x_to = width * 0.6
            tweens.append(
                f'.fromTo("{selector}", {{ opacity: 1, x: 0 }}, {{ opacity: 0, x: {x_to}, duration: 0.45, ease: "power3.in", immediateRender: false }}, {fade_out_at:.2f})'
            )
        elif trans_out == "carried_up":
            y_to = -height * 0.4
            tweens.append(
                f'.fromTo("{selector}", {{ opacity: 1, y: 0 }}, {{ opacity: 0, y: {y_to}, duration: 0.45, ease: "power3.in", immediateRender: false }}, {fade_out_at:.2f})'
            )
        elif trans_out == "iris":
            tweens.append(
                f'.fromTo("{selector}", {{ opacity: 1, clipPath: "circle(75% at 50% 50%)" }}, {{ opacity: 0, clipPath: "circle(0% at 50% 50%)", duration: 0.4, ease: "power3.in", immediateRender: false }}, {fade_out_at:.2f})'
            )
        elif trans_out == "wipe_inset":
            tweens.append(
                f'.fromTo("{selector}", {{ opacity: 1, clipPath: "inset(0% 0% 0% 0%)" }}, {{ opacity: 0, clipPath: "inset(50% 50% 50% 50%)", duration: 0.4, ease: "power3.in", immediateRender: false }}, {fade_out_at:.2f})'
            )
        elif trans_out == "smoothleft":
            tweens.append(
                f'.fromTo("{selector}", {{ opacity: 1 }}, {{ opacity: 0, duration: 0.32, ease: "power2.in", immediateRender: false }}, {fade_out_at:.2f})'
            )

    return tweens
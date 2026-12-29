#!/usr/bin/env python3
"""Sharp, deterministic GSAP transitions for HyperFrames scene boundaries.

Implements pure CSS/GSAP equivalents of carried velocity cuts, clip-path
window/band wipes, shape iris reveals, hard cuts on the beat, and opt-in fades.
All tweens use ``gsap.fromTo`` with ``immediateRender: false`` on exit tweens
so paused BeginFrame timelines never overwrite frame-0 state.
"""

from __future__ import annotations

VALID_TRANSITIONS: tuple[str, ...] = (
    "none",
    "hard_cut",
    "fade",
    "carried_left",
    "carried_right",
    "carried_up",
    "iris",
    "wipe_inset",
)


def normalize_transition(value: str | None, fallback: str = "none") -> str:
    """Normalize a transition name and reject unknown entries explicitly."""
    if value is None or str(value).strip() == "":
        return fallback
    norm = str(value).strip().lower().replace("-", "_")
    if norm not in VALID_TRANSITIONS:
        raise ValueError(
            f"Unsupported HyperFrames transition {value!r}. "
            f"Expected one of: {', '.join(VALID_TRANSITIONS)}"
        )
    return norm


def resolve_scene_transitions(
    vis: dict,
    *,
    kind: str,
    is_launch_template: bool,
    global_default: str | None = None,
) -> tuple[str, str]:
    """Resolve (transition_in, transition_out) for a HyperFrames composition.

    Legacy templates retain backward-compatible fade behavior unless overridden,
    while new launch templates default to crisp motion-carried cuts.
    """
    glob = normalize_transition(global_default, fallback="") if global_default else ""
    if is_launch_template:
        def_in = glob if glob else ("none" if kind == "intro" else "carried_left")
        def_out = glob if glob else ("hard_cut" if kind == "outro" else "carried_left")
    else:
        def_in = glob if glob else "none"
        def_out = glob if glob else ("hard_cut" if kind == "outro" else "fade")

    t_in = normalize_transition(vis.get("transition_in"), fallback=def_in)
    t_out = normalize_transition(vis.get("transition_out"), fallback=def_out)
    return t_in, t_out


def build_stage_css() -> str:
    """Base CSS for a full-bleed stage container animated by transition tweens."""
    return """
    .hf-stage {
      position: absolute; inset: 0; width: 100%; height: 100%;
      display: flex; flex-direction: column; align-items: center; justify-content: center;
      will-change: transform, clip-path, opacity;
      transform-origin: center center;
    }
"""


def wrap_hf_template(
    comp_id: str,
    width: int,
    height: int,
    css: str,
    body_html: str,
    tweens: list[str],
    *,
    pre_js: str = "",
) -> str:
    """Wrap CSS, HTML, and GSAP ``fromTo`` timeline inside a HyperFrames ``<template>``."""
    tl_body = "\n      ".join(t for t in tweens if t.strip())
    pre_block = f"{pre_js}\n    " if pre_js else ""
    fallback_chain = '.fromTo("#root", { opacity: 1 }, { opacity: 1, duration: 0.01 }, 0)'
    chain = tl_body if tl_body.startswith(".") else (f".{tl_body}" if tl_body else fallback_chain)
    return f"""<template>
  <style>
    #root {{
      position: absolute; inset: 0; overflow: hidden;
      font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    }}
    {build_stage_css()}
    {css}
  </style>

  <div id="root" data-composition-id="{comp_id}" data-width="{width}" data-height="{height}">
    <div id="{comp_id}-stage" class="hf-stage">
      {body_html}
    </div>
  </div>

  <script>
    {pre_block}const tl = gsap.timeline({{ paused: true }});
    tl{chain};
    window.__timelines = window.__timelines || {{}};
    window.__timelines["{comp_id}"] = tl;
  </script>
</template>
"""


def build_transition_tweens(
    selector: str,
    duration: float,
    *,
    trans_in: str = "none",
    trans_out: str = "none",
    width: int = 1920,
    height: int = 1080,
    iris_origin: str = "50% 50%",
    dur_in: float = 0.34,
    dur_out: float = 0.24,
) -> list[str]:
    """Compile scene-entry and scene-exit GSAP ``fromTo`` tween expressions."""
    t_in = normalize_transition(trans_in, "none")
    t_out = normalize_transition(trans_out, "none")
    tweens: list[str] = []

    eff_in = min(dur_in, max(0.16, duration * 0.28))
    eff_out = min(dur_out, max(0.14, duration * 0.22))
    out_start = round(max(eff_in + 0.15, duration - eff_out), 3)

    shift_x = max(90, int(round(width * 0.08)))
    shift_y = max(90, int(round(height * 0.07)))

    # Entry transitions (always run from t=0)
    if t_in == "carried_left":
        tweens.append(
            f'.fromTo("{selector}", '
            f'{{ x: {shift_x} }}, '
            f'{{ x: 0, duration: {eff_in:.3f}, ease: "expo.out" }}, 0)'
        )
    elif t_in == "carried_right":
        tweens.append(
            f'.fromTo("{selector}", '
            f'{{ x: {-shift_x} }}, '
            f'{{ x: 0, duration: {eff_in:.3f}, ease: "expo.out" }}, 0)'
        )
    elif t_in == "carried_up":
        tweens.append(
            f'.fromTo("{selector}", '
            f'{{ y: {shift_y} }}, '
            f'{{ y: 0, duration: {eff_in:.3f}, ease: "expo.out" }}, 0)'
        )
    elif t_in == "iris":
        tweens.append(
            f'.fromTo("{selector}", '
            f'{{ clipPath: "circle(0% at {iris_origin})" }}, '
            f'{{ clipPath: "circle(150% at {iris_origin})", duration: {max(eff_in, 0.44):.3f}, ease: "expo.out" }}, 0)'
        )
    elif t_in == "wipe_inset":
        tweens.append(
            f'.fromTo("{selector}", '
            f'{{ clipPath: "inset(0% 100% 0% 0%)" }}, '
            f'{{ clipPath: "inset(0% 0% 0% 0%)", duration: {max(eff_in, 0.36):.3f}, ease: "power3.out" }}, 0)'
        )
    elif t_in == "fade":
        tweens.append(
            f'.fromTo("{selector}", '
            f'{{ opacity: 0 }}, '
            f'{{ opacity: 1, duration: {eff_in:.3f}, ease: "power2.out" }}, 0)'
        )

    # Exit transitions (always immediateRender: false so t=0 stays clean)
    if t_out == "carried_left":
        tweens.append(
            f'.fromTo("{selector}", '
            f'{{ x: 0 }}, '
            f'{{ x: {-shift_x}, duration: {eff_out:.3f}, ease: "power3.in", immediateRender: false }}, {out_start:.3f})'
        )
    elif t_out == "carried_right":
        tweens.append(
            f'.fromTo("{selector}", '
            f'{{ x: 0 }}, '
            f'{{ x: {shift_x}, duration: {eff_out:.3f}, ease: "power3.in", immediateRender: false }}, {out_start:.3f})'
        )
    elif t_out == "carried_up":
        tweens.append(
            f'.fromTo("{selector}", '
            f'{{ y: 0 }}, '
            f'{{ y: {-shift_y}, duration: {eff_out:.3f}, ease: "power3.in", immediateRender: false }}, {out_start:.3f})'
        )
    elif t_out == "iris":
        tweens.append(
            f'.fromTo("{selector}", '
            f'{{ clipPath: "circle(150% at {iris_origin})" }}, '
            f'{{ clipPath: "circle(0% at {iris_origin})", duration: {eff_out:.3f}, ease: "power3.in", immediateRender: false }}, {out_start:.3f})'
        )
    elif t_out == "wipe_inset":
        tweens.append(
            f'.fromTo("{selector}", '
            f'{{ clipPath: "inset(0% 0% 0% 0%)" }}, '
            f'{{ clipPath: "inset(0% 0% 0% 100%)", duration: {eff_out:.3f}, ease: "power3.in", immediateRender: false }}, {out_start:.3f})'
        )
    elif t_out == "fade":
        tweens.append(
            f'.fromTo("{selector}", '
            f'{{ opacity: 1 }}, '
            f'{{ opacity: 0, duration: {max(eff_out, 0.30):.3f}, ease: "power2.in", immediateRender: false }}, {out_start:.3f})'
        )

    return tweens

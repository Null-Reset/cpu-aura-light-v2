"""Aura 模式 — CPU 负载驱动的顶部边缘光"""
from .common import get_cpu_color, smooth_fade


def render(pixels, w, h, ctx):
    """
    ctx 包含:
      cpu, intensity, global_alpha
    """
    r, g, b = get_cpu_color(ctx['cpu'])
    intensity = ctx['intensity']
    alpha_mul = ctx['global_alpha']
    ld = max(15, int(h * 0.04))
    center_x = w / 2.0

    for y in range(h):
        fade = smooth_fade(y, ld)
        if fade <= 0:
            continue
        vy = y / ld if ld > 0 else 0
        v_base = max(0.0, (1.0 - vy) ** 1.6) * fade

        for x in range(w):
            dx = abs(x - center_x) / center_x
            h_fade = max(0.0, (1.0 - dx ** 2.5))
            center_boost = 0.0
            if dx < 0.25:
                center_boost = (1.0 - dx / 0.25) ** 1.5 * 0.35

            alpha = (v_base + center_boost * fade) * h_fade * intensity

            if vy < 0.15:
                alpha = min(1.0, alpha + (1.0 - vy / 0.15) ** 1.2 * 0.45 * intensity * fade)

            a = min(255, max(0, int(alpha * 255 * alpha_mul)))
            if a > 0:
                idx = (y * w + x) * 4
                pixels[idx] = b
                pixels[idx + 1] = g
                pixels[idx + 2] = r
                pixels[idx + 3] = a

"""Music 模式 — 底部频率频谱条 + 包络线"""
from .common import hsv_to_rgb

NUM_BARS = 80


def render(pixels, w, h, ctx):
    """
    ctx 包含:
      fft_bands (list[float]), global_alpha
    """
    fft_bands = ctx.get('fft_bands', [0.0] * NUM_BARS)
    alpha_mul = ctx['global_alpha']
    bar_zone_h = max(60, int(h * 0.05))
    bar_zone_y = h - bar_zone_h

    # 暗色半透明背景 10%
    bg_a = int(255 * 0.10)
    for y in range(bar_zone_y, h):
        row = y * w
        for x in range(w):
            idx = (row + x) * 4
            pixels[idx] = 10
            pixels[idx + 1] = 10
            pixels[idx + 2] = 15
            pixels[idx + 3] = bg_a

    # 频谱条
    bar_w = w / NUM_BARS
    gap = max(1, int(bar_w * 0.15))
    ew = bar_w - gap

    for i in range(NUM_BARS):
        bv = fft_bands[i]
        if bv < 0.01:
            continue

        hue = 240 - (i / NUM_BARS) * 60
        if i > NUM_BARS * 0.7:
            hue = 180 + ((i - NUM_BARS * 0.7) / (NUM_BARS * 0.3)) * 90
        r, g, b = hsv_to_rgb(hue, 0.9, 1.0)

        bh = int(bv * (bar_zone_h - 4))
        if bh < 1:
            continue

        xs = int(i * bar_w + gap / 2)
        xe = int(xs + ew)
        ys = h - bh

        for y in range(ys, h):
            if y < 0:
                continue
            vr = (y - ys) / max(1, bh)
            vf = 0.7 + 0.3 * (1.0 - vr)
            a = max(0, min(255, int(255 * 0.30 * vf * alpha_mul)))
            row = y * w
            for x in range(xs, min(xe, w)):
                idx = (row + x) * 4
                pixels[idx] = b
                pixels[idx + 1] = g
                pixels[idx + 2] = r
                pixels[idx + 3] = a

    # 包络线
    ey_list = []
    for i in range(NUM_BARS):
        ey = int(h - fft_bands[i] * (bar_zone_h - 4))
        ey_list.append(max(bar_zone_y + 1, min(h - 1, ey)))

    sm = []
    for i in range(NUM_BARS):
        vals = [ey_list[max(0, min(NUM_BARS - 1, i + di))] for di in range(-1, 2)]
        sm.append(int(sum(vals) / len(vals)))

    la = int(255 * 0.50 * alpha_mul)
    for i in range(NUM_BARS - 1):
        x1 = int(i * bar_w + bar_w / 2)
        x2 = int((i + 1) * bar_w + bar_w / 2)
        y1, y2 = sm[i], sm[i + 1]
        dx_ = abs(x2 - x1)
        dy_ = -abs(y2 - y1)
        sx = 1 if x1 < x2 else -1
        sy = 1 if y1 < y2 else -1
        err = dx_ + dy_
        cx, cy = x1, y1
        for _ in range(abs(x2 - x1) + abs(y2 - y1) + 1):
            if 0 <= cx < w and 0 <= cy < h:
                for off in range(-1, 2):
                    ny = cy + off
                    if 0 <= ny < h:
                        idx = (ny * w + cx) * 4
                        pixels[idx] = 200
                        pixels[idx + 1] = 255
                        pixels[idx + 2] = 255
                        pixels[idx + 3] = la
            e2 = 2 * err
            if e2 >= dy_:
                err += dy_; cx += sx
            if e2 <= dx_:
                err += dx_; cy += sy

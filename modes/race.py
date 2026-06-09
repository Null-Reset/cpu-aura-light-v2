"""Race 模式 — 两侧七彩脉冲条带"""
import time


def render(pixels, w, h, ctx):
    """
    ctx 包含:
      race_color_top, race_color_bot, global_alpha
    """
    t = time.time()
    cw, gw, sw = 5, 10, 15
    tail_len = h * 0.4
    speed = 300
    alpha_mul = ctx['global_alpha']
    r1, g1, b1 = ctx['race_color_top']
    r2, g2, b2 = ctx['race_color_bot']

    # 预计算颜色渐变表
    clut = []
    for y in range(h):
        ratio = y / max(1, h - 1)
        clut.append((int(r1 + (r2 - r1) * ratio),
                     int(g1 + (g2 - g1) * ratio),
                     int(b1 + (b2 - b1) * ratio)))

    # 预计算 smoothstep 淡出表
    flut = [0.0] * gw
    for i in range(gw):
        t_ = i / gw
        flut[i] = max(0.0, 1.0 - t_ * t_ * (3 - 2 * t_))

    for y in range(h):
        row = y * w

        dy_left = abs(y - (t * speed % h))
        dy_left = min(dy_left, h - dy_left)
        tail_left = max(0.0, 1.0 - dy_left / tail_len) ** 1.5

        dy_right = abs(y - (t * speed % h))
        dy_right = min(dy_right, h - dy_right)
        tail_right = max(0.0, 1.0 - dy_right / tail_len) ** 1.5

        p = (y + int(t * speed)) % h
        lr, lg, lb = clut[p]
        rr, rg, rb = clut[p]

        # 左侧条带
        for x in range(min(sw, w)):
            xf = 1.0 if x < cw else flut[x - cw]
            a = int(255 * xf * tail_left * alpha_mul)
            if a > 2:
                idx = (row + x) * 4
                pixels[idx] = lb
                pixels[idx + 1] = lg
                pixels[idx + 2] = lr
                pixels[idx + 3] = a

        # 右侧条带
        for x in range(w - sw, w):
            xfr = w - 1 - x
            xf = 1.0 if xfr < cw else flut[xfr - cw]
            a = int(255 * xf * tail_right * alpha_mul)
            if a > 2:
                idx = (row + x) * 4
                pixels[idx] = rb
                pixels[idx + 1] = rg
                pixels[idx + 2] = rr
                pixels[idx + 3] = a

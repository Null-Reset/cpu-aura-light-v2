"""共用工具函数"""


def get_cpu_color(cpu):
    stops = [(0, 30, 255, 120), (20, 30, 255, 120), (50, 0, 210, 255),
             (80, 255, 150, 20), (100, 255, 45, 45)]
    lo, hi = stops[0], stops[-1]
    for i in range(len(stops) - 1):
        if stops[i][0] <= cpu <= stops[i + 1][0]:
            lo, hi = stops[i], stops[i + 1]
            break
    span = hi[0] - lo[0]
    t = (cpu - lo[0]) / span if span > 0 else 0
    s = t * t * (3 - 2 * t)
    return (int(lo[1] + (hi[1] - lo[1]) * s),
            int(lo[2] + (hi[2] - lo[2]) * s),
            int(lo[3] + (hi[3] - lo[3]) * s))


def hsv_to_rgb(h, s, v):
    h = h % 360
    c = v * s
    x = c * (1 - abs((h / 60) % 2 - 1))
    m = v - c
    if h < 60:
        r, g, b = c, x, 0
    elif h < 120:
        r, g, b = x, c, 0
    elif h < 180:
        r, g, b = 0, c, x
    elif h < 240:
        r, g, b = 0, x, c
    elif h < 300:
        r, g, b = x, 0, c
    else:
        r, g, b = c, 0, x
    return (int((r + m) * 255), int((g + m) * 255), int((b + m) * 255))


def smooth_fade(vy, ld):
    """平滑淡出因子，消除分界线"""
    if vy >= ld:
        return 0.0
    ratio = vy / ld
    if ratio < 0.1:
        return 1.0
    t = (ratio - 0.1) / 0.9
    return 1.0 - (t * t * (3 - 2 * t))

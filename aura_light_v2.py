"""
CPU Aura Light V2 — 完整重写
三种模式：Aura / 音乐频谱 / 竞速
Win32 逐像素渲染 + WASAPI loopback 音频 + pystray 托盘
"""

import sys, os, math, time, ctypes, threading
from ctypes import wintypes, Structure, sizeof, byref, c_void_p, c_int

LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "debug.log")
def log(msg):
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(f"[{time.strftime('%H:%M:%S')}] {msg}\n")

log("=== Aura Light V2 启动 ===")

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
gdi32 = ctypes.windll.gdi32

# Win32 常量
WS_POPUP = 0x80000000
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOPMOST = 0x00000008
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000
GWL_EXSTYLE = -20
ULW_ALPHA = 0x00000002
AC_SRC_ALPHA = 0x01
BI_RGB = 0
DIB_RGB_COLORS = 0
SW_SHOWNA = 8

class BITMAPINFOHEADER(Structure):
    _fields_ = [
        ("biSize", wintypes.UINT), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.UINT),
        ("biSizeImage", wintypes.UINT), ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.UINT), ("biClrImportant", wintypes.UINT),
    ]

class BITMAPINFO(Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", wintypes.DWORD * 3)]

class BLENDFUNCTION(Structure):
    _fields_ = [
        ("BlendOp", ctypes.c_byte), ("BlendFlags", ctypes.c_byte),
        ("SourceConstantAlpha", ctypes.c_byte), ("AlphaFormat", ctypes.c_byte),
    ]


# ══════════════════════════════════════
#  CPU 监控
# ══════════════════════════════════════
_prev_idle = 0
_prev_total = 0

def get_cpu_usage():
    global _prev_idle, _prev_total
    try:
        class FT(Structure):
            _fields_ = [("lo", wintypes.DWORD), ("hi", wintypes.DWORD)]
        idle, kernel, user = FT(), FT(), FT()
        kernel32.GetSystemTimes(byref(idle), byref(kernel), byref(user))
        iv = (idle.hi << 32) | idle.lo
        kv = (kernel.hi << 32) | kernel.lo
        uv = (user.hi << 32) | user.lo
        total = kv + uv; busy = total - iv
        dt = total - _prev_total; db = busy - _prev_idle
        _prev_idle = busy; _prev_total = total
        return min(100.0, max(0.0, db / dt * 100)) if dt > 0 else 0.0
    except:
        return 0.0

def get_cpu_color(cpu):
    stops = [(0,30,255,120),(20,30,255,120),(50,0,210,255),(80,255,150,20),(100,255,45,45)]
    lo, hi = stops[0], stops[-1]
    for i in range(len(stops)-1):
        if stops[i][0] <= cpu <= stops[i+1][0]:
            lo, hi = stops[i], stops[i+1]; break
    span = hi[0]-lo[0]
    t = (cpu-lo[0])/span if span > 0 else 0
    s = t*t*(3-2*t)
    return (int(lo[1]+(hi[1]-lo[1])*s), int(lo[2]+(hi[2]-lo[2])*s), int(lo[3]+(hi[3]-lo[3])*s))

def hsv_to_rgb(h, s, v):
    h = h % 360; c = v * s; x = c * (1 - abs((h / 60) % 2 - 1)); m = v - c
    if h < 60:   r, g, b = c, x, 0
    elif h < 120: r, g, b = x, c, 0
    elif h < 180: r, g, b = 0, c, x
    elif h < 240: r, g, b = 0, x, c
    elif h < 300: r, g, b = x, 0, c
    else:         r, g, b = c, 0, x
    return (int((r+m)*255), int((g+m)*255), int((b+m)*255))


# ══════════════════════════════════════
#  WASAPI Loopback 音频捕获
# ══════════════════════════════════════
class AudioCapture:
    def __init__(self):
        self.energy = 0.0        # 0~1 当前音量
        self.peak = 0.0          # 0~1 峰值（用于脉冲检测）
        self.enabled = False
        self._lock = threading.Lock()
        self._thread = None
        self._stop = False

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop = False; self.enabled = True
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop = True; self.enabled = False

    def get_energy(self):
        with self._lock:
            return self.energy, self.peak

    def _run(self):
        try:
            import pyaudiowpatch as pyaudio
            import numpy as np
        except ImportError:
            log("pyaudiowpatch 未安装，音频模式不可用")
            self.enabled = False; return

        p = pyaudio.PyAudio()
        try:
            wasapi_info = p.get_host_api_info_by_type(pyaudio.paWASAPI)
        except Exception as e:
            log(f"WASAPI 不可用: {e}")
            self.enabled = False; return

        # 找 loopback 设备
        loopback = None
        default_speaker_idx = wasapi_info['defaultOutputDevice']
        default_speaker = p.get_device_info_by_index(default_speaker_idx)
        try:
            loopback = p.get_loopback_device_info_by_index(default_speaker['index'])
        except:
            # 遍历找 loopback
            for i in range(p.get_device_count()):
                d = p.get_device_info_by_index(i)
                if d.get('isLoopbackDevice', False) and d['hostApi'] == wasapi_info['index']:
                    loopback = d; break

        if loopback is None:
            log("找不到 loopback 设备")
            self.enabled = False; return

        log(f"音频设备: {loopback['name']}, rate={loopback['defaultSampleRate']}")

        sample_rate = int(loopback['defaultSampleRate'])
        channels = min(1, loopback['maxInputChannels'])
        frames = 1024

        def cb(in_data, frame_count, time_info, status):
            if self._stop:
                return (None, pyaudio.paComplete)
            data = np.frombuffer(in_data, dtype=np.float32)
            rms = float(np.sqrt(np.mean(data ** 2)))
            # 平滑能量
            with self._lock:
                self.energy = self.energy * 0.7 + min(1.0, rms * 8) * 0.3
                self.peak = max(self.peak * 0.95, self.energy)
            return (None, pyaudio.paContinue)

        try:
            stream = p.open(
                format=pyaudio.paFloat32,
                channels=channels,
                rate=sample_rate,
                input=True,
                input_device_index=loopback['index'],
                frames_per_buffer=frames,
                stream_callback=cb,
            )
            log("音频流启动成功")
            stream.start_stream()
            while not self._stop and stream.is_active():
                time.sleep(0.05)
            stream.stop_stream()
            stream.close()
        except Exception as e:
            log(f"音频流失败: {e}")
        finally:
            p.terminate()
        self.enabled = False


# ══════════════════════════════════════
#  Win32 灯光窗口
# ══════════════════════════════════════
MODE_AURA = 0
MODE_MUSIC = 1
MODE_RACE = 2

class AuraWindow:
    def __init__(self):
        self.screen_w = user32.GetSystemMetrics(0)
        self.screen_h = user32.GetSystemMetrics(1)

        # 窗口：光效 + 透明缓冲（底部预留空间让渐变自然消失）
        self.w = self.screen_w
        self.light_depth = max(15, int(self.screen_h * 0.04))  # 33px
        self.h = self.light_depth + int(self.screen_h * 0.15)  # 33+123=156px

        self.cpu = 15.0
        self.breath = 0.0
        self.last_time = time.time()
        self.mode = MODE_AURA
        self.audio = AudioCapture()
        self._frame = 0
        # 全局透明度（0.0~1.0）
        self.global_alpha = 0.70
        # 竞速模式颜色：顶部色 → 底部色
        self.race_color_top = (0, 255, 80)      # #00ff50 绿
        self.race_color_bot = (0, 200, 255)     # #00c8ff 青

        # 注册窗口类
        WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_long, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
        self._wndproc = WNDPROC(self._wnd_proc)
        h_inst = kernel32.GetModuleHandleW(None)

        class WC(Structure):
            _fields_ = [
                ("cbSize", wintypes.UINT), ("style", wintypes.UINT), ("lpfnWndProc", c_void_p),
                ("cbClsExtra", c_int), ("cbWndExtra", c_int), ("hInstance", wintypes.HANDLE),
                ("hIcon", wintypes.HANDLE), ("hCursor", wintypes.HANDLE), ("hbrBackground", wintypes.HANDLE),
                ("lpszMenuName", wintypes.LPCWSTR), ("lpszClassName", wintypes.LPCWSTR), ("hIconSm", wintypes.HANDLE),
            ]
        wc = WC()
        wc.cbSize = sizeof(WC)
        wc.lpfnWndProc = ctypes.cast(self._wndproc, c_void_p)
        wc.hInstance = h_inst
        wc.lpszClassName = "CpuAuraLightV2"
        wc.hCursor = user32.LoadCursorW(0, 32512)
        user32.RegisterClassExW(byref(wc))

        ex = WS_EX_LAYERED | WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
        self.hwnd = user32.CreateWindowExW(
            ex, "CpuAuraLightV2", "CPU Aura Light V2", WS_POPUP,
            0, 0, self.w, self.h, None, None, h_inst, None
        )
        log(f"窗口: hwnd={self.hwnd}, {self.w}x{self.h}")

        user32.SetWindowLongW(self.hwnd, GWL_EXSTYLE, ex | WS_EX_TRANSPARENT)
        user32.ShowWindow(self.hwnd, SW_SHOWNA)

        self.hdc_screen = user32.GetDC(0)
        self.hdc_mem = gdi32.CreateCompatibleDC(self.hdc_screen)
        self.bmp = None
        self.pv_bits = None
        self._alloc_bitmap()

        log("初始化完成")

    def _alloc_bitmap(self):
        bmi = BITMAPINFO()
        bmi.bmiHeader.biSize = sizeof(BITMAPINFOHEADER)
        bmi.bmiHeader.biWidth = self.w
        bmi.bmiHeader.biHeight = -self.h  # 从上到下
        bmi.bmiHeader.biPlanes = 1
        bmi.bmiHeader.biBitCount = 32
        bmi.bmiHeader.biCompression = BI_RGB
        self.pv_bits = c_void_p()
        self.bmp = gdi32.CreateDIBSection(self.hdc_mem, byref(bmi), DIB_RGB_COLORS, byref(self.pv_bits), None, 0)
        if not self.bmp:
            log("CreateDIBSection 失败!")
        gdi32.SelectObject(self.hdc_mem, self.bmp)

    def _wnd_proc(self, hwnd, msg, wparam, lparam):
        if msg == 0x0010:  # WM_CLOSE
            log(f"WNDPROC: WM_CLOSE 拦截!")
            return 0  # 阻止销毁
        if msg in (0x0002, 0x0082):  # WM_DESTROY, WM_NCDESTROY
            log(f"WNDPROC: msg=0x{msg:04X}")
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def set_mode(self, m):
        self.mode = m
        if m == MODE_MUSIC:
            self.audio.start()
        else:
            self.audio.stop()
        # 竞速模式：窗口拉到全屏；其他模式：缩回
        if m == MODE_RACE:
            new_h = self.screen_h
        else:
            new_h = self.light_depth + int(self.screen_h * 0.15)
        if new_h != self.h:
            self._resize(new_h)
        log(f"模式切换: {m}, 窗口: {self.w}x{self.h}")

    def _resize(self, new_h):
        """重新分配 bitmap 并调整窗口大小"""
        # 释放旧资源
        if self.bmp:
            gdi32.DeleteObject(self.bmp)
        self.h = new_h
        # 重新创建 bitmap
        bmi = BITMAPINFO()
        bmi.bmiHeader.biSize = sizeof(BITMAPINFOHEADER)
        bmi.bmiHeader.biWidth = self.w
        bmi.bmiHeader.biHeight = -self.h
        bmi.bmiHeader.biPlanes = 1
        bmi.bmiHeader.biBitCount = 32
        bmi.bmiHeader.biCompression = BI_RGB
        self.pv_bits = c_void_p()
        self.bmp = gdi32.CreateDIBSection(self.hdc_mem, byref(bmi), DIB_RGB_COLORS, byref(self.pv_bits), None, 0)
        gdi32.SelectObject(self.hdc_mem, self.bmp)
        # 调整窗口大小
        user32.SetWindowPos(self.hwnd, 0, 0, 0, self.w, self.h, 0x0006)  # SWP_NOMOVE|SWP_NOZORDER

    def render(self):
        now = time.time()
        dt = now - self.last_time if self.last_time > 0 else 0.016
        self.last_time = now

        self.cpu = get_cpu_usage()
        bhz = 0.4 + (self.cpu / 100) * 2.2
        self.breath += dt * bhz * math.pi * 2
        br = 0.55 + 0.45 * math.sin(self.breath)
        self.intensity = 0.5 + br * 0.5

        w, h, ld = self.w, self.h, self.light_depth

        if self.mode == MODE_AURA:
            self._render_aura(w, h, ld)
        elif self.mode == MODE_MUSIC:
            self._render_music(w, h, ld)
        elif self.mode == MODE_RACE:
            self._render_race(w, h, ld)

        ppt = wintypes.POINT(0, 0)
        sz = wintypes.SIZE(w, h)
        ppt_src = wintypes.POINT(0, 0)
        blend = BLENDFUNCTION(0, 0, 255, AC_SRC_ALPHA)
        user32.UpdateLayeredWindow(
            self.hwnd, self.hdc_screen, byref(ppt), byref(sz),
            self.hdc_mem, byref(ppt_src), 0, byref(blend), ULW_ALPHA
        )

        if self._frame < 3:
            log(f"帧{self._frame}: cpu={self.cpu:.1f}%, mode={self.mode}")
            self._frame += 1

    # ─── 平滑淡出因子（消除分界线）───
    def _smooth_fade(self, vy, ld):
        """vy=0 顶部, vy=ld 底部。从 10% 开始渐淡，90% 的深度都在做过渡"""
        if vy >= ld:
            return 0.0
        ratio = vy / ld  # 0~1
        if ratio < 0.1:
            return 1.0
        t = (ratio - 0.1) / 0.9  # 0~1
        return 1.0 - (t * t * (3 - 2 * t))

    def _clear_below(self, pixels, w, h, ld):
        """确保光效区域以下的像素完全透明"""
        for y in range(ld, h):
            # bytearray 已经是 0，但显式清一下确认
            pass  # 不需要做任何事，bytearray 默认就是 0

    # ─── Aura 模式 ───
    def _render_aura(self, w, h, ld):
        r, g, b = get_cpu_color(self.cpu)
        intensity = self.intensity
        pixels = bytearray(w * h * 4)
        center_x = w / 2.0

        for y in range(h):
            fade = self._smooth_fade(y, ld)
            if fade <= 0:
                continue

            vy = y / ld if ld > 0 else 0
            # 垂直方向基础亮度
            v_base = max(0.0, (1.0 - vy) ** 1.6) * fade

            for x in range(w):
                dx = abs(x - center_x) / center_x
                # 水平方向：中心亮，两侧淡
                h_fade = max(0.0, (1.0 - dx ** 2.5))
                # 中心提亮：居中 25% 范围内额外亮度
                center_boost = 0.0
                if dx < 0.25:
                    center_boost = (1.0 - dx / 0.25) ** 1.5 * 0.35

                alpha = (v_base + center_boost * fade) * h_fade * intensity

                # 顶部提亮
                if vy < 0.15:
                    alpha = min(1.0, alpha + (1.0 - vy / 0.15) ** 1.2 * 0.45 * intensity * fade)

                a = min(255, max(0, int(alpha * 255 * self.global_alpha)))
                if a > 0:
                    idx = (y * w + x) * 4
                    pixels[idx]     = b
                    pixels[idx + 1] = g
                    pixels[idx + 2] = r
                    pixels[idx + 3] = a

        ctypes.memmove(self.pv_bits, bytes(pixels), len(pixels))

    # ─── 音乐频谱模式 ───
    def _render_music(self, w, h, ld):
        energy, peak = self.audio.get_energy()
        # 音乐呼吸：energy 控制亮度，peak 控制深度扩展
        music_intensity = 0.3 + energy * 0.7        # 0.3~1.0
        depth_boost = 1.0 + peak * 0.5              # 1.0~1.5
        effective_ld = min(h, int(ld * depth_boost))

        r, g, b = get_cpu_color(self.cpu)  # 基础色还是 CPU 色
        pixels = bytearray(w * h * 4)
        center_x = w / 2.0

        for y in range(h):
            fade = self._smooth_fade(y, effective_ld)
            if fade <= 0:
                continue

            vy = y / effective_ld if effective_ld > 0 else 0
            v_fade = max(0.0, (1.0 - vy) ** 1.6) * fade

            for x in range(w):
                dx = abs(x - center_x) / center_x
                h_fade = max(0.0, (1.0 - dx ** 2.5))

                alpha = v_fade * h_fade * music_intensity

                # 中心提亮
                if dx < 0.25:
                    alpha = min(1.0, alpha + (1.0 - dx / 0.25) ** 1.5 * 0.3 * music_intensity)

                # 顶部提亮
                if vy < 0.15:
                    alpha = min(1.0, alpha + (1.0 - vy / 0.15) ** 1.2 * 0.4 * music_intensity)

                a = min(255, max(0, int(alpha * 255 * self.global_alpha)))
                if a > 0:
                    idx = (y * w + x) * 4
                    pixels[idx]     = b
                    pixels[idx + 1] = g
                    pixels[idx + 2] = r
                    pixels[idx + 3] = a

        ctypes.memmove(self.pv_bits, bytes(pixels), len(pixels))

    # ─── 竞速模式 ───
    def _render_race(self, w, h, ld):
        """两侧各 3% 宽光带，向对侧 5% 柔光，七彩脉冲追尾"""
        t = time.time()
        core_w = 5           # 核心 5px 全亮
        glow_w = 10          # 柔光 10px 淡出
        strip_w = 15         # 合计 15px         # 合计 30px
        pixels = bytearray(w * h * 4)

        tail_len = h * 0.4
        speed = 300

        # 预计算颜色渐变表（紫→青）
        r1,g1,b1 = self.race_color_top
        r2,g2,b2 = self.race_color_bot
        color_lut = []
        for y in range(h):
            ratio = y / max(1, h - 1)
            r_ = int(r1 + (r2 - r1) * ratio)
            g_ = int(g1 + (g2 - g1) * ratio)
            b_ = int(b1 + (b2 - b1) * ratio)
            color_lut.append((r_, g_, b_))

        # 预计算 smoothstep 淡出表
        fade_lut = [0.0] * glow_w
        for i in range(glow_w):
            t_ = i / glow_w
            fade_lut[i] = max(0.0, 1.0 - t_ * t_ * (3 - 2 * t_))

        for y in range(h):
            row = y * w
            dy_left = abs(y - (t * speed % h))
            dy_left = min(dy_left, h - dy_left)
            tail_left = max(0.0, 1.0 - dy_left / tail_len) ** 1.5

            dy_right = abs(y - (t * speed % h))
            dy_right = min(dy_right, h - dy_right)
            tail_right = max(0.0, 1.0 - dy_right / tail_len) ** 1.5

            # 脉冲位置映射到渐变表
            pl = (y + int(t * speed)) % h
            pr = (y + int(t * speed)) % h
            lr, lg, lb = color_lut[pl]
            rr, rg, rb = color_lut[pr]

            # 左侧条带
            for x in range(min(strip_w, w)):
                xf = 1.0 if x < core_w else fade_lut[x - core_w]
                a = int(255 * xf * tail_left * self.global_alpha)
                if a > 2:
                    idx = (row + x) * 4
                    pixels[idx] = lb; pixels[idx+1] = lg; pixels[idx+2] = lr; pixels[idx+3] = a

            # 右侧条带
            for x in range(w - strip_w, w):
                xfr = w - 1 - x
                xf = 1.0 if xfr < core_w else fade_lut[xfr - core_w]
                a = int(255 * xf * tail_right * self.global_alpha)
                if a > 2:
                    idx = (row + x) * 4
                    pixels[idx] = rb; pixels[idx+1] = rg; pixels[idx+2] = rr; pixels[idx+3] = a

        ctypes.memmove(self.pv_bits, bytes(pixels), len(pixels))

    def close(self):
        if self.bmp:
            gdi32.DeleteObject(self.bmp)
        if self.hdc_mem:
            gdi32.DeleteDC(self.hdc_mem)
        if self.hdc_screen:
            user32.ReleaseDC(0, self.hdc_screen)


# ══════════════════════════════════════
#  托盘菜单（pystray）
# ══════════════════════════════════════
def make_tray_icon(aura):
    import pystray
    from PIL import Image, ImageDraw

    img = Image.new('RGBA', (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse([8, 8, 56, 56], fill=(0, 200, 255, 255))

    def on_aura(icon, item):
        aura.set_mode(MODE_AURA)

    def on_music(icon, item):
        aura.set_mode(MODE_MUSIC)

    def on_race(icon, item):
        aura.set_mode(MODE_RACE)

    def on_quit(icon, item):
        icon.stop()

    # 颜色预设：(名称, 顶部色, 底部色)
    COLOR_PRESETS = [
        ("💚 绿→青 (默认)", (0,255,80), (0,200,255)),
        ("💜 紫→青",       (203,0,212), (0,198,213)),
        ("🔴 红→蓝",       (255,30,30), (30,30,255)),
        ("🟡 金→绿",       (255,200,0), (0,200,80)),
        ("🤍 白→蓝",       (255,255,255), (0,150,255)),
        ("🟠 橙→紫",       (255,100,0), (150,0,255)),
    ]

    def make_preset_handler(top, bot):
        def handler(icon, item):
            aura.race_color_top = top
            aura.race_color_bot = bot
        return handler

    color_items = []
    for name, top, bot in COLOR_PRESETS:
        color_items.append(pystray.MenuItem(
            name, make_preset_handler(top, bot),
            checked=lambda item, t=top, b=bot: aura.race_color_top == t and aura.race_color_bot == b
        ))

    # 透明度预设
    OPACITY_PRESETS = [
        ("100%", 1.0),
        ("90%", 0.9),
        ("80%", 0.8),
        ("70%", 0.7),
        ("60%", 0.6),
        ("50%", 0.5),
    ]

    def make_opacity_handler(val):
        def handler(icon, item):
            aura.global_alpha = val
        return handler

    opacity_items = []
    for name, val in OPACITY_PRESETS:
        opacity_items.append(pystray.MenuItem(
            name, make_opacity_handler(val),
            checked=lambda item, v=val: abs(aura.global_alpha - v) < 0.01
        ))

    icon = pystray.Icon("AuraLightV2", img, "CPU Aura Light V2")
    icon.menu = pystray.Menu(
        pystray.MenuItem("🌅 CPU 边缘光", on_aura, checked=lambda item: aura.mode == MODE_AURA),
        pystray.MenuItem("🎵 音乐频谱", on_music, checked=lambda item: aura.mode == MODE_MUSIC),
        pystray.MenuItem("🏎️ 竞速模式", on_race, checked=lambda item: aura.mode == MODE_RACE),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("🎨 竞速颜色", pystray.Menu(*color_items)),
        pystray.MenuItem("👁️ 透明度", pystray.Menu(*opacity_items)),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("❌ 退出", on_quit),
    )
    return icon


# ══════════════════════════════════════
#  开机自启
# ══════════════════════════════════════
def setup_autostart():
    import winreg
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE)
        exe = os.path.abspath(sys.argv[0])
        winreg.SetValueEx(key, "CpuAuraLightV2", 0, winreg.REG_SZ, f'"{sys.executable}" "{exe}"')
        winreg.CloseKey(key)
    except Exception as e:
        log(f"自启注册失败: {e}")


# ══════════════════════════════════════
#  主循环
# ══════════════════════════════════════
def main():
    log("main() 开始")
    aura = AuraWindow()
    setup_autostart()

    # pystray 在独立线程
    tray_icon = make_tray_icon(aura)
    threading.Thread(target=tray_icon.run, daemon=True).start()
    log("托盘图标已启动")

    msg = wintypes.MSG()
    frame_interval = 1.0 / 30
    last_frame = time.time()

    log("进入主循环")
    try:
        while True:
            while user32.PeekMessageW(byref(msg), 0, 0, 0, 1):
                user32.TranslateMessage(byref(msg))
                user32.DispatchMessageW(byref(msg))
            now = time.time()
            if now - last_frame >= frame_interval:
                last_frame = now
                aura.render()
            time.sleep(0.005)
    except Exception as e:
        log(f"异常: {e}")
        import traceback
        log(traceback.format_exc())
    finally:
        aura.close()
        log("程序退出")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log(f"致命异常: {e}")
        import traceback
        log(traceback.format_exc())

"""最小 pystray 测试 - 纯菜单回调"""
import pystray
from PIL import Image

results = []

def on_a(icon, item):
    results.append("A clicked")
    print(">>> A 被点击了!", flush=True)

def on_b(icon, item):
    results.append("B clicked")
    print(">>> B 被点击了!", flush=True)

img = Image.new('RGBA', (64, 64), (0, 200, 255, 255))
icon = pystray.Icon("test", img, "Test Menu")
icon.menu = pystray.Menu(
    pystray.MenuItem("选项 A", on_a),
    pystray.MenuItem("选项 B", on_b),
    pystray.Menu.SEPARATOR,
    pystray.MenuItem("退出", lambda i, x: i.stop()),
)

print("托盘已启动，右键点击测试菜单...", flush=True)
icon.run()
print(f"退出，结果: {results}", flush=True)

"""最小测试：pystray 菜单回调是否能触发"""
import pystray
from PIL import Image

def on_test(icon, item):
    print(">>> 菜单回调触发了！", flush=True)

img = Image.new('RGBA', (64, 64), (0, 200, 255, 255))
icon = pystray.Icon("test", img, "Test")
icon.menu = pystray.Menu(
    pystray.MenuItem("点击我", on_test),
    pystray.MenuItem("退出", lambda i, x: i.stop()),
)
print("启动托盘图标，右键点击 '点击我' 测试...")
icon.run()

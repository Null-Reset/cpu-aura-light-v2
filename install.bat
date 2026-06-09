@echo off
chcp 65001 >nul
echo ========================================
echo   CPU 氛围灯光 - 安装依赖
echo ========================================
echo.
echo 正在安装...
pip install pyaudiowpatch numpy pystray Pillow pynput
echo.
echo ✅ 安装完成！
echo 双击 start.bat 启动
pause

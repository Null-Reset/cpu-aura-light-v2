@echo off
chcp 65001 >nul
cd /d "%~dp0"
start "" pythonw aura_light_v2.py

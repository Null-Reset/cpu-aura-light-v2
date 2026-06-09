# 💡 CPU 氛围灯光 V2 (CPU Ambient Light V2)

一款基于 Python 的桌面系统状态可视化工具，将 CPU 负载与系统音频转化为屏幕底部的动态氛围光效。

## ✨ 核心特性

- 🎨 **三种模式一键切换**
  - **Aura (氛围光)**：CPU 使用率决定颜色与呼吸节奏
  - **音乐频谱**：系统音频能量驱动光带脉动
  - **竞速**：CPU 越高，光带越宽

- 🖥️ **系统托盘集成**：静默运行，右键菜单快速切换模式 / 退出
- 🔄 **开机自启**：默认开启，享受随系统启动的沉浸氛围
- 🚀 **极简部署**：双击 `install.bat` + `start.bat` 即刻体验

## 📦 环境要求

- **Operating System**: Windows 10 / 11
- **Python version**: 3.11 or higher (make sure to check **Add to PATH** during installation)
- **音频设备**：声卡（音乐频谱模式需要）

## 🚀 快速开始

1. **Install Python**: Go to [python.org](https://www.python.org/downloads/) and download and install Python 3.11.
2. **一键安装**：双击项目根目录下的 `install.bat` 自动安装依赖。
3. **启动应用**：双击 `start.bat` 启动。

> **提示**：启动后，应用会自动最小化到系统托盘，屏幕底部会开始显示动态光效。

## 🎮 模式切换

- 右键点击系统托盘图标
- 在菜单中选择 **“切换模式”** 即可在 Aura / 音乐频谱 / 竞速 之间循环切换
- 选择 **“退出”** 可关闭应用

## 🛠️ 开发说明

- 项目依赖主要包含：`psutil`、`pyaudio`、`numpy`、`tkinter` 等
- 如需手动安装依赖，可运行：`pip install -r requirements.txt`

## 📄 许可证

与条款

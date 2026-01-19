# 🚀 Python 网络加速工具箱 (GitHub + DNS 增强版)

一个基于 Python (Tkinter) 开发的轻量级 Windows 网络优化工具。集成了 GitHub 访问修复和智能 DNS 优选功能，采用现代化左右分栏布局，支持实时日志监控与右键快捷设置。

![Python](https://img.shields.io/badge/Python-3.8%2B-blue)
![Platform](https://img.shields.io/badge/Platform-Windows-win)
![License](https://img.shields.io/badge/License-MIT-green)

## ✨ 主要功能

### 1. GitHub 访问修复 (Hosts 更新)
- **一键更新**：自动从 `GitHub520` 或 `HelloGitHub` 源下载最新的 Hosts 配置。
- **本地预览**：在界面直接预览本地 Hosts 文件内容（自动过滤，仅显示与 GitHub 相关的条目）。
- **智能写入**：自动备份原 Hosts 文件，并安全追加/更新 GitHub 相关的 IP 映射。

### 2. 智能 DNS 优选
- **多源测速**：内置阿里、腾讯、百度、Google、Cloudflare、114 等主流 DNS 服务商。
- **并发 Ping 测试**：采用多线程并发 Ping，快速得出当前网络环境下的延迟数据。
- **自动排序**：根据延迟毫秒数 (ms) 自动将最快的 DNS 排在首位。

### 3. 高级交互体验
- **📊 宽屏可视化布局**：
    - **左侧**：功能操作区与数据展示区。
    - **右侧**：固定侧边栏实时显示运行日志，监控每一步操作。
- **🖱️ 右键快捷菜单**：在 DNS 测速结果列表中，支持**右键点击**任意条目：
    - `★ 设为 主 DNS` (Primary)
    - `☆ 设为 副 DNS` (Secondary)
- **⚡ 自动/手动模式**：
    - 启动时自动进行后台测速（不自动应用，防止误操作）。
    - 点击按钮可一键“测速并自动应用”最快的前两个 DNS。

### 4. 系统底层集成
- **自动提权**：程序启动时自动请求 Windows 管理员权限（UAC），无需手动右键以管理员运行。
- **即时生效**：修改 DNS 或 Hosts 后，自动执行 `ipconfig /flushdns` 刷新缓存。
- **网络识别**：自动识别当前连接互联网的网卡名称（如 "WLAN" 或 "以太网"）。

---

## 🛠️ 运行环境

- **操作系统**: Windows 10 / 11 (依赖 `netsh` 和 `ipconfig` 命令)
- **Python 版本**: Python 3.x
- **依赖库**: 均为 Python 标准库，无需 `pip install` 任何第三方包。
    - `tkinter` (GUI)
    - `subprocess` (执行系统命令)
    - `ctypes` (管理员权限检查)
    - `threading` (多线程防卡顿)
    - `urllib` (网络请求)

---

## 🚀 如何使用

### 方法一：直接运行源码

1. 克隆或下载本项目代码。
2. 打开终端（CMD 或 PowerShell）。
3. 运行脚本：
   ```bash
   python main.py

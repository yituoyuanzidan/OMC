#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"
echo "[1/3] 安装依赖..."
python3 -m pip install -r requirements.txt
python3 -m pip show pyinstaller >/dev/null 2>&1 || python3 -m pip install pyinstaller
echo "[2/3] 打包（Linux 版）..."
python3 -m PyInstaller --noconfirm --clean OMC.spec
echo "[3/3] 完成：dist/OMC/OMC"
echo "若运行报缺库，先装：sudo apt install -y libxkbcommon-x11-0 libxcb-cursor0 libxcb-icccm4 libxcb-keysyms1 libxcb-shape0 libxcb-xinerama0 libgl1 libegl1 fonts-noto-cjk"
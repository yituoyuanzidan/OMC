#!/usr/bin/env bash
# OMC 启动器 · macOS 打包脚本
# 用法（必须在 macOS 上执行，PyInstaller 不能跨系统交叉编译）：
#   bash build_macos.sh
# 产物：
#   dist/OMC.app
#   dist/OMC-macOS-<版本>-<架构>.zip
#   dist/OMC-macOS-<版本>-<架构>.dmg
set -euo pipefail
cd "$(dirname "$0")"

VERSION="$(python3 -c "import re;s=open('core/update.py',encoding='utf-8').read();print(re.search(r'VERSION\s*=\s*\"([^\"]+)\"',s).group(1))")"
MACHINE="$(uname -m)"
case "$MACHINE" in
  arm64) ARCH="arm64" ;;
  x86_64) ARCH="x64" ;;
  *) ARCH="$MACHINE" ;;
esac
if [ "${OMC_TARGET_ARCH:-}" != "" ]; then ARCH="$OMC_TARGET_ARCH"; fi

echo "[1/5] 安装依赖（OMC ${VERSION} / macOS ${ARCH}）..."
python3 -m pip install --upgrade pip >/dev/null
if ! python3 -m pip install -r requirements.txt; then
  echo "警告：部分依赖安装失败，改为逐个安装（缺失的可选依赖不影响打包）"
  for pkg in "PySide6>=6.6" faster-whisper ctranslate2 tokenizers onnxruntime av sounddevice numpy zhconv; do
    python3 -m pip install "$pkg" || echo "跳过可选依赖：$pkg"
  done
fi
python3 -m pip install pyinstaller || python3 -m pip install --user pyinstaller

echo "[2/5] 生成 .icns 图标..."
ICON_SRC=""
if [ -f assets/omc_logo.png ]; then ICON_SRC="assets/omc_logo.png"
elif [ -f assets/sword_preview.png ]; then ICON_SRC="assets/sword_preview.png"; fi
if [ -n "$ICON_SRC" ]; then
  rm -rf /tmp/omc.iconset && mkdir -p /tmp/omc.iconset
  for s in 16 32 128 256 512; do
    sips -z $s $s "$ICON_SRC" --out /tmp/omc.iconset/icon_${s}x${s}.png >/dev/null
    d=$((s*2))
    sips -z $d $d "$ICON_SRC" --out /tmp/omc.iconset/icon_${s}x${s}@2x.png >/dev/null
  done
  iconutil -c icns /tmp/omc.iconset -o assets/sword.icns
fi

echo "[3/5] 打包（PyInstaller）..."
python3 -m PyInstaller --noconfirm --clean OMC.spec

if [ ! -d "dist/OMC.app" ]; then
  echo "打包失败：没生成 dist/OMC.app"
  exit 1
fi

echo "[4/5] 临时签名（ad-hoc）..."
# Apple Silicon 上未签名的 arm64 程序会被系统直接杀掉，这里做本机临时签名。
# 没有 Apple 开发者证书时只能 ad-hoc 签名，首次打开需要右键 -> 打开。
codesign --force --deep --sign - dist/OMC.app || echo "警告：codesign 失败，应用可能无法在 Apple Silicon 上启动"

OUT_ZIP="dist/OMC-macOS-${VERSION}-${ARCH}.zip"
OUT_DMG="dist/OMC-macOS-${VERSION}-${ARCH}.dmg"
echo "[5/5] 生成压缩包与 dmg..."
rm -f "$OUT_ZIP" "$OUT_DMG"
# ditto 会保留 .app 内部的符号链接和签名信息（不能用 zip 直接压）
ditto -c -k --sequesterRsrc --keepParent "dist/OMC.app" "$OUT_ZIP"
STAGE="$(mktemp -d /tmp/omc_dmg.XXXXXX)"
cp -R "dist/OMC.app" "$STAGE/OMC.app"
ln -s /Applications "$STAGE/Applications"
hdiutil create -volname "OMC 启动器" -srcfolder "$STAGE" -ov -format UDZO "$OUT_DMG" >/dev/null || true
rm -rf "$STAGE"

echo ""
echo "打包完成："
echo "  应用：dist/OMC.app"
echo "  压缩包：$OUT_ZIP"
[ -f "$OUT_DMG" ] && echo "  安装盘：$OUT_DMG"
echo ""
echo "首次打开若被 Gatekeeper 拦：右键 -> 打开；或在终端执行："
echo "  xattr -dr com.apple.quarantine /Applications/OMC.app"
echo "想免提示需要 Apple 开发者证书做正式签名 + 公证（本脚本未内置证书）。"
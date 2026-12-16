
"""三平台通用打包脚本。

用法（在各自系统上执行，PyInstaller 不能交叉编译）：
  Windows : python -m PyInstaller --noconfirm OMC.spec   -> dist/OMC/OMC.exe
  macOS   : python -m PyInstaller --noconfirm OMC.spec   -> dist/OMC.app
  Linux   : python -m PyInstaller --noconfirm OMC.spec   -> dist/OMC/OMC
"""
import glob
import os
import sys

APP_NAME = "OMC"
IS_WIN = os.name == "nt"
IS_MAC = sys.platform == "darwin"


APP_VER = "1.0"
try:
    import io
    import re
    with io.open(os.path.join(SPECPATH, "core", "update.py"), encoding="utf-8") as _f:
        _m = re.search(r'VERSION\s*=\s*"([^"]+)"', _f.read())
        if _m:
            APP_VER = _m.group(1)
except Exception:
    pass



datas = []
for p in glob.glob(os.path.join(SPECPATH, "assets", "*")):
    if os.path.isdir(p):
        datas.append((p, os.path.join("assets", os.path.basename(p))))
    else:
        datas.append((p, "assets"))



binaries = []
_calc = os.path.join(SPECPATH, "bin", "omcseeds.exe")
if IS_WIN and os.path.exists(_calc):
    binaries.append((_calc, "bin"))



if not IS_WIN and not IS_MAC:
    for _lib in glob.glob(os.path.join(SPECPATH, "bin", "linux", "libxcb-cursor.so*")):
        binaries.append((_lib, "."))


try:
    import PySide6 as _pyside
    _qtmm = os.path.join(os.path.dirname(_pyside.__file__), "plugins", "multimedia")
    if os.path.isdir(_qtmm):
        datas.append((_qtmm, os.path.join("PySide6", "plugins", "multimedia")))
except Exception:
    pass

icon = None
if IS_WIN and os.path.exists(os.path.join(SPECPATH, "assets", "sword.ico")):
    icon = os.path.join(SPECPATH, "assets", "sword.ico")
elif IS_MAC and os.path.exists(os.path.join(SPECPATH, "assets", "sword.icns")):
    icon = os.path.join(SPECPATH, "assets", "sword.icns")





_manifest = None
_mf = os.path.join(SPECPATH, "omc.manifest")
if IS_WIN and os.path.exists(_mf):
    try:
        import io as _io2
        _manifest = _io2.open(_mf, encoding="utf-8").read()
        print("manifest -> omc.manifest")
    except Exception as _e:
        print("读 manifest 失败：%s" % _e)
        _manifest = None



_libs = os.path.join(SPECPATH, "_libs")
if IS_WIN and os.path.isdir(_libs):
    datas.append((_libs, "_libs"))





_dlp = os.path.join(SPECPATH, "_tools", "yt-dlp.pyz")
if os.path.exists(_dlp):
    datas.append((_dlp, "_tools"))





_hidden = ["PIL", "PIL.Image", "PIL.ImageDraw", "PIL.ImageFont",
           "qrcode", "qrcode.image.pil", "qrcode.image.base",


           "core.syscheck",


           "core.single", "core.taskbar",

           "urllib.request", "ssl"]
_extra_data, _extra_bin = [], []
try:
    from PyInstaller.utils.hooks import collect_all
    for _pkg in ("faster_whisper", "ctranslate2", "tokenizers", "sounddevice",
                 "onnxruntime", "huggingface_hub", "zhconv", "av", "numpy"):
        try:
            _d, _b, _h = collect_all(_pkg)
            _extra_data += _d
            _extra_bin += _b
            _hidden += _h
        except Exception:
            pass
except Exception:
    pass
datas += _extra_data
binaries += _extra_bin



try:
    import io
    import tempfile
    _vdir = tempfile.mkdtemp(prefix="omc_ver_")
    _vfile = os.path.join(_vdir, "omc_version.txt")
    with io.open(_vfile, "w", encoding="utf-8") as _f:
        _f.write(str(APP_VER))
    datas.append((_vfile, "."))
    print("omc_version.txt -> %s" % APP_VER)
except Exception as _e:
    print("写 omc_version.txt 失败：%s" % _e)




_verfile = None
try:
    import io as _io
    import tempfile as _tf
    _parts = str(APP_VER).split(".")
    while len(_parts) < 4:
        _parts.append("0")
    _tup = ",".join(str(int(p)) if str(p).isdigit() else "0"
                    for p in _parts[:4])
    _ver_text = """VSVersionInfo(
  ffi=FixedFileInfo(
    filevers=(%s),
    prodvers=(%s),
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable('080404b0', [
        StringStruct('CompanyName', 'OMC'),
        StringStruct('FileDescription', '\u004f\u004d\u0043 \u542f\u52a8\u5668'),
        StringStruct('FileVersion', '%s'),
        StringStruct('InternalName', 'OMC'),
        StringStruct('LegalCopyright', 'Copyright (C) 2026 OMC'),
        StringStruct('LegalTrademarks', 'OMC'),
        StringStruct('OriginalFilename', 'OMC.exe'),
        StringStruct('PrivateBuild', 'OMC Launcher'),
        StringStruct('ProductName', '\u004f\u004d\u0043 \u542f\u52a8\u5668'),
        StringStruct('ProductVersion', '%s'),
        StringStruct('Comments', 'Minecraft launcher')
      ])
    ]),
    VarFileInfo([VarStruct('Translation', [2052, 1200])])
  ]
)
""" % (_tup, _tup, APP_VER, APP_VER)
    _vdir2 = _tf.mkdtemp(prefix="omc_verinfo_")
    _verfile = os.path.join(_vdir2, "version_info.txt")
    with _io.open(_verfile, "w", encoding="utf-8") as _f:
        _f.write(_ver_text)
    print("version_info.txt -> %s" % APP_VER)
except Exception as _e:
    print("写 version_info.txt 失败：%s" % _e)

a = Analysis(
    [os.path.join(SPECPATH, "main.py")],
    pathex=[SPECPATH],
    binaries=binaries,
    datas=datas,
    hiddenimports=_hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],



    excludes=["tkinter", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets",
              "PySide6.QtQml", "PySide6.QtQuick", "PySide6.Qt3DCore",
              "idlelib", "turtle", "turtledemo", "lib2to3", "pydoc_data",
              "xmlrpc", "this"],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,



    icon=icon if icon else None,
    version=_verfile,
    manifest=_manifest,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name=APP_NAME,
)

if IS_MAC:
    app = BUNDLE(
        coll,
        name=APP_NAME + ".app",
        icon=icon,
        bundle_identifier="com.omc.launcher",
        info_plist={
            "CFBundleName": "OMC",
            "CFBundleDisplayName": "OMC 启动器",
            "CFBundleShortVersionString": APP_VER,
            "CFBundleVersion": APP_VER,
            "NSHighResolutionCapable": True,
            "LSMinimumSystemVersion": "11.0",
            "LSApplicationCategoryType": "public.app-category.games",
            "CFBundleDevelopmentRegion": "zh_CN",
            "NSHumanReadableCopyright": "Copyright (C) 2026 OMC",
            "NSPrincipalClass": "NSApplication",
        },
    )

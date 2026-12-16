@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo [1/3] 安装依赖...
python -m pip install -r requirements.txt >nul
python -m pip show pyinstaller >nul 2>nul || python -m pip install pyinstaller
echo [2/3] 打包（Windows 版）...
python -m PyInstaller --noconfirm --clean OMC.spec
if errorlevel 1 goto fail
echo [3/3] 完成：dist\OMC\OMC.exe
echo 整个 dist\OMC 文件夹可直接拷给别人用，目标机不需要装 Python。
pause
exit /b 0
:fail
echo 打包失败，请把上面的报错发回来。
pause
exit /b 1
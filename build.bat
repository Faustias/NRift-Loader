@echo off
chcp 65001 >nul
cd /d "%~dp0"
python -m pip install --upgrade yt-dlp pyinstaller pillow
rem 1) portable build (single file)
python -m PyInstaller --noconfirm --onefile --windowed --name RiftLoader --icon icon.ico --add-data "icon.ico;." riftloader.py
rem 2) folder build for installer (faster startup)
python -m PyInstaller --noconfirm --onedir --windowed --name RiftLoader --icon icon.ico --add-data "icon.ico;." --distpath build_onedir --workpath build\onedir riftloader.py
rem 3) Windows installer (requires Inno Setup 6)
python installer\make_wizard_images.py
"%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" /Q installer\RiftLoader.iss
echo.
echo Done: dist\RiftLoader.exe and dist\RiftLoader-Setup.exe
pause

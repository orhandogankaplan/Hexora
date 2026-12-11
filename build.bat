@echo off
chcp 65001 >nul
title Hexora build
cd /d "%~dp0"
echo.
echo   Building Hexora.exe ...
if not exist ".venv\Scripts\python.exe" ( py -3 -m venv .venv || goto fail )
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt -r requirements-extra.txt pyinstaller || goto fail
".venv\Scripts\python.exe" Hexora.pyw --write-icon build\Hexora.ico || goto fail
".venv\Scripts\pyinstaller.exe" --noconfirm --clean --windowed --onedir --name Hexora ^
  --icon build\Hexora.ico --add-data "hexora\web;hexora\web" --collect-all vosk --collect-all faster_whisper --collect-all ctranslate2 --collect-all onnxruntime --collect-data _sounddevice_data --collect-data _soundfile_data --collect-submodules winrt --hidden-import pycaw.pycaw Hexora.pyw || goto fail
set ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe
if exist "%ISCC%" (
  "%ISCC%" installer\Hexora.iss || goto fail
  echo   Installer: dist\Hexora-Kurulum.exe
) else (
  echo   Inno Setup 6 is not installed, so only the folder was built. https://jrsoftware.org/isdl.php
)
echo.
echo   Done: dist\Hexora\Hexora.exe
echo.
pause
exit /b 0
:fail
echo.
echo   Build failed. Take a screenshot of this window.
pause
exit /b 1

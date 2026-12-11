@echo off
chcp 65001 >nul
title Hexora kurulumu
cd /d "%~dp0"
echo.
echo   Hexora kuruluyor...
echo.

rem Packages go to %LOCALAPPDATA%\Hexora\venv, outside OneDrive (syncing them locks files and wastes space)
set "VENV=%LOCALAPPDATA%\Hexora\venv"

set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY ( where python >nul 2>nul && set "PY=python" )
if not defined PY goto nopython
%PY% -c "import sys; sys.exit(0 if sys.version_info[:2] >= (3,10) else 1)" || goto oldpython

rem a running Hexora keeps its files busy: close it first
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*' -and $_.CommandLine -match 'Hexora' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" >nul 2>nul

rem a half-made environment from an earlier try is started again
if exist "%VENV%\Scripts\python.exe" (
  "%VENV%\Scripts\python.exe" -c "import sys" >nul 2>nul || rmdir /s /q "%VENV%" >nul 2>nul
)
if exist "%VENV%\Scripts\python.exe" (
  "%VENV%\Scripts\python.exe" -c "import sys" >nul 2>nul || set "VENV=%LOCALAPPDATA%\Hexora\venv2"
)
if not exist "%VENV%\Scripts\python.exe" (
  echo   [1/3] Sanal ortam hazirlaniyor...
  if not exist "%LOCALAPPDATA%\Hexora" mkdir "%LOCALAPPDATA%\Hexora"
  %PY% -m venv "%VENV%" || goto fail
)
echo   [2/3] Gerekli paketler indiriliyor (ilk seferde 1-2 dakika surer)...
"%VENV%\Scripts\python.exe" -m pip install --disable-pip-version-check -q --upgrade pip >nul 2>nul
"%VENV%\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt || goto fail
"%VENV%\Scripts\python.exe" -c "import PySide6, vosk, sounddevice, edge_tts" || goto fail
echo         Istege bagli eklentiler deneniyor (olmazsa sorun degil)...
"%VENV%\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements-extra.txt >nul 2>nul || echo         Gelismis taniyici bu Python'a henuz kurulamiyor; hizli tanima ile calisacak.

echo   [3/3] Kisayollar olusturuluyor...
> "%LOCALAPPDATA%\Hexora\venv-path.txt" echo %VENV%
"%VENV%\Scripts\python.exe" Hexora.pyw --install || goto fail

start "" "%VENV%\Scripts\pythonw.exe" "%~dp0Hexora.pyw"
echo.
echo   Tamam! Hexora calisiyor. Ilk acilista Turkce ses modelini indirecek (35 MB).
echo   - Konusmak icin: "Hey Hexora" de ya da Ctrl + Alt + Bosluk
echo   - Windows guvenlik duvari sorarsa "Erisime izin ver" de (telefon icin)
echo   - Baslat menusunde ve masaustunde "Hexora" kisayolu var
if exist ".venv" echo   - Bu klasordeki eski .venv klasorunu artik silebilirsin.
echo.
pause
exit /b 0

:oldpython
echo.
echo   Python 3.10 ya da daha yenisi gerekiyor. Acilan sayfadan son surumu kur
echo   ("Add python.exe to PATH" isaretli), sonra bu dosyayi tekrar calistir.
start https://www.python.org/downloads/
pause
exit /b 1

:nopython
echo   Python bulunamadi. Acilan sayfadan Python'u indir,
echo   kurarken "Add python.exe to PATH" kutusunu isaretle,
echo   sonra bu dosyayi tekrar calistir.
start https://www.python.org/downloads/
pause
exit /b 1

:fail
echo.
echo   Kurulum yarida kaldi. Bu pencerenin ekran goruntusunu al.
pause
exit /b 1

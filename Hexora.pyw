"""Double-click to start Hexora without a console window."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def _venv() -> str:
    """The environment install.bat made: %LOCALAPPDATA%\\Hexora\\venv (outside OneDrive), else .venv here."""
    local = os.environ.get("LOCALAPPDATA", "")
    try:
        with open(os.path.join(local, "Hexora", "venv-path.txt"), encoding="utf-8", errors="ignore") as f:
            p = os.path.join(f.read().strip(), "Scripts", "pythonw.exe")
            if os.path.exists(p):
                return p
    except OSError:
        pass
    for p in (os.path.join(local, "Hexora", "venv", "Scripts", "pythonw.exe"),
              os.path.join(HERE, ".venv", "Scripts", "pythonw.exe")):
        if os.path.exists(p):
            return p
    return ""


VENV = _venv()

# Started with the system Python (double-click)? Hand over to the project's own environment.
if VENV and os.path.normcase(os.path.abspath(sys.executable)) != os.path.normcase(VENV):
    subprocess.Popen([VENV, os.path.join(HERE, "Hexora.pyw"), *sys.argv[1:]], cwd=HERE)
    sys.exit(0)

sys.path.insert(0, HERE)
try:
    from hexora.app import main
except ImportError as exc:
    import ctypes
    ctypes.windll.user32.MessageBoxW(None, f"{exc}\n\ninstall.bat dosyasını çalıştırın / run install.bat", "Hexora", 0x10)
    sys.exit(1)
sys.exit(main())

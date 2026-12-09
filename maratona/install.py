"""
install.py — Autoinstalação: basta abrir o MaratonaVideos.exe de qualquer lugar.

Na primeira execução (ou quando você abre uma versão nova baixada em outra pasta),
o programa se copia para:

    %LOCALAPPDATA%\\Programs\\MaratonaVideos

e se reabre de lá. Menu do Explorer, vigia, início com o Windows e ícones passam a
apontar para essa pasta fixa, e um atalho "Maratona" é criado no Menu Iniciar.
A pasta de onde você abriu o .exe pode ser apagada depois.
"""

from __future__ import annotations

import filecmp
import os
import shutil
import subprocess
import sys
from pathlib import Path

APP_FOLDER = "MaratonaVideos"
SHORTCUT_NAME = "Maratona.lnk"


def install_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / "Programs" / APP_FOLDER


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def is_installed_copy() -> bool:
    return Path(sys.executable).resolve().parent == install_dir().resolve()


def _copy_tree(src: Path, dst: Path) -> None:
    """Copia só o que mudou. Arquivos em uso (a DLL dos ícones fica aberta no
    Explorer) e idênticos são pulados; se diferentes e em uso, mantém o atual."""
    for file in src.rglob("*"):
        if file.is_dir():
            continue
        target = dst / file.relative_to(src)
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() and filecmp.cmp(file, target, shallow=False):
            continue
        try:
            shutil.copy2(file, target)
        except PermissionError:
            if not target.exists():
                raise
            # Em uso (ex.: DLL carregada pelo Explorer): fica a versão atual.


def install_and_relaunch(argv: list[str]) -> bool:
    """Se este .exe não está na pasta fixa, instala lá e reabre de lá.
    Retorna True se reabriu (este processo deve terminar)."""
    if not is_frozen() or is_installed_copy():
        return False
    from . import watcher

    watcher.stop_and_wait()  # o vigia antigo trava o .exe instalado
    source = Path(sys.executable).resolve().parent
    _copy_tree(source, install_dir())
    exe = install_dir() / Path(sys.executable).name
    subprocess.Popen([str(exe), *argv], close_fds=True)
    return True


# --------------------------------------------------------------------------- #
# Atalho no Menu Iniciar
# --------------------------------------------------------------------------- #
def _shortcut_path() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    return Path(base) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / SHORTCUT_NAME


def create_shortcut() -> None:
    if not is_frozen():
        return
    import win32com.client

    path = _shortcut_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    link = win32com.client.Dispatch("WScript.Shell").CreateShortcut(str(path))
    link.TargetPath = sys.executable
    link.WorkingDirectory = str(Path(sys.executable).parent)
    link.IconLocation = f"{sys.executable},0"
    link.Description = "Maratona — escolher pasta de vídeos"
    link.Save()


def remove_shortcut() -> None:
    _shortcut_path().unlink(missing_ok=True)


def schedule_self_delete() -> None:
    """Apaga a pasta instalada alguns segundos depois que este processo fechar."""
    if not (is_frozen() and is_installed_copy()):
        return
    folder = install_dir()
    subprocess.Popen(
        f'cmd /c timeout /t 4 /nobreak >nul & rmdir /s /q "{folder}"',
        creationflags=subprocess.CREATE_NO_WINDOW, close_fds=True,
    )

"""
overlay.py — Instala/remove os ícones sobrepostos (⏳ / ✅) do Explorer.

São duas partes:
  1. Registro COM da DLL em HKEY_CURRENT_USER\\Software\\Classes\\CLSID (sem admin).
  2. A lista de "ShellIconOverlayIdentifiers" do Explorer, que o Windows só aceita
     em HKEY_LOCAL_MACHINE -> pede permissão de administrador (UAC) uma vez.

Limite do Windows: só ~11 ícones sobrepostos de programas funcionam ao mesmo tempo
(o OneDrive usa 7). O Windows usa os primeiros em ordem alfabética, por isso os
nomes começam com dois espaços (ficam antes dos do OneDrive, que usam um).
"""

from __future__ import annotations

import subprocess
import sys
import winreg
from pathlib import Path

import pywintypes
import win32event
import win32process
from win32com.shell import shell, shellcon

ASSEMBLY = "MaratonaOverlay, Version=1.0.0.0, Culture=neutral, PublicKeyToken=null"
HANDLERS = [
    # (nome na lista do Explorer, CLSID, classe .NET)
    ("  Maratona1Concluido", "{6A3C1E52-8F4B-4D7E-9C21-5B0D7A1E9F01}", "MaratonaOverlay.DoneOverlay"),
    ("  Maratona2Andamento", "{6A3C1E52-8F4B-4D7E-9C21-5B0D7A1E9F02}", "MaratonaOverlay.WatchingOverlay"),
]
IDENTIFIERS = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\ShellIconOverlayIdentifiers"
APPROVED = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Shell Extensions\Approved"


def dll_path() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS) / "overlay" / "MaratonaOverlay.dll"  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent.parent / "overlay" / "build" / "MaratonaOverlay.dll"


def is_installed() -> bool:
    try:
        winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, f"{IDENTIFIERS}\\{HANDLERS[0][0]}").Close()
        return True
    except OSError:
        return False


def overlay_slots_in_use() -> int:
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, IDENTIFIERS) as key:
            return winreg.QueryInfoKey(key)[0]
    except OSError:
        return 0


# --------------------------------------------------------------------------- #
# Parte 1: registro COM (usuário atual)
# --------------------------------------------------------------------------- #
def _set(root, path: str, name: str, value: str) -> None:
    with winreg.CreateKeyEx(root, path, 0, winreg.KEY_WRITE) as key:
        winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)


def _delete_tree(root, path: str) -> None:
    try:
        with winreg.OpenKey(root, path, 0, winreg.KEY_ALL_ACCESS) as key:
            while True:
                try:
                    child = winreg.EnumKey(key, 0)
                except OSError:
                    break
                _delete_tree(root, f"{path}\\{child}")
        winreg.DeleteKey(root, path)
    except FileNotFoundError:
        pass


def register_com() -> None:
    dll = dll_path()
    if not dll.exists():
        raise FileNotFoundError(f"DLL dos ícones não encontrada: {dll}")
    codebase = dll.as_uri()
    for _name, clsid, cls in HANDLERS:
        base = rf"Software\Classes\CLSID\{clsid}"
        _set(winreg.HKEY_CURRENT_USER, base, "", f"Maratona - {cls}")
        server = base + r"\InprocServer32"
        _set(winreg.HKEY_CURRENT_USER, server, "", "mscoree.dll")
        _set(winreg.HKEY_CURRENT_USER, server, "ThreadingModel", "Both")
        _set(winreg.HKEY_CURRENT_USER, server, "Class", cls)
        _set(winreg.HKEY_CURRENT_USER, server, "Assembly", ASSEMBLY)
        _set(winreg.HKEY_CURRENT_USER, server, "RuntimeVersion", "v4.0.30319")
        _set(winreg.HKEY_CURRENT_USER, server, "CodeBase", codebase)


def unregister_com() -> None:
    for _name, clsid, _cls in HANDLERS:
        _delete_tree(winreg.HKEY_CURRENT_USER, rf"Software\Classes\CLSID\{clsid}")


# --------------------------------------------------------------------------- #
# Parte 2: lista do Explorer (HKLM, executado como administrador)
# --------------------------------------------------------------------------- #
def admin_install() -> None:
    for name, clsid, _cls in HANDLERS:
        _set(winreg.HKEY_LOCAL_MACHINE, f"{IDENTIFIERS}\\{name}", "", clsid)
        _set(winreg.HKEY_LOCAL_MACHINE, APPROVED, clsid, "Maratona")


def admin_uninstall() -> None:
    for name, clsid, _cls in HANDLERS:
        _delete_tree(winreg.HKEY_LOCAL_MACHINE, f"{IDENTIFIERS}\\{name}")
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, APPROVED, 0, winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, clsid)
        except OSError:
            pass


def run_elevated(argv: list[str]) -> bool:
    """Executa um comando como administrador (janela do UAC). False se o usuário cancelar."""
    exe, *args = argv
    try:
        info = shell.ShellExecuteEx(
            fMask=shellcon.SEE_MASK_NOCLOSEPROCESS, lpVerb="runas", lpFile=exe,
            lpParameters=subprocess.list2cmdline(args), nShow=0,
        )
    except pywintypes.error:
        return False  # UAC cancelado
    handle = info["hProcess"]
    win32event.WaitForSingleObject(handle, 120_000)
    return win32process.GetExitCodeProcess(handle) == 0


def restart_explorer() -> None:
    """O Explorer só carrega ícones sobrepostos novos ao reiniciar."""
    subprocess.run(["taskkill", "/f", "/im", "explorer.exe"], capture_output=True,
                   creationflags=subprocess.CREATE_NO_WINDOW)
    subprocess.Popen(["explorer.exe"], creationflags=subprocess.CREATE_NO_WINDOW)

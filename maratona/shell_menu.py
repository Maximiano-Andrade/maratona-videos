"""
shell_menu.py — Registra o menu "🎬 Maratona" no clique direito do Explorer.

Tudo fica em HKEY_CURRENT_USER (não precisa de administrador) e pode ser
removido com `MaratonaVideos.exe desinstalar`.

  Clique direito em um VÍDEO:
    🎬 Maratona ▸ ▶ Assistir · ⏭ Concluir e assistir o próximo
                  ⏳ Em andamento · ✅ Concluído · ⬜ Não assistido
                  ✅ Concluir todos até este

  Clique direito numa PASTA ou no fundo da pasta:
    🎬 Maratona ▸ ▶ Continuar maratona · 📊 Ver progresso · 🔄 Atualizar tags

Também acrescenta a propriedade "Marcas" (Tags) à dica que aparece ao passar
o mouse sobre o vídeo e ao modo de exibição "Lado a lado" do Explorer.
"""

from __future__ import annotations

import ctypes
import sys
import winreg
from pathlib import Path

from .library import VIDEO_EXTENSIONS

CLASSES = r"Software\Classes"
SFA = CLASSES + r"\SystemFileAssociations"
MENU_KEY = "Maratona"
ECF_SEPARATORBEFORE = 0x20

# (nome da chave, texto no menu, comando, separador antes?)
VIDEO_ITEMS = [
    ("1play", "▶  Assistir (marca ⏳)", "assistir", False),
    ("2next", "⏭  Concluir e assistir o próximo", "proximo", False),
    ("3watching", "⏳  Marcar: Em andamento", "andamento", True),
    ("4done", "✅  Marcar: Concluído", "concluido", False),
    ("5pending", "⬜  Marcar: Não assistido", "pendente", False),
    ("6until", "✅  Concluir todos até este", "ate-aqui", True),
]
FOLDER_ITEMS = [
    ("1continue", "▶  Continuar maratona", "continuar", False),
    ("2progress", "📊  Ver progresso", "progresso", False),
    ("3sync", "🔄  Atualizar tags (vídeos novos)", "sincronizar", True),
]
# Onde o menu de pasta aparece e qual variável o Explorer usa para o caminho.
FOLDER_TARGETS = [(CLASSES + r"\Directory\Background", "%V"), (CLASSES + r"\Directory", "%1")]

# Propriedades de exibição do Explorer que ganham a coluna "Marcas".
DISPLAY_VALUES = ("InfoTip", "TileInfo", "ExtendedTileInfo")
COPY_VALUES = ("FullDetails", "PreviewDetails")
KEYWORDS = "System.Keywords"


def argv_for(*args: str) -> list[str]:
    """Comando para executar o app (exe empacotado ou Python em modo desenvolvimento)."""
    if getattr(sys, "frozen", False):
        return [sys.executable, *args]
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    main_py = Path(__file__).resolve().parent.parent / "main.py"
    return [str(pythonw), str(main_py), *args]


def command_for(*args: str) -> str:
    """Linha de comando para o registro (cada parte entre aspas)."""
    return " ".join(f'"{a}"' for a in argv_for(*args))


RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_VALUE = "MaratonaVideos"


def register_autostart() -> None:
    """Inicia o vigia junto com o Windows."""
    _set(RUN_KEY, RUN_VALUE, command_for("vigiar"))


def unregister_autostart() -> None:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, RUN_VALUE)
    except OSError:
        pass


def _icon() -> str:
    return sys.executable if getattr(sys, "frozen", False) else "imageres.dll,-1005"


# --------------------------------------------------------------------------- #
# Helpers de registro
# --------------------------------------------------------------------------- #
def _set(path: str, name: str, value, kind=winreg.REG_SZ) -> None:
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_WRITE) as key:
        winreg.SetValueEx(key, name, 0, kind, value)


def _get(root, path: str, name: str):
    try:
        with winreg.OpenKey(root, path) as key:
            return winreg.QueryValueEx(key, name)[0]
    except OSError:
        return None


def _delete_tree(path: str) -> None:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_ALL_ACCESS) as key:
            while True:
                try:
                    child = winreg.EnumKey(key, 0)
                except OSError:
                    break
                _delete_tree(path + "\\" + child)
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, path)
    except FileNotFoundError:
        pass


def _prune_empty(path: str, stop: str) -> None:
    """Apaga chaves vazias subindo até `stop` (sem apagá-la)."""
    while path.lower() != stop.lower() and path.lower().startswith(stop.lower()):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as key:
                n_keys, n_values, _ = winreg.QueryInfoKey(key)
            if n_keys or n_values:
                return
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, path)
        except OSError:
            return
        path = path.rsplit("\\", 1)[0]


def _write_menu(base: str, title: str, items, arg: str) -> None:
    _delete_tree(base)
    _set(base, "MUIVerb", title)
    _set(base, "SubCommands", "")
    _set(base, "Icon", _icon())
    _set(base, "MultiSelectModel", "Player")  # aparece mesmo com muitos vídeos selecionados
    for key, label, cmd, separator in items:
        item = f"{base}\\shell\\{key}"
        _set(item, "MUIVerb", label)
        _set(item, "MultiSelectModel", "Player")
        if separator:
            _set(item, "CommandFlags", ECF_SEPARATORBEFORE, winreg.REG_DWORD)
        _set(item + "\\command", "", command_for(cmd, arg))


# --------------------------------------------------------------------------- #
# Registrar / remover
# --------------------------------------------------------------------------- #
def register(owned_values: list) -> None:
    """Cria (ou recria, com o caminho atual do .exe) todos os menus."""
    for ext in sorted(VIDEO_EXTENSIONS):
        _write_menu(f"{SFA}\\{ext}\\shell\\{MENU_KEY}", "🎬 Maratona", VIDEO_ITEMS, "%1")
        _add_keywords_to_display(ext, owned_values)
    for base, arg in FOLDER_TARGETS:
        _write_menu(f"{base}\\shell\\{MENU_KEY}", "🎬 Maratona", FOLDER_ITEMS, arg)
    _notify_assoc_changed()


def _add_keywords_to_display(ext: str, owned_values: list) -> None:
    """Coloca 'Marcas' na dica do mouse e no modo 'Lado a lado' deste formato."""
    path = f"{SFA}\\{ext}"
    for name in DISPLAY_VALUES + COPY_VALUES:
        mine = _get(winreg.HKEY_CURRENT_USER, path, name)
        system = _get(winreg.HKEY_LOCAL_MACHINE, path, name)
        if mine is not None and [path, name] not in owned_values:
            continue  # valor criado por você/outro programa: não mexe
        base = system if isinstance(system, str) else None
        if name in DISPLAY_VALUES:
            props = (base or "prop:System.ItemType;System.Size;System.Media.Duration").removeprefix("prop:")
            if KEYWORDS not in props:
                props = f"{KEYWORDS};{props}"
            value = "prop:" + props
        elif base:
            value = base  # cópia do padrão do Windows (evita perder o painel de detalhes)
        else:
            continue
        _set(path, name, value)
        if [path, name] not in owned_values:
            owned_values.append([path, name])


def unregister(owned_values: list) -> None:
    for ext in VIDEO_EXTENSIONS:
        _delete_tree(f"{SFA}\\{ext}\\shell\\{MENU_KEY}")
        _prune_empty(f"{SFA}\\{ext}\\shell", SFA)
    for base, _arg in FOLDER_TARGETS:
        _delete_tree(f"{base}\\shell\\{MENU_KEY}")
    for path, name in owned_values:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, name)
        except OSError:
            pass
        _prune_empty(path, SFA)
    owned_values.clear()
    _notify_assoc_changed()


def _notify_assoc_changed() -> None:
    SHCNE_ASSOCCHANGED = 0x08000000
    ctypes.windll.shell32.SHChangeNotify(SHCNE_ASSOCCHANGED, 0, None, None)

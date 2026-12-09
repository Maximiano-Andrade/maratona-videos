"""
cli.py — Comandos do app. Não há janela: o único diálogo é o seletor de pasta.

  MaratonaVideos.exe                      instala (se preciso) e escolhe a pasta de vídeos
  MaratonaVideos.exe instalar             só instala/atualiza (sem escolher pasta)
  MaratonaVideos.exe assistir   <vídeo>   marca ⏳ e abre no player padrão
  MaratonaVideos.exe proximo    <vídeo>   marca ✅ e abre o próximo não concluído
  MaratonaVideos.exe andamento  <vídeo>   marca ⏳
  MaratonaVideos.exe concluido  <vídeo>   marca ✅
  MaratonaVideos.exe pendente   <vídeo>   marca ⬜
  MaratonaVideos.exe ate-aqui   <vídeo>   marca ✅ todos até este (na ordem natural)
  MaratonaVideos.exe continuar  <pasta>   abre o vídeo em andamento ou o próximo ⬜
  MaratonaVideos.exe progresso  <pasta>   mostra "12 / 45 vídeos concluídos - 26%"
  MaratonaVideos.exe sincronizar <pasta>  coloca ⬜ nos vídeos novos e reaplica pendentes
  MaratonaVideos.exe vigiar               vigia invisível: marca ✅ quando o vídeo acaba
  MaratonaVideos.exe icones               instala os ícones ⏳/✅ sobre os vídeos (admin)
  MaratonaVideos.exe desinstalar          remove menu, ícones e vigia

O Explorer chama esses comandos pelo menu de clique direito "🎬 Maratona".
"""

from __future__ import annotations

import ctypes
import os
import sys
import traceback
from pathlib import Path

import pythoncom

from . import install, overlay, shell_menu, state, watcher
from .core import open_folder, progress_text
from .tags import DONE, PENDING, WATCHING

TITLE = "Maratona"
MB_ICONERROR, MB_ICONWARNING, MB_ICONINFO, MB_ICONQUESTION = 0x10, 0x30, 0x40, 0x20
MB_YESNO, IDYES = 0x04, 6
MB_TOPMOST, MB_SETFOREGROUND = 0x40000, 0x10000


def msgbox(text: str, icon: int = MB_ICONINFO) -> None:
    ctypes.windll.user32.MessageBoxW(None, text, TITLE, icon | MB_TOPMOST | MB_SETFOREGROUND)


def ask(text: str) -> bool:
    flags = MB_YESNO | MB_ICONQUESTION | MB_TOPMOST | MB_SETFOREGROUND
    return ctypes.windll.user32.MessageBoxW(None, text, TITLE, flags) == IDYES


# --------------------------------------------------------------------------- #
# Configuração inicial
# --------------------------------------------------------------------------- #
def ensure_integration() -> None:
    """Deixa tudo apontando para este .exe: menu, início com o Windows, atalho no
    Menu Iniciar, ícones e vigia. Roda sempre que o app é aberto (é rápido), então
    mover ou atualizar o programa se corrige sozinho."""
    with state.config() as cfg:
        shell_menu.register(cfg["owned_registry_values"])
    shell_menu.register_autostart()
    install.create_shortcut()
    if overlay.is_installed():
        overlay.register_com()  # atualiza o caminho da DLL dos ícones
    watcher.restart()


def cmd_setup() -> None:
    """Abrir o .exe: escolhe a pasta, aplica as tags e mostra o resumo."""
    import tkinter as tk
    from tkinter import filedialog

    tk_root = tk.Tk()
    tk_root.withdraw()
    tk_root.attributes("-topmost", True)
    chosen = filedialog.askdirectory(parent=tk_root, title="Maratona — escolha a pasta dos vídeos")
    tk_root.destroy()
    if not chosen:
        return

    root = Path(chosen).resolve()
    state.register_root(root)

    with open_folder(root) as folder:
        if not folder.videos:
            msgbox(f"Nenhum vídeo encontrado em:\n{root}", MB_ICONWARNING)
            return
        folder.sync()
        summary = progress_text(folder)
        unsupported = len(folder.unsupported)

    if not overlay.is_installed():
        install_icons(ask_first=True)

    os.startfile(str(root))  # abre a pasta no Explorer
    extra = ""
    if unsupported:
        extra = (f"\n\n⚠ {unsupported} vídeo(s) em formato sem suporte a Tags no Windows "
                 "(ex.: .mkv/.avi): o status aparece só pelo ícone.")
    msgbox(
        summary + "\n\n"
        "Pronto! Tudo funciona direto no Explorer:\n\n"
        "• ÍCONE no vídeo: ⏳ laranja = em andamento, ✅ verde = concluído.\n"
        "• AUTOMÁTICO: ao dar play o vídeo vira ⏳; ao chegar no fim vira ✅.\n"
        "• MANUAL: clique direito no vídeo → 🎬 Maratona.\n"
        "  (No Windows 11 fica em \"Mostrar mais opções\" ou Shift + clique direito.)\n"
        "• CONTINUAR: clique direito no fundo da pasta → 🎬 Maratona → Continuar." + extra
    )


def install_icons(ask_first: bool) -> None:
    if ask_first and not ask(
        "Mostrar ícones ⏳ / ✅ em cima dos vídeos no Explorer?\n\n"
        "• O Windows vai pedir permissão de administrador (só desta vez).\n"
        "• Depois o Explorer precisa reiniciar (as janelas de pasta fecham e reabrem)."
    ):
        return
    overlay.register_com()
    if not overlay.run_elevated(shell_menu.argv_for("icones-admin", "instalar")):
        msgbox("Os ícones não foram instalados (permissão de administrador negada).\n\n"
               "As Tags e a marcação automática continuam funcionando.\n"
               "Para tentar de novo: MaratonaVideos.exe icones", MB_ICONWARNING)
        return
    if overlay.overlay_slots_in_use() > 11:
        msgbox("Atenção: há muitos programas com ícones sobrepostos instalados "
               f"({overlay.overlay_slots_in_use()}). O Windows mostra no máximo ~11; "
               "se os ícones da Maratona não aparecerem, é por isso.", MB_ICONWARNING)
    if ask("Ícones instalados! Reiniciar o Explorer agora para eles aparecerem?"):
        overlay.restart_explorer()


# --------------------------------------------------------------------------- #
# Comandos do menu de clique direito
# --------------------------------------------------------------------------- #
def _video_command(name: str, target: Path) -> None:
    root = state.find_root(target)
    with open_folder(root) as folder:
        rel = folder.rel(target)
        if name == "assistir":
            folder.play(rel)
        elif name == "proximo":
            folder.set(rel, DONE)
            nxt = folder.next_after(rel, folder.all_status())
            if nxt:
                folder.play(nxt)
            else:
                msgbox("🎉 Esse era o último! Todos os vídeos foram concluídos.")
        elif name == "ate-aqui":
            until = folder.videos.index(rel) if rel in folder.videos else -1
            for r in folder.videos[: until + 1]:
                if folder.status(r) != DONE:
                    folder.set(r, DONE)
        else:
            folder.set(rel, {"andamento": WATCHING, "concluido": DONE, "pendente": PENDING}[name])


def _folder_command(name: str, target: Path) -> None:
    root = state.find_root(target)
    text = None
    with open_folder(root) as folder:
        if not folder.videos:
            msgbox(f"Nenhum vídeo encontrado em:\n{root}", MB_ICONWARNING)
            return
        if name == "continuar":
            folder.retry_pending()
            target_rel = folder.continue_target(folder.all_status())
            if target_rel:
                folder.play(target_rel)
            else:
                text = "🎉 Parabéns! Você já assistiu todos os vídeos desta pasta."
        elif name == "progresso":
            text = progress_text(folder)
        else:  # sincronizar
            count = folder.sync()
            text = f"🔄 {count} vídeo(s) receberam a tag ⬜.\n\n" + progress_text(folder)
    if text:
        msgbox(text)


def cmd_uninstall() -> None:
    watcher.stop_and_wait()
    shell_menu.unregister_autostart()
    with state.config() as cfg:
        shell_menu.unregister(cfg["owned_registry_values"])
    icons_note = ""
    if overlay.is_installed():
        if overlay.run_elevated(shell_menu.argv_for("icones-admin", "remover")):
            overlay.unregister_com()
            icons_note = "\nÍcones removidos (somem depois de reiniciar o Explorer)."
        else:
            icons_note = "\n⚠ Ícones NÃO removidos (permissão de administrador negada)."
    else:
        overlay.unregister_com()
    install.remove_shortcut()
    msgbox("Menu \"🎬 Maratona\", atalho e vigia removidos." + icons_note +
           "\n\nAs Tags dos vídeos foram mantidas.")
    install.schedule_self_delete()


VIDEO_COMMANDS = {"assistir", "proximo", "andamento", "concluido", "pendente", "ate-aqui"}
FOLDER_COMMANDS = {"continuar", "progresso", "sincronizar"}


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    command = argv[0] if argv else ""

    if command == "vigiar":
        # O vigia usa WinRT de forma assíncrona: precisa do modo multithread do COM.
        pythoncom.CoInitializeEx(pythoncom.COINIT_MULTITHREADED)
        watcher.run()
        return 0

    pythoncom.CoInitialize()
    try:
        if command in ("", "instalar"):
            # Aberto pelo usuário: instala na pasta fixa (se preciso) e reabre de lá.
            if install.install_and_relaunch(argv):
                return 0
            ensure_integration()
            if not command:
                cmd_setup()
        elif command == "icones":
            install_icons(ask_first=False)
        elif command == "icones-admin" and len(argv) > 1:  # processo elevado (UAC)
            overlay.admin_install() if argv[1] == "instalar" else overlay.admin_uninstall()
        elif command in ("desinstalar", "uninstall"):
            cmd_uninstall()
        elif command in VIDEO_COMMANDS and len(argv) > 1:
            _video_command(command, Path(argv[1]))
            watcher.start_background()  # garante o vigia (regrava tags pendentes)
        elif command in FOLDER_COMMANDS and len(argv) > 1:
            _folder_command(command, Path(argv[1]))
            watcher.start_background()
        else:
            msgbox(__doc__.split("\n\n")[1], MB_ICONWARNING)
            return 2
        return 0
    except Exception:  # noqa: BLE001 - app sem console: mostra o erro numa caixa
        msgbox("Ocorreu um erro:\n\n" + traceback.format_exc(limit=3), MB_ICONERROR)
        return 1

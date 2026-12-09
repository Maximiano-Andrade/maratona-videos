"""
watcher.py — Vigia invisível que marca ⏳ quando um vídeo começa e ✅ quando acaba.

Como funciona: players modernos do Windows (Media Player, Filmes e TV, VLC 3.0.12+,
navegadores...) publicam o que estão tocando nos "controles de mídia do sistema"
(o mesmo painel que aparece ao apertar as teclas de volume). O vigia lê a cada 2 s:
título, posição e duração. Funciona também quando você abre o vídeo com duplo clique.

  • título = nome do arquivo de um vídeo de uma pasta cadastrada  -> identifica o vídeo
  • começou a tocar                                               -> ⬜ vira ⏳
  • chegou a 95% ou faltam menos de 20 s                         -> ✅ Concluído

Ele inicia junto com o Windows (chave Run do usuário) e roda um único processo
(mutex). Também regrava as Tags que ficaram pendentes porque o player estava com
o arquivo aberto.
"""

from __future__ import annotations

import asyncio
import subprocess
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

import pywintypes
import win32api
import win32event
import win32file
import winerror

from . import shell_menu, state, tags
from .core import open_folder
from .library import scan_videos
from .tags import DONE

MUTEX_NAME = "Local\\MaratonaVideos.Vigia"
STOP_EVENT_NAME = "Local\\MaratonaVideos.Vigia.Parar"

POLL_SECONDS = 2.0
END_RATIO = 0.95         # 95% assistido = concluído
END_MARGIN_SECONDS = 20  # ...ou faltando menos de 20 s (créditos/encerramento)
INDEX_REFRESH_SECONDS = 30
RENOTIFY_SECONDS = (1.5, 5.0)  # repete o aviso ao Explorer depois de gravar a tag

PLAYING = 4  # GlobalSystemMediaTransportControlsSessionPlaybackStatus.PLAYING


# --------------------------------------------------------------------------- #
# Controle do processo
# --------------------------------------------------------------------------- #
def is_running() -> bool:
    try:
        handle = win32event.OpenMutex(win32event.SYNCHRONIZE, False, MUTEX_NAME)
    except pywintypes.error:
        return False
    win32api.CloseHandle(handle)
    return True


def start_background() -> None:
    """Inicia o vigia (se ainda não estiver rodando), desligado deste processo."""
    if is_running():
        return
    DETACHED_PROCESS, CREATE_NEW_PROCESS_GROUP = 0x00000008, 0x00000200
    subprocess.Popen(shell_menu.argv_for("vigiar"), close_fds=True,
                     creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP)


def stop() -> None:
    try:
        event = win32event.OpenEvent(win32event.EVENT_MODIFY_STATE, False, STOP_EVENT_NAME)
    except pywintypes.error:
        return
    win32event.SetEvent(event)
    win32api.CloseHandle(event)


def stop_and_wait(timeout: float = 10.0) -> None:
    """Pede para o vigia parar e espera ele sair (ele confere o pedido a cada 2 s)."""
    stop()
    deadline = time.monotonic() + timeout
    while is_running() and time.monotonic() < deadline:
        time.sleep(0.2)


def restart() -> None:
    """Reinicia o vigia a partir do .exe atual (ex.: depois de instalar/atualizar)."""
    stop_and_wait()
    start_background()


def _log(message: str) -> None:
    try:
        log = state.app_dir() / "vigia.log"
        if log.exists() and log.stat().st_size > 512_000:
            log.unlink()
        with open(log, "a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {message}\n")
    except OSError:
        pass


# --------------------------------------------------------------------------- #
# Índice: nome do arquivo -> vídeo
# --------------------------------------------------------------------------- #
def _is_open_elsewhere(path: Path) -> bool:
    """True se outro programa (o player) está com o arquivo aberto."""
    try:
        handle = win32file.CreateFile(str(path), win32file.GENERIC_READ, 0, None,
                                      win32file.OPEN_EXISTING, 0, None)
    except pywintypes.error as exc:
        return exc.winerror == winerror.ERROR_SHARING_VIOLATION
    handle.Close()
    return False


class VideoIndex:
    def __init__(self):
        self.by_title: dict[str, list[tuple[Path, str]]] = {}
        self.all: list[tuple[Path, str]] = []
        self.loaded_at = 0.0

    def refresh_if_needed(self) -> None:
        if time.monotonic() - self.loaded_at < INDEX_REFRESH_SECONDS:
            return
        self.loaded_at = time.monotonic()
        by_title, everything = {}, []
        for root in state.list_roots():
            if not root.is_dir():
                continue
            for rel in scan_videos(root, include_subfolders=True):
                item = (root, rel)
                everything.append(item)
                by_title.setdefault(Path(rel).stem.casefold(), []).append(item)
        self.by_title, self.all = by_title, everything

    def resolve(self, title: str) -> tuple[Path, str] | None:
        title = (title or "").strip().casefold()
        candidates = self.by_title.get(title, [])
        if len(candidates) == 1:
            return candidates[0]
        # Nome repetido em pastas diferentes (ex.: "Aula 1" em cada módulo), ou o
        # player mostra outro título: descobre qual vídeo está aberto no player.
        pool = candidates or self.all
        opened = [c for c in pool if _is_open_elsewhere(c[0] / c[1])]
        return opened[0] if len(opened) == 1 else None


# --------------------------------------------------------------------------- #
# Laço principal
# --------------------------------------------------------------------------- #
class Tracker:
    def __init__(self, video):
        self.video = video          # (root, rel) ou None se não é um vídeo nosso
        self.started = False
        self.finished = False


def _mark(video, finished: bool) -> None:
    root, rel = video
    with open_folder(root) as folder:
        if rel not in folder.videos:
            return
        if finished:
            if folder.status(rel) != DONE:
                folder.set(rel, DONE)
                _log(f"✅ concluído: {rel}")
        else:
            folder.mark_started(rel)
            _log(f"⏳ começou: {rel}")


def _retry_pending_tags() -> list[Path]:
    """Grava as tags que estavam pendentes porque o player estava com o vídeo aberto.

    Roda a cada 2 s: o Explorer NÃO redesenha um arquivo travado pelo player (testado:
    nenhum tipo de aviso funciona), então o ícone só pode mudar quando o player soltar
    o arquivo. Quanto antes percebermos isso, antes o ícone aparece sozinho.
    """
    written = []
    for root in state.list_roots():
        pending = state.pending_tags(root)
        # Só abre (com trava) a pasta se algum vídeo pendente já foi liberado pelo player.
        if not pending or all(_is_open_elsewhere(root / rel) for rel in pending):
            continue
        with open_folder(root) as folder:
            written += [root / rel for rel in folder.retry_pending()]
    return written


async def _loop(stop_event) -> None:
    from winrt.windows.media.control import (
        GlobalSystemMediaTransportControlsSessionManager as Manager,
    )

    manager = await Manager.request_async()
    index = VideoIndex()
    trackers: dict[tuple[str, str], Tracker] = {}
    renotify: list[tuple[float, Path]] = []  # (quando, arquivo)

    while win32event.WaitForSingleObject(stop_event, 0) != win32event.WAIT_OBJECT_0:
        try:
            index.refresh_if_needed()
            alive = set()
            for session in manager.get_sessions():
                props = await session.try_get_media_properties_async()
                title = props.title if props else ""
                key = (session.source_app_user_model_id, title)
                alive.add(key)

                tracker = trackers.get(key)
                if tracker is None:
                    tracker = trackers[key] = Tracker(index.resolve(title))
                if not tracker.video:
                    continue

                status = session.get_playback_info().playback_status
                timeline = session.get_timeline_properties()
                end = timeline.end_time.total_seconds()
                pos = timeline.position.total_seconds()
                if status == PLAYING:
                    # A posição só é atualizada de tempos em tempos: estima o "agora".
                    pos += (datetime.now(timezone.utc) - timeline.last_updated_time).total_seconds()
                pos = min(pos, end)

                if status == PLAYING and not tracker.started:
                    tracker.started = True
                    _mark(tracker.video, finished=False)
                if end > 0 and not tracker.finished and pos > 0 and (
                    pos >= end * END_RATIO or end - pos <= END_MARGIN_SECONDS
                ):
                    tracker.finished = True
                    _mark(tracker.video, finished=True)

            # Esquece sessões fechadas (reabrir o vídeo depois começa do zero).
            for key in set(trackers) - alive:
                del trackers[key]

            now = time.monotonic()
            for path in _retry_pending_tags():
                _log(f"🏷 tag gravada (player liberou o arquivo): {path.name}")
                renotify += [(now + delay, path) for delay in RENOTIFY_SECONDS]
            # O Explorer às vezes ainda está relendo o arquivo no 1º aviso: avisa de novo.
            for item in [r for r in renotify if r[0] <= now]:
                renotify.remove(item)
                tags.notify_changed(item[1])
        except Exception:  # noqa: BLE001 - o vigia nunca deve morrer por um erro pontual
            _log(traceback.format_exc(limit=4))
        await asyncio.sleep(POLL_SECONDS)


def run() -> None:
    """Ponto de entrada do comando `vigiar` (processo invisível)."""
    mutex = win32event.CreateMutex(None, False, MUTEX_NAME)
    if win32api.GetLastError() == winerror.ERROR_ALREADY_EXISTS:
        return  # já existe um vigia rodando
    stop_event = win32event.CreateEvent(None, True, False, STOP_EVENT_NAME)
    _log("vigia iniciado")
    try:
        asyncio.run(_loop(stop_event))
    finally:
        _log("vigia encerrado")
        win32api.CloseHandle(mutex)

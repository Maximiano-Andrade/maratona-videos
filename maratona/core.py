"""
core.py — Lógica de status de uma pasta (curso/série), usada tanto pelos
comandos do menu do Explorer (cli.py) quanto pelo vigia em segundo plano (watcher.py).
"""

from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path

from . import state, tags
from .library import display_name, scan_videos
from .tags import DONE, PENDING, WATCHING


class Folder:
    """Uma pasta-raiz com seus vídeos em ordem natural."""

    def __init__(self, root: Path, data: dict):
        self.root = root
        self.data = data
        self.videos = scan_videos(root, include_subfolders=True)
        self.changed = False              # algum status mudou (redesenhar ícones)
        self.touched: set[str] = set()    # vídeos cujo status mudou
        self.locked: list[str] = []       # tags que não puderam ser gravadas agora
        self.unsupported: list[str] = []  # formatos sem suporte a Tags

    def rel(self, path: Path) -> str:
        return path.resolve().relative_to(self.root).as_posix()

    # ----- leitura -----
    def status(self, rel: str) -> str:
        """Tag do arquivo (inclui edições manuais no Explorer); se não houver, o JSON."""
        if rel not in self.data["pending_tags"]:
            from_tag = tags.read_status(self.root / rel)
            if from_tag:
                return from_tag
        return self.data["videos"].get(rel, PENDING)

    def all_status(self) -> dict[str, str]:
        return {rel: self.status(rel) for rel in self.videos}

    # ----- escrita -----
    def set(self, rel: str, status: str) -> None:
        self.data["videos"][rel] = status
        self.changed = True
        self.touched.add(rel)
        self._apply_tag(rel, status)

    def _apply_tag(self, rel: str, status: str) -> bool:
        """Grava a tag. True se conseguiu; se o arquivo estiver travado, fica pendente."""
        pending = self.data["pending_tags"]
        try:
            tags.write_status(self.root / rel, status)
            if rel in pending:
                pending.remove(rel)
            return True
        except tags.TagLocked:
            # Arquivo aberto no player: o vigia grava assim que ele for fechado.
            if rel not in pending:
                pending.append(rel)
            self.locked.append(rel)
        except tags.TagUnsupported:
            # Ex.: .mkv/.avi — o status fica só no JSON (e no ícone sobreposto).
            if rel in pending:
                pending.remove(rel)
            self.unsupported.append(rel)
        return False

    def retry_pending(self) -> list[str]:
        """Tenta de novo as tags pendentes. Retorna os vídeos gravados agora."""
        written = []
        for rel in list(self.data["pending_tags"]):
            if rel not in self.videos:
                self.data["pending_tags"].remove(rel)  # arquivo apagado/renomeado
            elif self._apply_tag(rel, self.data["videos"].get(rel, PENDING)):
                written.append(rel)
        return written

    def sync(self) -> int:
        """Grava ⬜ nos vídeos ainda sem tag de status. Retorna quantos foram marcados."""
        self.retry_pending()
        self.changed = True
        count = 0
        for rel in self.videos:
            if rel in self.data["pending_tags"] or rel in self.unsupported:
                continue
            if tags.read_status(self.root / rel) is None:
                self._apply_tag(rel, self.data["videos"].get(rel, PENDING))
                count += rel not in self.unsupported
        return count

    def mark_started(self, rel: str) -> None:
        """Começou a assistir: ⬜ vira ⏳ (um vídeo ✅ continua ✅)."""
        if self.status(rel) == PENDING:
            self.set(rel, WATCHING)
        self.data["last_played"] = rel

    # ----- maratona -----
    def continue_target(self, statuses: dict[str, str]) -> str | None:
        last = self.data.get("last_played")
        if last in statuses and statuses[last] == WATCHING:
            return last
        for wanted in (WATCHING, PENDING):
            for rel in self.videos:
                if statuses[rel] == wanted:
                    return rel
        return None

    def next_after(self, rel: str, statuses: dict[str, str]) -> str | None:
        i = self.videos.index(rel) if rel in self.videos else -1
        for candidate in self.videos[i + 1:] + self.videos[: max(i, 0)]:
            if statuses[candidate] != DONE:
                return candidate
        return None

    def play(self, rel: str) -> None:
        self.mark_started(rel)  # grava ANTES de abrir: depois o player trava o arquivo
        os.startfile(str(self.root / rel))  # player padrão do Windows

    # ----- ícones sobrepostos -----
    def write_overlay(self) -> None:
        statuses = self.all_status()
        entries = {str(self.root / rel).replace("/", "\\"): s for rel, s in statuses.items()}
        state.write_overlay(self.root, entries)


@contextmanager
def open_folder(root: Path):
    """Abre o estado da pasta (com trava) e, ao sair, atualiza os ícones se algo mudou."""
    with state.folder_state(root) as data:
        folder = Folder(root, data)
        yield folder
        if folder.changed or not state.overlay_exists(root):
            folder.write_overlay()
    # Pede ao Explorer para redesenhar os vídeos alterados (ícone novo na hora).
    for rel in folder.touched:
        tags.notify_changed(root / rel)


def progress_text(folder: Folder) -> str:
    statuses = folder.all_status()
    total = len(statuses)
    done = sum(s == DONE for s in statuses.values())
    watching = sum(s == WATCHING for s in statuses.values())
    pct = round(done * 100 / total) if total else 0
    bar = "█" * round(pct / 5) + "░" * (20 - round(pct / 5))
    lines = [
        f"📁 {folder.root.name}",
        "",
        f"{done} / {total} vídeos concluídos - {pct}%",
        bar,
        "",
        f"✅ Concluídos: {done}     ⏳ Em andamento: {watching}     ⬜ Não assistidos: {total - done - watching}",
    ]
    target = folder.continue_target(statuses) if total else None
    if target:
        lines += ["", f"▶ Próximo: {display_name(target)}"]
    elif total:
        lines += ["", "🎉 Maratona concluída!"]
    return "\n".join(lines)

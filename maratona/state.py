"""
state.py — Dados que não cabem nas Tags dos vídeos, guardados em
%APPDATA%\\MaratonaVideos (nada é criado dentro da pasta dos vídeos):

  config.json               pastas cadastradas e o que foi registrado no Windows
  progresso\\<id>.json      por pasta: último vídeo aberto, cópia dos status
                            (para formatos sem suporte a Tags) e tags pendentes
                            (vídeos que estavam abertos no player na hora de marcar)

Como cada clique no menu do Explorer abre um processo novo (e selecionar 10
vídeos abre 10 processos ao mesmo tempo), toda leitura+escrita é protegida
por uma trava de arquivo.
"""

from __future__ import annotations

import hashlib
import json
import msvcrt
import os
import time
from contextlib import contextmanager
from pathlib import Path

from .tags import PENDING, STATUSES

APP_NAME = "MaratonaVideos"
OLD_LOCAL_FILE = ".maratona_progresso.json"  # versão anterior salvava dentro da pasta


def app_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home())
    path = Path(base) / APP_NAME
    (path / "progresso").mkdir(parents=True, exist_ok=True)
    return path


# --------------------------------------------------------------------------- #
# Arquivos JSON + trava
# --------------------------------------------------------------------------- #
@contextmanager
def file_lock(lock_path: Path, timeout: float = 60.0):
    """Trava exclusiva entre processos (espera até `timeout` segundos)."""
    handle = open(lock_path, "a+b")
    deadline = time.monotonic() + timeout
    try:
        while True:
            try:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except OSError:
                if time.monotonic() > deadline:
                    raise TimeoutError("Outro processo da Maratona está ocupado.")
                time.sleep(0.05)
        yield
    finally:
        try:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
        handle.close()


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_json(path: Path, data: dict) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


# --------------------------------------------------------------------------- #
# Configuração global
# --------------------------------------------------------------------------- #
@contextmanager
def config():
    """Uso: `with config() as cfg: cfg["roots"].append(...)` — salva ao sair."""
    folder = app_dir()
    with file_lock(folder / "config.lock"):
        path = folder / "config.json"
        data = _read_json(path)
        data.setdefault("roots", [])
        data.setdefault("owned_registry_values", [])
        yield data
        _write_json(path, data)


def find_root(path: Path, register: bool = True) -> Path:
    """Pasta-raiz (curso/série) cadastrada que contém `path`.
    Se não houver nenhuma, usa a própria pasta (ou a pasta do arquivo) e cadastra."""
    path = path.resolve()
    with config() as cfg:
        best = None
        for root in cfg["roots"]:
            r = Path(root)
            if (path == r or r in path.parents) and (best is None or len(str(r)) > len(str(best))):
                best = r
        if best is None:
            best = path if path.is_dir() else path.parent
            if register:
                cfg["roots"].append(str(best))
        return best


def register_root(root: Path) -> None:
    with config() as cfg:
        if str(root) not in cfg["roots"]:
            cfg["roots"].append(str(root))


# --------------------------------------------------------------------------- #
# Estado de uma pasta
# --------------------------------------------------------------------------- #
def _state_paths(root: Path) -> tuple[Path, Path]:
    digest = hashlib.sha1(str(root).casefold().encode("utf-8")).hexdigest()[:16]
    folder = app_dir() / "progresso"
    return folder / f"{digest}.json", folder / f"{digest}.lock"


@contextmanager
def folder_state(root: Path):
    """Estado da pasta, travado durante o bloco `with` e salvo ao sair.

    Formato: {"root": ..., "last_played": rel|None,
              "videos": {rel: status}, "pending_tags": [rel, ...]}
    """
    path, lock = _state_paths(root)
    with file_lock(lock):
        data = _read_json(path)
        migrated = False
        if not data:
            data, migrated = _migrate_old_file(root), True
        data["root"] = str(root)
        data.setdefault("last_played", None)
        data.setdefault("videos", {})
        data.setdefault("pending_tags", [])
        yield data
        _write_json(path, data)
        if migrated:
            # O progresso agora fica no AppData: remove o arquivo antigo da pasta.
            try:
                old = root / OLD_LOCAL_FILE
                if old.exists():
                    os.chmod(old, 0o666)
                    old.unlink()
            except OSError:
                pass


def list_roots() -> list[Path]:
    """Pastas cadastradas (leitura sem trava; usada pelo vigia)."""
    return [Path(r) for r in _read_json(app_dir() / "config.json").get("roots", [])]


def pending_tags(root: Path) -> list[str]:
    """Vídeos com tag pendente (leitura rápida, sem trava)."""
    return list(_read_json(_state_paths(root)[0]).get("pending_tags") or [])


# --------------------------------------------------------------------------- #
# Índice dos ícones sobrepostos (lido pela DLL dentro do Explorer)
# --------------------------------------------------------------------------- #
OVERLAY_CODE = {"watching": "W", "done": "D"}  # ⬜ não tem ícone


def overlay_dir() -> Path:
    path = app_dir() / "overlay"
    path.mkdir(exist_ok=True)
    return path


def _overlay_path(root: Path) -> Path:
    return overlay_dir() / (_state_paths(root)[0].stem + ".txt")


def overlay_exists(root: Path) -> bool:
    return _overlay_path(root).exists()


def write_overlay(root: Path, entries: dict[str, str]) -> None:
    """Uma linha por vídeo: 'W<TAB>caminho completo' (⏳) ou 'D<TAB>caminho' (✅)."""
    lines = [f"{OVERLAY_CODE[s]}\t{p}" for p, s in entries.items() if s in OVERLAY_CODE]
    path = _overlay_path(root)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _migrate_old_file(root: Path) -> dict:
    """Importa o progresso salvo pela versão anterior (com janela)."""
    old = _read_json(root / OLD_LOCAL_FILE)
    videos = {}
    for rel, entry in (old.get("videos") or {}).items():
        status = entry.get("status") if isinstance(entry, dict) else entry
        if status in STATUSES and status != PENDING:
            videos[rel] = status
    return {"last_played": old.get("last_played"), "videos": videos, "pending_tags": list(videos)}

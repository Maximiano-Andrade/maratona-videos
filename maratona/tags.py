"""
tags.py — Lê e grava o status do vídeo na propriedade "Marcas/Tags" do Windows
(System.Keywords), a mesma que aparece no Explorer na coluna "Marcas" e no
painel de Detalhes.

Só os status do app são alterados: outras tags que você tenha colocado no
arquivo são preservadas. A data de modificação do arquivo também é mantida.
"""

from __future__ import annotations

import ctypes
import os
from pathlib import Path

import pythoncom
import pywintypes
from win32com.propsys import propsys, pscon
from win32com.shell import shellcon

PENDING = "pending"    # ⬜ Não assistido
WATCHING = "watching"  # ⏳ Em andamento
DONE = "done"          # ✅ Concluído
STATUSES = (PENDING, WATCHING, DONE)

TAG_TEXT = {
    PENDING: "⬜ Não assistido",
    WATCHING: "⏳ Em andamento",
    DONE: "✅ Concluído",
}

# Aceita também variações digitadas à mão no Explorer (sem emoji, sem acento...).
_ALIASES = {
    "não assistido": PENDING, "nao assistido": PENDING,
    "em andamento": WATCHING, "assistindo": WATCHING,
    "concluído": DONE, "concluido": DONE, "assistido": DONE,
}

# Códigos de erro do Windows que significam "arquivo aberto em outro programa".
_LOCKED_HRESULTS = {0x80070020, 0x80070021, 0x80030020, 0x80030021}


class TagLocked(Exception):
    """O arquivo está aberto (ex.: no player) e não pode ser alterado agora."""


class TagUnsupported(Exception):
    """O Windows não suporta Tags neste formato (ex.: .mkv/.avi sem codec pack)."""


def _classify(keyword: str) -> str | None:
    text = keyword.strip().lstrip("⬜⏳✅☑✔ ️").strip().casefold()
    return _ALIASES.get(text)


def _hresult(exc: pywintypes.com_error) -> int:
    return exc.hresult & 0xFFFFFFFF


def read_keywords(path: Path) -> list[str] | None:
    """Tags atuais do arquivo, ou None se não for possível ler."""
    try:
        store = propsys.SHGetPropertyStoreFromParsingName(
            str(path), None, shellcon.GPS_DEFAULT, propsys.IID_IPropertyStore
        )
        value = store.GetValue(pscon.PKEY_Keywords).GetValue()
    except pywintypes.com_error:
        return None
    if value is None:
        return []
    if isinstance(value, str):
        return [value]
    return list(value)


def read_status(path: Path) -> str | None:
    """Status gravado nas Tags do arquivo, ou None se não houver."""
    for keyword in read_keywords(path) or []:
        status = _classify(keyword)
        if status:
            return status
    return None


def write_status(path: Path, status: str) -> None:
    """Grava o status nas Tags do arquivo (mantendo as demais tags e a data de modificação)."""
    current = read_keywords(path) or []
    keywords = [TAG_TEXT[status]] + [k for k in current if not _classify(k)]

    stat = os.stat(path)
    try:
        store = propsys.SHGetPropertyStoreFromParsingName(
            str(path), None, shellcon.GPS_READWRITE, propsys.IID_IPropertyStore
        )
        store.SetValue(
            pscon.PKEY_Keywords,
            propsys.PROPVARIANTType(keywords, pythoncom.VT_VECTOR | pythoncom.VT_LPWSTR),
        )
        store.Commit()
        del store  # libera o arquivo antes de mexer na data
    except pywintypes.com_error as exc:
        if _hresult(exc) in _LOCKED_HRESULTS:
            raise TagLocked(str(path)) from exc
        raise TagUnsupported(str(path)) from exc

    # Mantém a "Data de modificação" original (para não bagunçar ordenação por data).
    try:
        os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns))
    except OSError:
        pass
    notify_changed(path)


def notify_changed(path: Path) -> None:
    """Avisa o Explorer para redesenhar o arquivo (atualiza a coluna Marcas na hora)."""
    SHCNE_UPDATEITEM = 0x00002000
    SHCNF_PATHW = 0x0005
    ctypes.windll.shell32.SHChangeNotify(SHCNE_UPDATEITEM, SHCNF_PATHW, str(path), None)

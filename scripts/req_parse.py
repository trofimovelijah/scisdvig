#!/usr/bin/env python3
"""Общий парсер записей требований docs/requirements (канон: docs/adr/ADR-005-docs-site.md).

Используется валидатором req_lint.py и генератором реестра (main.py, плагин macros).
Только stdlib.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

SKIP_FILES = {"README.md", "template_req.md", "registry.md"}

FAMILIES = {
    "B-REQ": r"\d{2,}",
    "U-REQ": r"\d{2,}",
    "F-REQ": r"\d{2,}",
    "NF-REQ": r"\d{2,}",
    "CON": r"\d{2,3}",
    "TS": r"\d{2,}",
    "REQ-TOKEN": r"\d{2}",
}
FAMILY_ORDER = ["B-REQ", "U-REQ", "F-REQ", "NF-REQ", "CON", "TS", "REQ-TOKEN"]
STATUSES = {"draft", "accepted", "deferred", "retired"}
SCOPES = {"MVP", "later", "unassigned"}

# Каноничный порядок ###-секций (ADR-005, template_req.md).
SECTIONS = [
    "Формулировка",
    "Сценарии использования",
    "Критерии приёмки",
    "Проверка",
    "Активности",
    "Состояния",
    "Связанные материалы",
    "Примечания",
]
REQUIRED = {"B-REQ": ["Формулировка"]}
REQUIRED_DEFAULT = ["Формулировка", "Критерии приёмки", "Проверка"]

# Известный долг: записи, которые владелец проекта заполнит позже.
# Нарушения в них понижаются до предупреждений. Удалять ID по мере заполнения.
BASELINE_IDS = {"CON-01", "CON-02", "CON-03", "CON-04", "CON-05"}

RECORD_RE = re.compile(r"^##\s+([A-Z]+(?:-[A-Z]+)*)-(\d+)\.\s*(.*)$")
H3_RE = re.compile(r"^###\s+(.+?)\s*$")
FENCE_RE = re.compile(r"^\s*(```|~~~)")
ID_RE = re.compile(r"\b([A-Z]+(?:-[A-Z]+)*-\d{2,3})\b")
ADR_PATH_RE = re.compile(r"docs/adr/(ADR-\d{3})[\w-]*\.md")


@dataclass
class Record:
    path: Path
    line: int
    family: str
    number: str
    title: str
    body: list[tuple[int, str]] = field(default_factory=list)

    @property
    def rid(self) -> str:
        return f"{self.family}-{self.number}"

    @property
    def sort_key(self) -> tuple[int, int]:
        try:
            fam = FAMILY_ORDER.index(self.family)
        except ValueError:
            fam = len(FAMILY_ORDER)
        return (fam, int(self.number))


def parse_file(path: Path) -> list[Record]:
    records: list[Record] = []
    current: Record | None = None
    in_fence = False
    for no, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if FENCE_RE.match(raw):
            in_fence = not in_fence
        m = None if in_fence else RECORD_RE.match(raw)
        if m:
            current = Record(path, no, m.group(1), m.group(2), m.group(3).strip())
            records.append(current)
        elif current is not None:
            current.body.append((no, raw))
    return records


def iter_records(directory: Path) -> list[Record]:
    records: list[Record] = []
    for path in sorted(p for p in directory.glob("*.md") if p.name not in SKIP_FILES):
        records.extend(parse_file(path))
    return records


def metadata_value(rec: Record, key: str) -> tuple[int, str | None]:
    """Значение метаданных до первой ###-секции; нормализация: пробелы, `, завершающая точка."""
    lines = []
    for no, raw in rec.body:
        if H3_RE.match(raw):
            break
        lines.append((no, raw))
    for i, (no, raw) in enumerate(lines):
        m = re.match(rf"^{re.escape(key)}:\s*(.*)$", raw)
        if not m:
            continue
        value = m.group(1).strip()
        if not value:  # устаревшая форма: значение списком на следующей строке
            for _, nxt in lines[i + 1:]:
                if nxt.strip():
                    value = nxt.strip().lstrip("-").strip()
                    break
        return no, value.strip("`. ").strip("`").strip()
    return rec.line, None


def sections(rec: Record) -> list[tuple[int, str]]:
    result = []
    in_fence = False
    for no, raw in rec.body:
        if FENCE_RE.match(raw):
            in_fence = not in_fence
        if not in_fence:
            m = H3_RE.match(raw)
            if m:
                result.append((no, m.group(1)))
    return result


def section_text(rec: Record, name: str) -> str:
    """Текст секции ### <name> до следующей ###-секции или конца записи."""
    found = sections(rec)
    if name not in [n for _, n in found]:
        return ""
    start_line = next(no for no, n in found if n == name)
    later = [no for no, _ in found if no > start_line]
    end_line = min(later) if later else None
    lines = [raw for no, raw in rec.body if no > start_line and (end_line is None or no < end_line)]
    return "\n".join(lines)


def record_refs(rec: Record) -> tuple[list[str], list[str]]:
    """Ссылки записи: (ID требований, ID ADR) из секции «Связанные материалы», без самоссылок."""
    text = section_text(rec, "Связанные материалы")
    req_ids: list[str] = []
    for rid in ID_RE.findall(text):
        if rid.startswith("ADR-"):
            continue  # ADR учитываются отдельно
        if rid != rec.rid and rid not in req_ids:
            req_ids.append(rid)
    adr_ids: list[str] = []
    for m in ADR_PATH_RE.findall(text) + re.findall(r"\b(ADR-\d{3})\b", text):
        if m not in adr_ids:
            adr_ids.append(m)
    return req_ids, adr_ids


def record_anchor(rec: Record) -> str:
    """Якорь заголовка записи на странице сайта (slugify Unicode, как в Python-Markdown/MkDocs)."""
    value = re.sub(r"[^\w\- ]", "", f"{rec.rid}. {rec.title}".lower())
    return "-".join(value.split())

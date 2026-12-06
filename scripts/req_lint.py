#!/usr/bin/env python3
"""Проверка структуры записей в docs/requirements (канон: docs/adr/ADR-005-docs-site.md).

Использование: python scripts/req_lint.py docs/requirements/
Код возврата: 0 - ошибок нет (предупреждения допустимы), 1 - есть ошибки.
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

SKIP_FILES = {"README.md", "template_req.md"}

FAMILIES = {
    "B-REQ": r"\d{2,}",
    "U-REQ": r"\d{2,}",
    "F-REQ": r"\d{2,}",
    "NF-REQ": r"\d{2,}",
    "CON": r"\d{2,3}",
    "TS": r"\d{2,}",
    "REQ-TOKEN": r"\d{2}",
}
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


@dataclass
class Report:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def add(self, rec: Record, line: int, msg: str, hard: bool = True) -> None:
        text = f"{rec.path}:{line} — {rec.rid}: {msg}"
        if hard and rec.rid not in BASELINE_IDS:
            self.errors.append(text)
        else:
            self.warnings.append(text)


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


def check_record(rec: Record, report: Report) -> None:
    if rec.family not in FAMILIES:
        report.add(rec, rec.line, f"неизвестное семейство ID «{rec.family}»")
        return
    if not re.fullmatch(FAMILIES[rec.family], rec.number):
        report.add(rec, rec.line, f"номер «{rec.number}» не соответствует формату семейства {rec.family}")

    line, status = metadata_value(rec, "Статус")
    if status is None:
        report.add(rec, rec.line, "нет строки «Статус:»")
    elif status not in STATUSES:
        report.add(rec, line, f"недопустимый статус «{status}» (допустимо: {', '.join(sorted(STATUSES))})")

    line, scope = metadata_value(rec, "Область поставки")
    if scope is None:
        report.add(rec, rec.line, "нет строки «Область поставки:»")
    elif scope not in SCOPES:
        report.add(rec, line, f"недопустимая область поставки «{scope}» (допустимо: {', '.join(sorted(SCOPES))})")

    found = sections(rec)
    names = [n for _, n in found]
    for no, name in found:
        if name not in SECTIONS:
            report.add(rec, no, f"неизвестная секция «{name}» (опечатка? допустимо: {', '.join(SECTIONS)})")
    for name in sorted({n for n in names if names.count(n) > 1}):
        report.add(rec, rec.line, f"секция «{name}» повторяется")

    # Полнота и порядок обязательны для accepted; для остальных статусов - предупреждения.
    hard = status == "accepted"
    for name in REQUIRED.get(rec.family, REQUIRED_DEFAULT):
        if name not in names:
            report.add(rec, rec.line, f"нет обязательной секции «{name}»", hard=hard)
    known = [n for n in names if n in SECTIONS]
    order = [SECTIONS.index(n) for n in known]
    if order != sorted(order):
        report.add(rec, rec.line, "нарушен порядок секций (канон: " + " → ".join(SECTIONS) + ")", hard=hard)


def lint(directory: Path) -> Report:
    report = Report()
    seen: dict[str, Record] = {}
    files = sorted(p for p in directory.glob("*.md") if p.name not in SKIP_FILES)
    for path in files:
        for rec in parse_file(path):
            if rec.rid in seen:
                first = seen[rec.rid]
                report.add(rec, rec.line, f"дубликат ID (первое вхождение: {first.path}:{first.line})")
            else:
                seen[rec.rid] = rec
            check_record(rec, report)
    if not seen:
        report.errors.append(f"{directory}: не найдено ни одной записи требования")
    return report


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("Использование: req_lint.py <каталог требований>", file=sys.stderr)
        return 2
    directory = Path(argv[1])
    if not directory.is_dir():
        print(f"Каталог не найден: {directory}", file=sys.stderr)
        return 2
    report = lint(directory)
    for w in report.warnings:
        print(f"WARNING {w}")
    for e in report.errors:
        print(f"ERROR   {e}")
    print(f"req_lint: ошибок {len(report.errors)}, предупреждений {len(report.warnings)}")
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

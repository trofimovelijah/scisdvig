#!/usr/bin/env python3
"""Проверка структуры записей в docs/requirements (канон: docs/adr/ADR-005-docs-site.md).

Использование: python scripts/req_lint.py docs/requirements/
Код возврата: 0 - ошибок нет (предупреждения допустимы), 1 - есть ошибки.
Логика парсинга — scripts/req_parse.py (общая с генератором реестра).
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from req_parse import (  # noqa: E402
    BASELINE_IDS,
    FAMILIES,
    REQUIRED,
    REQUIRED_DEFAULT,
    SCOPES,
    SECTIONS,
    STATUSES,
    Record,
    metadata_value,
    parse_file,
    sections,
    SKIP_FILES,
)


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

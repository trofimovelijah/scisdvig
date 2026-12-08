"""Макросы сайта документации (плагин mkdocs-macros, module_name: main).

Генерирует реестр требований из docs/requirements/*.md при сборке сайта.
Единственный источник истины — файлы требований; реестр не ведётся вручную.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))

from req_parse import (  # noqa: E402
    FAMILY_ORDER,
    Record,
    iter_records,
    metadata_value,
    record_anchor,
    record_refs,
)

FAMILY_TITLES = {
    "B-REQ": "Бизнес-требования (B-REQ)",
    "U-REQ": "Пользовательские требования (U-REQ)",
    "F-REQ": "Функциональные требования (F-REQ)",
    "NF-REQ": "Нефункциональные требования (NF-REQ)",
    "CON": "Технические ограничения (CON)",
    "TS": "Технические истории (TS)",
    "REQ-TOKEN": "Учёт токенов LLM (REQ-TOKEN)",
}
STATUS_ORDER = ["accepted", "draft", "deferred", "retired"]
SCOPE_ORDER = ["MVP", "later", "unassigned"]


def _load(docs_dir: Path) -> list[Record]:
    return sorted(iter_records(docs_dir / "requirements"), key=lambda r: r.sort_key)


def _meta(rec: Record, key: str, default: str = "?") -> str:
    _, value = metadata_value(rec, key)
    return value or default


def summary_markdown(records: list[Record]) -> str:
    """Сводка: количество записей по статусам и областям поставки."""
    counts: dict[tuple[str, str], int] = {}
    for rec in records:
        key = (_meta(rec, "Статус", "—"), _meta(rec, "Область поставки", "—"))
        counts[key] = counts.get(key, 0) + 1
    header = "| Область \\ Статус | " + " | ".join(STATUS_ORDER) + " | Всего |"
    sep = "|" + "---|" * (len(STATUS_ORDER) + 2)
    lines = [header, sep]
    for scope in SCOPE_ORDER:
        row = [str(counts.get((st, scope), 0)) for st in STATUS_ORDER]
        lines.append(f"| {scope} | " + " | ".join(row) + f" | {sum(map(int, row))} |")
    total = [sum(counts.get((st, sc), 0) for sc in SCOPE_ORDER) for st in STATUS_ORDER]
    lines.append("| Всего | " + " | ".join(map(str, total)) + f" | {sum(total)} |")
    return "\n".join(lines)


def registry_markdown(records: list[Record]) -> str:
    """Реестр: таблицы по семействам с ID, названием, статусом, областью и связями."""
    by_id = {rec.rid: rec for rec in records}
    parts = []
    for family in FAMILY_ORDER:
        group = [r for r in records if r.family == family]
        if not group:
            continue
        lines = [f"## {FAMILY_TITLES.get(family, family)}", ""]
        lines.append("| ID | Название | Статус | Область поставки | Связанные записи |")
        lines.append("|---|---|---|---|---|")
        for rec in group:
            link = f"[{rec.rid}]({rec.path.name}#{record_anchor(rec)})"
            status = _meta(rec, "Статус", "—")
            scope = _meta(rec, "Область поставки", "—")
            refs, adrs = record_refs(rec)
            ref_links = []
            for rid in refs:
                if rid in by_id:
                    t = by_id[rid]
                    ref_links.append(f"[{rid}]({t.path.name}#{record_anchor(t)})")
                else:
                    ref_links.append(f"`{rid}`")
            ref_links += [f"`{a}`" for a in adrs]
            refs_cell = ", ".join(ref_links) if ref_links else "—"
            title = rec.title.replace("|", "\\|")
            lines.append(f"| {link} | {title} | `{status}` | `{scope}` | {refs_cell} |")
        parts.append("\n".join(lines))
    return "\n\n".join(parts)


def define_env(env):
    """Точка входа плагина mkdocs-macros."""
    docs_dir = Path(env.conf["docs_dir"])
    records = _load(docs_dir)
    env.macro(lambda: summary_markdown(records), "req_summary")
    env.macro(lambda: registry_markdown(records), "req_registry")

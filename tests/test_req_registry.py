import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import main as registry  # noqa: E402
import req_parse  # noqa: E402

REC_A = """## F-REQ-08. Приёмка глоссария

Статус: `accepted`
Область поставки: `MVP`

### Формулировка
> Текст.

### Критерии приёмки
- Критерий.

### Проверка
- Тест.

### Связанные материалы
- `F-REQ-07` — формирование.
- `U-REQ-01` — загрузка.
- `docs/adr/ADR-001-local-workflow.md` — границы.
"""

REC_B = """## U-REQ-01. Загрузка документа

Статус: `draft`
Область поставки: `MVP`.

### Формулировка
> Текст.

### Критерии приёмки
- Критерий.

### Проверка
- Тест.
"""

REC_C = """## F-REQ-07. Формирование глоссария

Статус: `deferred`
Область поставки: `later`

### Формулировка
> Текст.

### Критерии приёмки
- Критерий.

### Проверка
- Тест.

### Связанные материалы
- `F-REQ-99` — ещё не существует.
"""


def make_dir(tmp_path: Path) -> Path:
    reqs = tmp_path / "requirements"
    reqs.mkdir()
    (reqs / "functional.md").write_text("# Ф\n\n" + REC_C + "\n" + REC_A, encoding="utf-8")
    (reqs / "user.md").write_text("# U\n\n" + REC_B, encoding="utf-8")
    (reqs / "README.md").write_text("## F-REQ-01. Дубль в readme\n", encoding="utf-8")
    (reqs / "registry.md").write_text("# Реестр\n", encoding="utf-8")
    return tmp_path


def test_iter_records_skips_service_files(tmp_path):
    docs_dir = make_dir(tmp_path)
    records = req_parse.iter_records(docs_dir / "requirements")
    assert sorted(r.rid for r in records) == ["F-REQ-07", "F-REQ-08", "U-REQ-01"]


def test_sort_key_orders_families(tmp_path):
    records = registry._load(make_dir(tmp_path))
    assert [r.rid for r in records] == ["U-REQ-01", "F-REQ-07", "F-REQ-08"]


def test_anchor_is_mkdocs_unicode_slug(tmp_path):
    records = registry._load(make_dir(tmp_path))
    anchor = {r.rid: req_parse.record_anchor(r) for r in records}
    assert anchor["F-REQ-08"] == "f-req-08-приёмка-глоссария"
    assert anchor["U-REQ-01"] == "u-req-01-загрузка-документа"


def test_refs_extracted_from_related_materials(tmp_path):
    records = {r.rid: r for r in registry._load(make_dir(tmp_path))}
    refs, adrs = req_parse.record_refs(records["F-REQ-08"])
    assert refs == ["F-REQ-07", "U-REQ-01"]
    assert adrs == ["ADR-001"]
    refs_c, _ = req_parse.record_refs(records["F-REQ-07"])
    assert refs_c == ["F-REQ-99"]


def test_summary_counts_by_status_and_scope(tmp_path):
    md = registry.summary_markdown(registry._load(make_dir(tmp_path)))
    assert "| Область \\ Статус | accepted | draft | deferred | retired | Всего |" in md
    assert "| MVP | 1 | 1 | 0 | 0 | 2 |" in md
    assert "| later | 0 | 0 | 1 | 0 | 1 |" in md
    assert "| unassigned | 0 | 0 | 0 | 0 | 0 |" in md
    assert "| Всего | 1 | 1 | 1 | 0 | 3 |" in md


def test_registry_tables_and_links(tmp_path):
    md = registry.registry_markdown(registry._load(make_dir(tmp_path)))
    assert "## Функциональные требования (F-REQ)" in md
    assert "## Пользовательские требования (U-REQ)" in md
    assert "[F-REQ-08](functional.md#f-req-08-приёмка-глоссария)" in md
    assert "[U-REQ-01](user.md#u-req-01-загрузка-документа)" in md
    # ссылка на существующую запись кликабельна, на несуществующую - кодом
    row_a = next(l for l in md.splitlines() if l.startswith("| [F-REQ-08]"))
    assert "[F-REQ-07](functional.md#f-req-07-формирование-глоссария)" in row_a
    assert "`ADR-001`" in row_a
    row_c = next(l for l in md.splitlines() if l.startswith("| [F-REQ-07]"))
    assert "`F-REQ-99`" in row_c
    assert "`accepted`" in row_a and "`MVP`" in row_a
    assert "`deferred`" in row_c and "`later`" in row_c


def test_title_with_pipe_is_escaped(tmp_path):
    reqs = tmp_path / "requirements"
    reqs.mkdir()
    (reqs / "functional.md").write_text(
        "## F-REQ-01. Таблицы | пайпы\n\nСтатус: `draft`\nОбласть поставки: `MVP`\n\n### Формулировка\n> Текст.\n",
        encoding="utf-8",
    )
    md = registry.registry_markdown(registry._load(tmp_path))
    assert "Таблицы \\| пайпы" in md

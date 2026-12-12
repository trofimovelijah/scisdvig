import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import req_lint  # noqa: E402

VALID_F = """# Функциональные требования

## F-REQ-01. Валидная запись

Статус: `accepted`
Область поставки: `MVP`

### Формулировка
> Текст.

### Критерии приёмки
- Критерий.

### Проверка
- Тест.

### Связанные материалы
- `F-REQ-02`
"""


def run(tmp_path: Path, files: dict[str, str]):
    for name, text in files.items():
        (tmp_path / name).write_text(text, encoding="utf-8")
    return req_lint.lint(tmp_path)


def test_valid_record_has_no_findings(tmp_path):
    r = run(tmp_path, {"functional.md": VALID_F})
    assert r.errors == [] and r.warnings == []


def test_legacy_scope_with_dot_and_list_is_accepted(tmp_path):
    text = VALID_F.replace("Область поставки: `MVP`", "Область поставки: `MVP`.")
    text2 = VALID_F.replace("Область поставки: `MVP`", "Область поставки:\n- `MVP`.")
    assert run(tmp_path, {"functional.md": text}).errors == []
    assert run(tmp_path, {"functional.md": text2}).errors == []


def test_missing_status_is_error(tmp_path):
    r = run(tmp_path, {"functional.md": VALID_F.replace("Статус: `accepted`\n", "")})
    assert any("нет строки «Статус:»" in e for e in r.errors)


def test_invalid_status_is_error(tmp_path):
    r = run(tmp_path, {"functional.md": VALID_F.replace("accepted", "approved")})
    assert any("недопустимый статус" in e for e in r.errors)


def test_missing_scope_is_error(tmp_path):
    r = run(tmp_path, {"functional.md": VALID_F.replace("Область поставки: `MVP`\n", "")})
    assert any("нет строки «Область поставки:»" in e for e in r.errors)


def test_invalid_scope_is_error(tmp_path):
    r = run(tmp_path, {"functional.md": VALID_F.replace("`MVP`", "`mvp2`")})
    assert any("недопустимая область поставки" in e for e in r.errors)


def test_duplicate_id_is_error(tmp_path):
    r = run(tmp_path, {"functional.md": VALID_F + "\n" + VALID_F.split("\n", 2)[2]})
    assert any("дубликат ID" in e for e in r.errors)


def test_duplicate_id_across_files_is_error(tmp_path):
    r = run(tmp_path, {"functional.md": VALID_F, "other.md": VALID_F})
    assert any("дубликат ID" in e for e in r.errors)


def test_unknown_family_is_error(tmp_path):
    r = run(tmp_path, {"x.md": VALID_F.replace("F-REQ-01", "X-REQ-01")})
    assert any("неизвестное семейство" in e for e in r.errors)


def test_bad_number_format_is_error(tmp_path):
    r = run(tmp_path, {"x.md": VALID_F.replace("F-REQ-01", "REQ-TOKEN-1").replace("F-REQ-02", "TS-01")})
    assert any("не соответствует формату" in e for e in r.errors)


def test_section_typo_is_error(tmp_path):
    r = run(tmp_path, {"functional.md": VALID_F.replace("Критерии приёмки", "Критерии приемки")})
    assert any("неизвестная секция" in e for e in r.errors)


def test_duplicate_section_is_error(tmp_path):
    r = run(tmp_path, {"functional.md": VALID_F + "\n### Проверка\n- Ещё.\n"})
    assert any("повторяется" in e for e in r.errors)


def test_accepted_without_required_section_is_error(tmp_path):
    r = run(tmp_path, {"functional.md": VALID_F.replace("### Проверка\n- Тест.\n", "")})
    assert any("нет обязательной секции «Проверка»" in e for e in r.errors)


def test_draft_without_required_section_is_warning(tmp_path):
    text = VALID_F.replace("accepted", "draft").replace("### Проверка\n- Тест.\n", "")
    r = run(tmp_path, {"functional.md": text})
    assert r.errors == []
    assert any("нет обязательной секции «Проверка»" in w for w in r.warnings)


def test_accepted_wrong_order_is_error(tmp_path):
    text = VALID_F.replace("### Проверка\n- Тест.\n\n", "").replace(
        "### Критерии приёмки", "### Проверка\n- Тест.\n\n### Критерии приёмки")
    r = run(tmp_path, {"functional.md": text})
    assert any("порядок секций" in e for e in r.errors)


def test_business_requires_only_formulation(tmp_path):
    text = """## B-REQ-01. Бизнес

Статус: `draft`
Область поставки: `MVP`.

### Формулировка
> Текст.
"""
    r = run(tmp_path, {"business.md": text.replace("draft", "accepted")})
    assert r.errors == [] and r.warnings == []


def test_optional_sections_activities_and_states_allowed(tmp_path):
    text = VALID_F.replace("### Связанные материалы", "### Активности\n- а\n\n### Состояния\n- с\n\n### Связанные материалы")
    assert run(tmp_path, {"functional.md": text}).errors == []


def test_headings_inside_code_fence_ignored(tmp_path):
    text = VALID_F + "\n```\n## F-REQ-99. Не запись\n### Не секция\n```\n"
    r = run(tmp_path, {"functional.md": text})
    assert r.errors == [] and r.warnings == []


def test_readme_and_template_are_skipped(tmp_path):
    r = run(tmp_path, {"functional.md": VALID_F, "README.md": "## F-REQ-01. Дубль\n", "template_req.md": "## REQ-00N. X\n", "registry.md": "# Реестр\n"})
    assert r.errors == []


def test_empty_directory_is_error(tmp_path):
    assert run(tmp_path, {}).errors


def test_main_exit_codes(tmp_path, capsys):
    (tmp_path / "functional.md").write_text(VALID_F, encoding="utf-8")
    assert req_lint.main(["req_lint.py", str(tmp_path)]) == 0
    (tmp_path / "functional.md").write_text(VALID_F.replace("accepted", "bad"), encoding="utf-8")
    assert req_lint.main(["req_lint.py", str(tmp_path)]) == 1
    assert req_lint.main(["req_lint.py"]) == 2


def test_dotted_sub_id_is_accepted_and_not_duplicate(tmp_path):
    text = VALID_F + "\n" + VALID_F.replace("F-REQ-01", "F-REQ-01.1").replace("F-REQ-02", "F-REQ-01")
    r = run(tmp_path, {"functional.md": text})
    assert not any("дубликат ID" in e for e in r.errors)


def test_baseline_downgrades_to_warning(tmp_path, monkeypatch):
    monkeypatch.setattr(req_lint, "BASELINE_IDS", {"CON-03"})
    r = run(tmp_path, {"constraints.md": "## CON-03. Без метаданных\n"})
    assert r.errors == [] and r.warnings


def test_without_baseline_incomplete_record_is_error(tmp_path):
    r = run(tmp_path, {"constraints.md": "## CON-03. Без метаданных\n"})
    assert r.errors

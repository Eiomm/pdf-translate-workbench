import pytest

from pdf_translate_workbench.pdf2zh_runner import build_command, build_environment, parse_progress


def test_silicon_command_uses_environment_for_key(tmp_path):
    executable = tmp_path / "pdf2zh"
    pdf = tmp_path / "paper.pdf"
    command = build_command(
        executable, pdf, "auto", "zh", tmp_path / "out", "Qwen/Qwen2.5-7B-Instruct", "", None, 4
    )

    assert command[:3] == [str(executable), str(pdf), "--service"]
    assert "silicon" in command
    assert not any("sk-" in value for value in command)
    assert build_environment("sk-secret", "Qwen/Qwen2.5-7B-Instruct")["SILICON_API_KEY"] == "sk-secret"


def test_rejects_page_ranges_with_shell_metacharacters(tmp_path):
    with pytest.raises(ValueError, match="page range"):
        build_command(tmp_path / "pdf2zh", tmp_path / "paper.pdf", "en", "zh", tmp_path / "out", "model", "1; rm", None, 4)


def test_rejects_thread_counts_outside_safe_range(tmp_path):
    with pytest.raises(ValueError, match="threads"):
        build_command(tmp_path / "pdf2zh", tmp_path / "paper.pdf", "en", "zh", tmp_path / "out", "model", "", None, 17)


def test_parse_progress_returns_a_safe_percentage_only_for_page_counts():
    assert parse_progress("Translating page 3/12") == (25, "正在翻译第 3/12 页")
    assert parse_progress("unstructured output") is None

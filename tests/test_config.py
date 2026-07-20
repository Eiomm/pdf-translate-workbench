from pathlib import Path

from pdf_translate_workbench.config import AppPaths, resolve_pdf2zh


def test_app_paths_live_under_user_library(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    paths = AppPaths.from_environment()
    assert paths.data_dir == tmp_path / "Library/Application Support/PDF Translate"
    assert paths.output_dir == tmp_path / "Documents/PDF Translations"


def test_resolve_pdf2zh_prefers_explicit_executable(tmp_path):
    executable = tmp_path / "pdf2zh"
    executable.touch(mode=0o755)
    assert resolve_pdf2zh(str(executable)) == executable

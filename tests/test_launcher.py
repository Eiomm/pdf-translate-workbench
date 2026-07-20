from pathlib import Path


def test_launcher_starts_only_loopback_server():
    launcher = Path("launch.command").read_text()

    assert "--host 127.0.0.1" in launcher
    assert "open http://127.0.0.1:8765" in launcher

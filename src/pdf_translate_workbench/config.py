import os
import shutil
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AppPaths:
    data_dir: Path
    output_dir: Path

    @classmethod
    def from_environment(cls) -> "AppPaths":
        home = Path(os.environ["HOME"])
        return cls(
            home / "Library/Application Support/PDF Translate",
            home / "Documents/PDF Translations",
        )


def resolve_pdf2zh(explicit: str | None = None) -> Path | None:
    candidate = Path(explicit).expanduser() if explicit else None
    if candidate and candidate.is_file() and os.access(candidate, os.X_OK):
        return candidate

    discovered = shutil.which("pdf2zh")
    return Path(discovered) if discovered else None

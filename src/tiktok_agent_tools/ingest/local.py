from __future__ import annotations

import shutil
from dataclasses import asdict, dataclass
from pathlib import Path

VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv"}


@dataclass
class MediaItem:
    source_path: str
    imported_path: str
    name: str
    extension: str
    size_bytes: int

    def to_dict(self) -> dict:
        return asdict(self)


class IngestError(ValueError):
    pass


def _is_video(path: Path) -> bool:
    return path.is_file() and path.suffix.lower() in VIDEO_EXTENSIONS


def discover_videos(input_path: str | Path) -> list[Path]:
    p = Path(input_path)
    if not p.exists():
        raise IngestError(f"Input path not found: {p}")
    if p.is_file():
        if not _is_video(p):
            raise IngestError(
                f"Unsupported file type: {p.suffix}. Supported: {', '.join(sorted(VIDEO_EXTENSIONS))}"
            )
        return [p]
    files = [x for x in sorted(p.rglob("*")) if _is_video(x)]
    if not files:
        raise IngestError(f"No supported video files (.mp4/.mov/.mkv) found in: {p}")
    return files


def import_videos(input_path: str | Path, work_dir: str | Path, copy_files: bool = True) -> list[MediaItem]:
    """Collect videos from file/folder and place them into work/input_imported.

    copy_files=True copies files (safe). copy_files=False just references originals.
    """
    files = discover_videos(input_path)
    work = Path(work_dir)
    imported_dir = work / "input_imported"
    imported_dir.mkdir(parents=True, exist_ok=True)

    items: list[MediaItem] = []
    for src in files:
        if copy_files:
            dest = imported_dir / src.name
            if dest.exists():
                stem, suf = dest.stem, dest.suffix
                i = 1
                while dest.exists():
                    dest = imported_dir / f"{stem}_{i}{suf}"
                    i += 1
            shutil.copy2(src, dest)
            used = dest
        else:
            used = src
        items.append(
            MediaItem(
                source_path=str(src.resolve()),
                imported_path=str(used.resolve()),
                name=used.stem,
                extension=used.suffix.lower(),
                size_bytes=used.stat().st_size,
            )
        )
    return items

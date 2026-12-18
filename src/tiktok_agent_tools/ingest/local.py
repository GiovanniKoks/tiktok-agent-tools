from __future__ import annotations

import hashlib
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
    sha256: str = ""
    duplicate_of: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


class IngestError(ValueError):
    pass


def sha256_file(path: str | Path, chunk_size: int = 1024 * 1024) -> str:
    """Return SHA-256 of a file, reading it in chunks (safe for large videos)."""
    p = Path(path)
    digest = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_sha256(path: Path) -> str | None:
    try:
        return sha256_file(path)
    except OSError:
        return None


def _hash_key(digest: str, extension: str) -> tuple[str, str]:
    return digest, extension.lower()


def _existing_by_hash(imported_dir: Path) -> dict[tuple[str, str], Path]:
    found: dict[tuple[str, str], Path] = {}
    if not imported_dir.exists():
        return found
    for path in sorted(imported_dir.iterdir()):
        if not path.is_file() or path.suffix.lower() not in VIDEO_EXTENSIONS:
            continue
        digest = _safe_sha256(path)
        if digest is None:
            continue
        found.setdefault(_hash_key(digest, path.suffix.lower()), path)
    return found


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
    Files with the same SHA-256 and extension are imported only once. Repeated imports
    reuse the existing file instead of creating another copy.
    """
    files = discover_videos(input_path)
    work = Path(work_dir)
    imported_dir = work / "input_imported"
    imported_dir.mkdir(parents=True, exist_ok=True)

    existing_by_hash = _existing_by_hash(imported_dir) if copy_files else {}
    seen: dict[tuple[str, str], Path] = {}
    items: list[MediaItem] = []

    for src in files:
        ext = src.suffix.lower()
        try:
            digest = sha256_file(src)
        except OSError as e:
            raise IngestError(f"Cannot read source file {src}: {e}") from e

        key = _hash_key(digest, ext)
        if key in seen:
            continue

        duplicate_of: str | None = None
        existing = existing_by_hash.get(key)
        if existing is not None:
            used = existing
            duplicate_of = str(src.resolve())
        elif copy_files:
            dest = imported_dir / src.name
            if dest.exists():
                stem, suf = dest.stem, dest.suffix
                i = 1
                while dest.exists():
                    dest = imported_dir / f"{stem}_{i}{suf}"
                    i += 1
            shutil.copy2(src, dest)
            used = dest
            existing_by_hash[key] = used
        else:
            used = src

        seen[key] = used
        items.append(
            MediaItem(
                source_path=str(src.resolve()),
                imported_path=str(used.resolve()),
                name=used.stem,
                extension=used.suffix.lower(),
                size_bytes=used.stat().st_size,
                sha256=digest,
                duplicate_of=duplicate_of,
            )
        )
    return items

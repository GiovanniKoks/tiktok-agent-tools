from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


class ConfigError(ValueError):
    pass


@dataclass
class AppConfig:
    raw: dict[str, Any]
    path: Path

    @property
    def language_mode(self) -> str:
        return str(self.raw.get("language", {}).get("mode", "auto")).lower()

    @property
    def manual_language_code(self) -> str:
        return str(self.raw.get("language", {}).get("manual_code", "")).strip()

    def resolved_language(self) -> str | None:
        """Return language code for Whisper, or None for auto-detect."""
        mode = self.language_mode
        if mode == "manual":
            code = self.manual_language_code
            if not code:
                raise ConfigError(
                    "language.mode is 'manual' but language.manual_code is empty. "
                    "Set a code like 'en' or switch mode to 'auto'."
                )
            return code
        if mode == "auto":
            return None
        raise ConfigError("language.mode must be 'auto' or 'manual'.")

    @property
    def input_dir(self) -> Path:
        return Path(self.raw.get("paths", {}).get("input_dir", "./work/input"))

    @property
    def work_dir(self) -> Path:
        return Path(self.raw.get("paths", {}).get("work_dir", "./work"))

    @property
    def output_dir(self) -> Path:
        return Path(self.raw.get("paths", {}).get("output_dir", "./output"))

    @property
    def transcription(self) -> dict[str, Any]:
        return dict(self.raw.get("transcription", {}))

    @property
    def highlights(self) -> dict[str, Any]:
        return dict(self.raw.get("highlights", {}))


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    out = dict(base)
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


DEFAULTS: dict[str, Any] = {
    "paths": {"input_dir": "./work/input", "work_dir": "./work", "output_dir": "./output"},
    "language": {"mode": "auto", "manual_code": "", "apply_to": ["transcription", "subtitles", "metadata", "video_text"]},
    "transcription": {
        "enabled": True,
        "model": "small",
        "device": "cpu",
        "compute_type": "int8",
        "beam_size": 5,
        "vad_filter": True,
        "output_formats": ["srt", "json"],
    },
    "highlights": {
        "target_clips_per_day": 3,
        "min_seconds": 20,
        "max_seconds": 45,
        "prefer_keywords": [],
    },
}


def load_config(path: str | Path) -> AppConfig:
    p = Path(path)
    if not p.exists():
        raise ConfigError(f"Config file not found: {p}. Copy config.example.yaml to config.yaml and adjust it.")
    try:
        data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    except Exception as e:  # noqa: BLE001
        raise ConfigError(f"Cannot read YAML config {p}: {e}") from e
    if not isinstance(data, dict):
        raise ConfigError("Config root must be a YAML mapping/object.")
    merged = _deep_merge(DEFAULTS, data)
    cfg = AppConfig(raw=merged, path=p)
    _validate(cfg)
    return cfg


def _validate(cfg: AppConfig) -> None:
    t = cfg.transcription
    model = str(t.get("model", "small")).strip()
    if not model:
        raise ConfigError("transcription.model cannot be empty.")
    device = str(t.get("device", "cpu")).strip().lower()
    if device != "cpu":
        raise ConfigError("This project stage supports CPU only. Set transcription.device to 'cpu'.")
    compute = str(t.get("compute_type", "int8")).strip().lower()
    allowed = {"int8", "int8_float16", "int16", "float32"}
    if compute not in allowed:
        raise ConfigError(f"transcription.compute_type must be one of {sorted(allowed)} for CPU use.")
    h = cfg.highlights
    min_s = float(h.get("min_seconds", 20))
    max_s = float(h.get("max_seconds", 45))
    if min_s <= 0 or max_s <= 0:
        raise ConfigError("highlights.min_seconds and max_seconds must be > 0.")
    if min_s > max_s:
        raise ConfigError("highlights.min_seconds cannot be greater than highlights.max_seconds.")
    target = int(h.get("target_clips_per_day", 3))
    if target <= 0:
        raise ConfigError("highlights.target_clips_per_day must be > 0.")
    cfg.resolved_language()


def dump_json(path: str | Path, data: Any) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

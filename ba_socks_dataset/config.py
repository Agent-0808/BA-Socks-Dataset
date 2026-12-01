# config.py
from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(slots=True)
class PathsConfig:
    input: str = "data/article.md"
    output: str = "data/sock_types.csv"


@dataclass(slots=True)
class ParseConfig:
    exclude_sections: list[str] = field(
        default_factory=lambda: ["目录", "小遁(站娘)"]
    )


@dataclass(slots=True)
class ExportConfig:
    format: str = "csv"
    encoding: str = "utf-8-sig"
    color_separator: str = "|"
    bool_true: str = "true"
    bool_false: str = "false"


@dataclass(slots=True)
class ImagesConfig:
    base_url: str = "https://kivo.wiki/"


@dataclass(slots=True)
class AppConfig:
    paths: PathsConfig = field(default_factory=PathsConfig)
    parse: ParseConfig = field(default_factory=ParseConfig)
    export: ExportConfig = field(default_factory=ExportConfig)
    images: ImagesConfig = field(default_factory=ImagesConfig)


def load_config(path: Path) -> AppConfig:
    """读取 TOML 配置；文件不存在时使用默认配置。"""
    config = AppConfig()
    if not path.exists():
        return config

    data: dict[str, Any] = tomllib.loads(path.read_text(encoding="utf-8"))
    sections: dict[str, Any] = {
        "paths": config.paths,
        "parse": config.parse,
        "export": config.export,
        "images": config.images,
    }
    for section_name, target in sections.items():
        for key, value in data.get(section_name, {}).items():
            if hasattr(target, key):
                setattr(target, key, value)
    return config

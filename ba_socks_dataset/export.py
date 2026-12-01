# export.py
from __future__ import annotations

import csv
from pathlib import Path

from .config import ExportConfig
from .parser import SockRecord

HEADERS = [
    "ID",
    "名称",
    "头像URL",
    "是否学生",
    "类型",
    "长度",
    "颜色",
    "材质推测",
    "其他特色",
]

DELIMITERS = {"csv": ",", "tsv": "\t"}


def write_records(
    records: list[SockRecord], output_path: Path, config: ExportConfig
) -> None:
    delimiter = DELIMITERS.get(config.format)
    if delimiter is None:
        raise ValueError(f"不支持的导出格式：{config.format}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding=config.encoding, newline="") as file:
        writer = csv.writer(file, delimiter=delimiter)
        writer.writerow(HEADERS)
        for record in records:
            writer.writerow(
                [
                    record.page_id if record.page_id is not None else "",
                    record.name,
                    record.avatar_url,
                    config.bool_true if record.is_student else config.bool_false,
                    record.sock_type,
                    record.length,
                    config.color_separator.join(record.colors),
                    record.material,
                    record.features,
                ]
            )

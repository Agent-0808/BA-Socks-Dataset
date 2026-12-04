# enhance.py
from __future__ import annotations

import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import openpyxl

from .config import EnhanceConfig, load_config

KIVO_ID_RE = re.compile(r"^(\d+)(?::s(\d+))?$")
COLOR_SPLIT_RE = re.compile(r"[,，、|]")

XLSX_COLUMNS = {
    "姓名": "name",
    "类型": "type",
    "长度": "length",
    "颜色": "colors",
    "材质": "material",
    "其他特色": "features",
    "KivoID": "kivo_id",
}

MAPPING_FIELDS = [
    "socks_kivo_id",
    "socks_name",
    "source_page_id",
    "source_spine_id",
    "target_page_id",
    "target_spine_id",
    "target_file_id",
    "target_full_kivo",
    "match_status",
    "match_rule",
    "socks_type",
    "socks_length",
    "socks_colors",
    "socks_material",
    "socks_features",
]

WIDE_SOCKS_FIELDS = [
    "socks_kivo_id",
    "socks_match_level",
    "socks_name",
    "socks_type",
    "socks_length",
    "socks_colors",
    "socks_material",
    "socks_features",
]


@dataclass(slots=True)
class SockEntry:
    kivo_id: str
    name: str
    page_id: int
    spine_id: int | None
    sock_type: str
    length: str
    colors: list[str]
    material: str
    features: str

    def to_page_json(self) -> dict[str, Any]:
        return {
            "kivo_id": self.kivo_id,
            "name": self.name,
            "type": self.sock_type,
            "length": self.length,
            "colors": self.colors,
            "material": self.material,
            "features": self.features,
        }


@dataclass(slots=True)
class MatchResult:
    entry: SockEntry
    status: str
    rule: str
    target_page_id: int | None = None
    target_spine_id: int | None = None
    target_file_id: str = ""
    target_full_kivo: str = ""

    @property
    def target_key(self) -> tuple[int, int] | None:
        if self.target_page_id is None or self.target_spine_id is None:
            return None
        return self.target_page_id, self.target_spine_id


def _clean(value: object) -> str:
    return "" if value is None else str(value).strip()


def _parse_colors(value: object) -> list[str]:
    text = _clean(value)
    if not text:
        return []
    return [part.strip() for part in COLOR_SPLIT_RE.split(text) if part.strip()]


def _colors_text(entry: SockEntry) -> str:
    return "|".join(entry.colors)


def load_socks(path: Path, sheet_name: str) -> list[SockEntry]:
    """读取袜子统计表，按 KivoID 解析 page_id 与可选 spine_id。"""
    workbook = openpyxl.load_workbook(path, data_only=True)
    try:
        sheet = workbook[sheet_name]
        rows = sheet.iter_rows(values_only=True)
        header = [_clean(value) for value in next(rows)]
        column = {name: index for index, name in enumerate(header)}
        missing = set(XLSX_COLUMNS) - set(column)
        if missing:
            raise ValueError(f"袜子表缺少列：{', '.join(sorted(missing))}")

        entries: list[SockEntry] = []
        for row_number, row in enumerate(rows, start=2):
            name = _clean(row[column["姓名"]])
            if not name:
                continue

            kivo_id = _clean(row[column["KivoID"]])
            match = KIVO_ID_RE.fullmatch(kivo_id)
            if match is None:
                raise ValueError(f"第 {row_number} 行 KivoID 格式异常：{kivo_id}")

            entries.append(
                SockEntry(
                    kivo_id=kivo_id,
                    name=name,
                    page_id=int(match.group(1)),
                    spine_id=int(match.group(2)) if match.group(2) else None,
                    sock_type=_clean(row[column["类型"]]),
                    length=_clean(row[column["长度"]]),
                    colors=_parse_colors(row[column["颜色"]]),
                    material=_clean(row[column["材质"]]),
                    features=_clean(row[column["其他特色"]]),
                )
            )
        return entries
    finally:
        workbook.close()


def load_non_game_keys(path: Path) -> set[tuple[int, int]]:
    """返回 skipped_ids 中非游戏内文件（toschool）的 page_id + spine_id。"""
    keys: set[tuple[int, int]] = set()
    with path.open(encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            if not row["spine_id"]:
                continue
            if "toschool" in row["reason"].lower():
                keys.add((int(row["page_id"]), int(row["spine_id"])))
    return keys


def load_students_data(
    path: Path,
) -> tuple[list[dict[str, str]], list[str], dict[int, list[dict[str, str]]]]:
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        fieldnames = reader.fieldnames or []
        rows = list(reader)

    by_page: dict[int, list[dict[str, str]]] = defaultdict(list)
    for row in rows:
        by_page[int(row["page_id"])].append(row)
    return rows, fieldnames, by_page


def build_matches(
    entries: list[SockEntry],
    rows_by_page: dict[int, list[dict[str, str]]],
    non_game_keys: set[tuple[int, int]],
) -> list[MatchResult]:
    """把每条袜子记录匹配到 students_data.csv 中最多一行。"""
    results: list[MatchResult] = []
    for entry in entries:
        if entry.spine_id is not None and (entry.page_id, entry.spine_id) in non_game_keys:
            results.append(MatchResult(entry=entry, status="excluded", rule="non_game"))
            continue

        target: dict[str, str] | None = None
        rule = "no_target"
        candidates = rows_by_page.get(entry.page_id, [])

        if entry.spine_id is not None:
            for candidate in candidates:
                if int(candidate["spine_id"]) == entry.spine_id:
                    target = candidate
                    rule = "spine"
                    break
        else:
            unmarked = [
                candidate
                for candidate in candidates
                if not candidate["spine_remark"].strip()
            ]
            if len(unmarked) == 1:
                target = unmarked[0]
                rule = "page_main"
            elif len(candidates) == 1:
                target = candidates[0]
                rule = "page_single"

        if target is None:
            results.append(MatchResult(entry=entry, status="unmatched", rule=rule))
            continue

        results.append(
            MatchResult(
                entry=entry,
                status="matched",
                rule=rule,
                target_page_id=int(target["page_id"]),
                target_spine_id=int(target["spine_id"]),
                target_file_id=target["file_id"],
                target_full_kivo=target["full_kivo"],
            )
        )
    return results


def write_mapping(matches: list[MatchResult], output: Path) -> None:
    """输出一行一条袜子记录的权威映射表。"""
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=MAPPING_FIELDS)
        writer.writeheader()
        for match in matches:
            entry = match.entry
            writer.writerow(
                {
                    "socks_kivo_id": entry.kivo_id,
                    "socks_name": entry.name,
                    "source_page_id": entry.page_id,
                    "source_spine_id": entry.spine_id if entry.spine_id is not None else "",
                    "target_page_id": match.target_page_id
                    if match.target_page_id is not None
                    else "",
                    "target_spine_id": match.target_spine_id
                    if match.target_spine_id is not None
                    else "",
                    "target_file_id": match.target_file_id,
                    "target_full_kivo": match.target_full_kivo,
                    "match_status": match.status,
                    "match_rule": match.rule,
                    "socks_type": entry.sock_type,
                    "socks_length": entry.length,
                    "socks_colors": _colors_text(entry),
                    "socks_material": entry.material,
                    "socks_features": entry.features,
                }
            )


def _wide_socks_fields(entry: SockEntry | None, match_level: str) -> dict[str, str]:
    if entry is None:
        return {
            "socks_kivo_id": "",
            "socks_match_level": match_level,
            "socks_name": "",
            "socks_type": "",
            "socks_length": "",
            "socks_colors": "",
            "socks_material": "",
            "socks_features": "",
        }
    return {
        "socks_kivo_id": entry.kivo_id,
        "socks_match_level": match_level,
        "socks_name": entry.name,
        "socks_type": entry.sock_type,
        "socks_length": entry.length,
        "socks_colors": _colors_text(entry),
        "socks_material": entry.material,
        "socks_features": entry.features,
    }


def enhance_students_data(
    rows: list[dict[str, str]],
    fieldnames: list[str],
    output: Path,
    matches: list[MatchResult],
) -> dict[str, int]:
    """为 students_data.csv 的每个目标行填充袜子字段；其余行保持为空。"""
    matched_by_target: dict[tuple[int, int], MatchResult] = {}
    for match in matches:
        if match.status != "matched":
            continue
        key = match.target_key
        if key is None:
            raise ValueError(f"匹配结果缺少目标行：{match.entry.kivo_id}")
        if key in matched_by_target:
            raise ValueError(f"同一目标行被多条袜子记录命中：{key}")
        matched_by_target[key] = match

    stats = {"spine": 0, "page": 0, "none": 0}
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=[*fieldnames, *WIDE_SOCKS_FIELDS])
        writer.writeheader()
        for row in rows:
            key = (int(row["page_id"]), int(row["spine_id"]))
            match = matched_by_target.get(key)
            if match is None:
                row.update(_wide_socks_fields(None, "none"))
                stats["none"] += 1
            else:
                match_level = "spine" if match.rule == "spine" else "page"
                row.update(_wide_socks_fields(match.entry, match_level))
                stats[match_level] += 1
            writer.writerow(row)
    return stats


def enhance_students_json(
    source: Path,
    output: Path,
    entries: list[SockEntry],
) -> dict[str, int]:
    """为 students.json 的每个 page 增加纯 page 级 socks 对象。"""
    page_level: dict[int, SockEntry] = {}
    for entry in entries:
        if entry.spine_id is not None:
            continue
        if entry.page_id in page_level:
            raise ValueError(f"同一 page 存在多条纯页面袜子记录：{entry.page_id}")
        page_level[entry.page_id] = entry

    students: list[dict[str, Any]] = json.loads(source.read_text(encoding="utf-8"))
    pages = 0
    pages_with_socks = 0
    for student in students:
        for page in student["pages"]:
            pages += 1
            entry = page_level.get(page["page_id"])
            page["socks"] = entry.to_page_json() if entry is not None else None
            if entry is not None:
                pages_with_socks += 1

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(students, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return {
        "students": len(students),
        "pages": pages,
        "pages_with_socks": pages_with_socks,
        "socks_entries": sum(1 for entry in entries if entry.spine_id is None),
    }


def enhance(config: EnhanceConfig) -> None:
    ba_cii_dir = Path(config.ba_cii_dir)
    entries = load_socks(Path(config.socks_xlsx), config.sheet)
    non_game_keys = load_non_game_keys(ba_cii_dir / "skipped_ids.csv")
    rows, fieldnames, rows_by_page = load_students_data(
        ba_cii_dir / "students_data.csv"
    )
    matches = build_matches(entries, rows_by_page, non_game_keys)

    write_mapping(matches, Path(config.socks_mapping_output))
    csv_stats = enhance_students_data(
        rows,
        fieldnames,
        Path(config.students_data_output),
        matches,
    )
    json_stats = enhance_students_json(
        ba_cii_dir / "students.json",
        Path(config.students_output),
        entries,
    )

    status_counts = Counter(match.status for match in matches)
    print(
        f"袜子记录：{len(matches)} 条；"
        f"匹配 {status_counts['matched']}，"
        f"未匹配 {status_counts['unmatched']}，"
        f"排除 {status_counts['excluded']}"
    )
    print(
        "students_data.csv："
        f"填充 {csv_stats['spine'] + csv_stats['page']} 行"
        f"（spine {csv_stats['spine']}，page {csv_stats['page']}），"
        f"空 {csv_stats['none']} 行"
    )
    print(
        "students.json："
        f"{json_stats['students']} 名学生，{json_stats['pages']} 个 page，"
        f"{json_stats['pages_with_socks']} 个 page 有袜子数据，"
        f"共写入 {json_stats['socks_entries']} 条"
    )
    for match in matches:
        if match.status == "unmatched":
            print(f"未匹配：{match.entry.name}（{match.entry.kivo_id}）")
    print(f"输出： {config.socks_mapping_output}")
    print(f"输出： {config.students_data_output}")
    print(f"输出： {config.students_output}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="将袜子统计表增强到 BA-CII 的 students_data.csv 与 students.json"
    )
    parser.add_argument("--config", default="config.toml", help="配置文件路径")
    args = parser.parse_args(argv)

    config = load_config(Path(args.config))
    enhance(config.enhance)


if __name__ == "__main__":
    main()

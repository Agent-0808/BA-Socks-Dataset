# parser.py
from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from urllib.parse import urljoin

from .config import AppConfig

SECTION_RE = re.compile(r"^#\s+(.+?)\s*$")
HEADER_RE = re.compile(r"^\s*\|\s*\*\*姓名\*\*")
SEPARATOR_RE = re.compile(r"^\|[\s:|-]+\|$")
LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
PAGE_ID_RE = re.compile(r"/character/(\d+)")
IMAGE_RE = re.compile(r"!\[[^\]]*\]\(\s*([^)\s]+)")
COLOR_RE = re.compile(r'<font\s+color="[^"]*">(.*?)</font>', re.IGNORECASE)
COLOR_SPLIT_RE = re.compile(r"[,，、]")
SECTION_SUFFIX_RE = re.compile(r"\s*[（(][^）)]*[）)]\s*$")

# 表头列名 → 内部字段键（表头可能带 * 等修饰）
COLUMN_KEYS = {
    "姓名": "name",
    "头像": "avatar",
    "类型": "type",
    "长度": "length",
    "颜色": "colors",
    "材质推测": "material",
    "其他特色": "features",
}


@dataclass(slots=True)
class SockRecord:
    name: str
    page_id: int | None
    avatar_url: str
    sock_type: str
    length: str
    colors: list[str]
    material: str
    features: str
    is_student: bool


@dataclass(slots=True)
class ParseReport:
    total: int = 0
    students: int = 0
    mobs: int = 0
    excluded_sections: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def parse_article(
    text: str, config: AppConfig
) -> tuple[list[SockRecord], ParseReport]:
    """将文章解析为记录列表，并返回统计与告警信息。"""
    lines = text.splitlines()
    exclude = set(config.parse.exclude_sections)
    report = ParseReport()
    records: list[SockRecord] = []

    current_section = ""
    section_excluded = False
    role: str | None = None
    index = 0

    while index < len(lines):
        line = lines[index]

        section_match = SECTION_RE.match(line)
        if section_match:
            current_section = section_match.group(1).strip()
            section_excluded = current_section in exclude
            if section_excluded:
                report.excluded_sections.append(current_section)
            role = None
            index += 1
            continue

        if "<summary>" in line:
            if "杂鱼酱" in line:
                role = "mob"
            elif "学生统计表" in line:
                role = "student"
            index += 1
            continue

        if not section_excluded and HEADER_RE.match(line):
            index, table_records, warnings = _parse_table(
                lines, index, current_section, role, config
            )
            records.extend(table_records)
            report.warnings.extend(warnings)
            role = None
            continue

        index += 1

    report.total = len(records)
    report.students = sum(record.is_student for record in records)
    report.mobs = report.total - report.students
    return records, report


def _parse_table(
    lines: list[str],
    start: int,
    section: str,
    role: str | None,
    config: AppConfig,
) -> tuple[int, list[SockRecord], list[str]]:
    """解析从 start 行开始的单张 Markdown 表格。"""
    header_cells = _split_row(lines[start])
    column_index = _build_column_index(header_cells)
    is_student = role != "mob"
    warnings: list[str] = []
    records: list[SockRecord] = []

    if role is None:
        warnings.append(f"第 {start + 1} 行：表格前未找到 <summary>，按学生表处理")

    index = start + 1
    while index < len(lines):
        stripped = lines[index].strip()
        if not stripped.startswith("|"):
            break
        if SEPARATOR_RE.match(stripped):
            index += 1
            continue

        cells = _split_row(lines[index])
        if len(cells) != len(header_cells):
            warnings.append(
                f"第 {index + 1} 行：列数 {len(cells)} 与表头 {len(header_cells)} 不一致，已跳过"
            )
            index += 1
            continue

        def cell(key: str) -> str:
            column = column_index.get(key)
            return cells[column] if column is not None else ""

        name = _extract_name(cell("name"))
        if not name:
            warnings.append(f"第 {index + 1} 行：缺少名称，已跳过")
            index += 1
            continue

        page_id = _extract_page_id(cell("name"))
        avatar_url = _extract_avatar(cell("avatar"), config.images.base_url)
        if page_id is None:
            warnings.append(f"第 {index + 1} 行：{name} 缺少 ID")
        if not avatar_url:
            warnings.append(f"第 {index + 1} 行：{name} 缺少头像")

        records.append(
            SockRecord(
                name=name,
                page_id=page_id,
                avatar_url=avatar_url,
                sock_type=_clean_text(cell("type")),
                length=_clean_text(cell("length")) or _section_length(section),
                colors=_extract_colors(cell("colors")),
                material=_clean_text(cell("material")),
                features=_clean_text(cell("features")),
                is_student=is_student,
            )
        )
        index += 1

    return index, records, warnings


def _split_row(line: str) -> list[str]:
    """切分 Markdown 表格行，忽略首尾分隔符。"""
    content = line.strip()
    if content.startswith("|"):
        content = content[1:]
    if content.endswith("|"):
        content = content[:-1]
    return [cell.strip() for cell in content.split("|")]


def _build_column_index(header_cells: list[str]) -> dict[str, int]:
    column_index: dict[str, int] = {}
    for index, header in enumerate(header_cells):
        key = COLUMN_KEYS.get(_normalize_header(header))
        if key is not None:
            column_index[key] = index
    return column_index


def _normalize_header(cell: str) -> str:
    return cell.strip().strip("*").strip()


def _clean_text(cell: str) -> str:
    return html.unescape(cell).replace("\\*", "*").strip()


def _extract_name(cell: str) -> str:
    match = LINK_RE.search(cell)
    text = match.group(1) if match else cell
    return _clean_text(text)


def _extract_page_id(cell: str) -> int | None:
    match = PAGE_ID_RE.search(cell)
    return int(match.group(1)) if match else None


def _extract_avatar(cell: str, base_url: str) -> str:
    match = IMAGE_RE.search(cell)
    if not match:
        return ""
    path = match.group(1).strip()
    if path.startswith(("http://", "https://", "//")):
        return path
    return urljoin(base_url, path)


def _extract_colors(cell: str) -> list[str]:
    matches = [value.strip() for value in COLOR_RE.findall(cell)]
    colors = [html.unescape(value) for value in matches if value]
    if colors:
        return colors

    text = _clean_text(cell)
    if not text:
        return []
    return [part.strip() for part in COLOR_SPLIT_RE.split(text) if part.strip()]


def _section_length(section: str) -> str:
    return SECTION_SUFFIX_RE.sub("", section).strip()

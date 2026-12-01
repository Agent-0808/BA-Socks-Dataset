# cli.py
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import load_config
from .export import write_records
from .parser import parse_article


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="将袜子统计表 Markdown 转换为 CSV/TSV")
    parser.add_argument("--config", default="config.toml", help="配置文件路径")
    parser.add_argument("--input", help="源 Markdown 路径（覆盖配置）")
    parser.add_argument("--output", help="输出文件路径（覆盖配置）")
    parser.add_argument("--format", choices=["csv", "tsv"], help="导出格式（覆盖配置）")
    return parser


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    config = load_config(Path(args.config))

    if args.input:
        config.paths.input = args.input
    if args.output:
        config.paths.output = args.output
    if args.format:
        config.export.format = args.format

    source = Path(config.paths.input)
    if not source.exists():
        raise SystemExit(f"源文件不存在：{source}")

    records, report = parse_article(source.read_text(encoding="utf-8"), config)
    output = Path(config.paths.output)
    write_records(records, output, config.export)

    print(
        f"已解析 {report.total} 条：学生 {report.students} 条，杂鱼酱 {report.mobs} 条"
    )
    print(f"输出： {output}")
    if report.excluded_sections:
        print(f"跳过节： {'、'.join(report.excluded_sections)}")
    print(f"警告：{len(report.warnings)} 条")
    for warning in report.warnings:
        print(warning, file=sys.stderr)


if __name__ == "__main__":
    main()

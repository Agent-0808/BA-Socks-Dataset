# BA-Socks-Dataset🧦

基于 [🧦蔚蓝档案学生袜子统计表🧦](https://my.feishu.cn/wiki/YpVewB7isioLc6kyneKcmjxknP9?table=tblYKmmvMYSbZrQG&view=vewWdVIxDy) 与 [BA-Characters-Internal-ID](https://github.com/Agent-0808/BA-characters-internal-id) 的增强数据。

## 环境准备

```powershell
uv sync
```

## 1. 文章转 CSV/TSV

- 下载 <https://kivo.wiki/article/53> 的原始 Markdown 文件，命名为 `article.md`。
- 把 `article.md` 放到 `data/input`，然后运行：

```powershell
uv run main.py
```

默认输出：`data/output/sock_types.csv`

也可以覆盖参数：

```powershell
uv run main.py --input data/input/article.md --output data/output/sock_types.tsv --format tsv
```

参数：

- `--config`：配置文件路径，默认 `config.toml`
- `--input`：源 Markdown
- `--output`：输出文件
- `--format`：`csv` 或 `tsv`

## 2. 生成 BA-CII 增强数据

获取数据：
- [BA-Characters-Internal-ID](https://github.com/Agent-0808/BA-characters-internal-id) 下载ZIP压缩包
- [🧦蔚蓝档案学生袜子统计表🧦](https://my.feishu.cn/wiki/YpVewB7isioLc6kyneKcmjxknP9?table=tblYKmmvMYSbZrQG&view=vewWdVIxDy) 的画册 导出为 xlsx

把袜子数据 xlsx 和 `BA-Characters-Internal-ID` 文件夹放到 `data/input`，然后运行：

```powershell
uv run python -m ba_socks_dataset.enhance
```

会生成三份文件到 `data/output`：

- `socks_mapping.csv`：袜子记录到 BA-CII 的映射表，516 条
- `students_data_socks.csv`：按 spine 增强的宽表，675 行，其中 513 行有袜子数据
- `student_socks.json`：纯 page 级增强 JSON，423 个 page 有 `socks` 对象，其余为 `null`

## 配置文件

路径都集中在 `config.toml`：

- `[paths]`：文章解析的输入输出
- `[enhance]`：袜子 xlsx、BA-CII 目录和增强输出路径

如果以后文件换位置，只改 `config.toml` 即可。

## 致谢

袜子统计表原作者：DARKNESS

本仓库仅为 [🧦蔚蓝档案学生袜子统计表🧦](https://my.feishu.cn/wiki/YpVewB7isioLc6kyneKcmjxknP9?table=tblYKmmvMYSbZrQG&view=vewWdVIxDy) 与 [BA-Characters-Internal-ID](https://github.com/Agent-0808/BA-characters-internal-id) 的增强数据，如需使用数据请向原作者获取授权。原数据归原作者所有。

Data from <https://kivo.wiki/article/53>

<https://my.feishu.cn/wiki/YpVewB7isioLc6kyneKcmjxknP9?table=tblYKmmvMYSbZrQG&view=vewWdVIxDy>
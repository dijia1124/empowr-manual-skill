# EmpowR Manual Skill

**简体中文** | [English](README.en.md)

供具备文件读取、终端和图片查看能力的 agent 使用的影豹维修手册 skill。包含可直接搜索的 Markdown 知识库、原图渲染工具和独立下载的 PDF 资料模块。无需向量数据库或外部推理服务。

> 当前资料由本地收集的第三方手册整理而来，尚未逐页验证。车型名称、年份和“EmpowR”项目名不足以确定适用配置；应依据手册标题、发动机、变速器和供应商配置核对。

## 快速开始

需要 Python 3.11+、Git；推荐安装 `rg`（ripgrep），也可使用 `grep`。

```bash
git clone https://github.com/dijia1124/empowr-manual-skill.git
cd empowr-manual-skill
python3 -m venv .venv
.venv/bin/python -m pip install -e .
python3 scripts/setup.py --download
```

Windows 的 Python 路径为 `.venv\Scripts\python.exe`。Markdown 检索无需安装 Python 依赖；依赖用于 PDF 原图查看。仓库为 private 时，clone 需要 GitHub 身份验证，下载器需要环境变量 `GH_TOKEN` 或 `GITHUB_TOKEN`（仓库读取权限）；不要将 token 写入仓库或聊天。仓库公开后无需 token。

将仓库地址或本地路径交给 agent：

> 请阅读这个仓库的 SKILL.md，按其中的检索、配置区分和原图核对规则，查询 4B20J3 发动机的 P165000 故障诊断流程，并标明来源。

若 agent 支持发现 `~/.agents/skills/` 下的 skills，可以把**整个仓库** clone 到 `~/.agents/skills/empowr-manual-skill`；Claude Code 可放到 `~/.claude/skills/empowr-manual-skill`。其他客户端按各自的 skill 安装方式配置；不要只复制 `SKILL.md`，其余文件是运行资源。当前验证范围为 Linux/Python 3.11 下的工具与文件访问，不承诺所有客户端自动发现行为一致。

## 资料模块

| 模块 | 内容 | 默认安装 | Markdown 检索 |
|---|---|---|---|
| `technical` | 技术增页 1–5 册、4B20J3 发动机、8AT、电路图，98 个章节 | 是 | 已提供 |
| `base` | 普通版手册：保养、底盘、电器、车身、电路图、7WF25A 等，9 个 PDF | 否 | 尚未转换 |

```bash
python3 scripts/setup.py --module base --download
python3 scripts/setup.py --module all --check
```

每个模块有独立的 `manifest.json`、版本和 Release ZIP。清单逐个记录 PDF 的 SHA-256、文件大小、对应 Markdown 及其校验值、审阅状态与备注。校验通过表示文件与版本清单一致，**不代表技术内容已核实**。初始资料均标记为 `unreviewed`。

Git 保存 skill、脚本、清单与 Markdown；PDF 放在独立的 GitHub Releases，按需下载到 `collections/<模块>/pdfs/`。模块清单固定下载版本，避免新版 PDF 与旧正文错配。下载器检查压缩包及每个文件的哈希，并拒绝覆盖不同内容的本地 PDF。

## 查询与原图

```bash
rg -n 'P165000' collections/technical/kb/ -g '*.md'
.venv/bin/python scripts/page.py '技术增页（第五册）/2.14 门锁系统.md' 10
.venv/bin/python scripts/page.py '电路图/09 各系统电路图.md' 50 --grid 3x2 --cell 1
```

输出 PNG 路径，用 agent 的图片查看工具打开。页号为 **PDF 页号（从 1 开始）**，印刷页码另见正文标记。普通版或其他 PDF 可直接传入文件路径：

```bash
.venv/bin/python scripts/page.py 'collections/base/pdfs/保养.pdf' 1
```

同一故障码可能对应不同 ECU 或发动机；必须区分配置。针脚、线色、电路和扫描页数值需核对原图。完整流程与局限见 [SKILL.md](SKILL.md)。普通版资料不在当前 Markdown 库中；查询不到时，说明范围并按需检查其 PDF。

## 贡献与替换资料

欢迎报告错页、OCR 错误、适用车型错误和更可靠的手册版本。操作步骤见 [中文贡献指南](CONTRIBUTING.md) / [English contribution guide](CONTRIBUTING.en.md)。单章可以独立替换，无需重建其他章节；不同配置应保留为不同资料，不能直接互相覆盖。

维护者更新清单与资料包：

```bash
.venv/bin/python -m pip install -e '.[ocr,dev]'
.venv/bin/python scripts/build_kb.py --files '电路图/02 电器盒'
python3 scripts/package_collection.py technical --version 0.1.1
python3 scripts/setup.py --check
.venv/bin/python -m pytest -q
```

完整重建运行 `scripts/build_kb.py`，仅重建索引加 `--index-only`。OCR 依赖只在重建扫描页时需要；首次使用可能下载模型。普通版仍是独立 PDF 资料，尚未验证其批量转换效果。

## 许可与来源

自有代码和 skill 说明使用 [AGPL-3.0-only](LICENSE)，PDF 工具依赖 PyMuPDF（AGPL/商业双许可）。第三方 PDF、提取正文与索引的权利归原权利人，**不包含在本项目代码许可的授权范围内**。详见 [资料来源与权利说明](NOTICE.md)。本项目与汽车制造商无隶属或认证关系。

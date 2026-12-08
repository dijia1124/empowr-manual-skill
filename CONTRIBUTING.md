# 贡献指南

**简体中文** | [English](CONTRIBUTING.en.md)

资料更正优先提供：模块与文件名、适用车型/动力/供应商配置、印刷页码与 PDF 页码、现有错误、更正依据及来源。Issue 可用于报告问题；PR 用于提交脚本、Markdown 和清单更正。

## 替换现有章节

1. 下载对应模块，将新 PDF 放到 `collections/<模块>/pdfs/` 对应路径。文件不纳入 Git；在 PR 中说明文件来源、版本及如何取得，或提供经过确认的对照页。维护者收取更正文件并更新 Release。
2. 若为不同动力、年份或供应商配置，应作为新文件/新模块加入，保留已有版本，不覆盖。
3. 对技术模块，只重建受影响的章节，例如：`.venv/bin/python scripts/build_kb.py --files '电路图/02 电器盒'`。命令也会刷新目录与索引。不要只更换 PDF 而保留对应旧正文。普通版目前不提供已验证的转换流程。
4. 对照原图检查关键数据与配置；修改 `manifest.json` 对应文件的 `notes`，记录依据。`review_status` 可为 `unreviewed`、`partial`、`verified` 或 `disputed`。只有明确检查过全文、数值与配置时才标记 `verified`；部分核对使用 `partial` 并写明范围。
5. 维护者运行 `python3 scripts/package_collection.py technical --version <新版本>` 更新文件哈希与资料包。该命令保留现有审阅状态和备注；源内容变更后会自动重置审阅状态，必须按新内容重新确认；如需更新状态，在首次打包后编辑状态并再次运行同一命令。
6. 运行 `python3 scripts/setup.py --module technical --check` 和 `.venv/bin/python -m pytest -q`；上传 `dist/` 中的新 ZIP 到清单指定的新 Release，再合并清单与正文。不要覆盖旧 Release 附件。

仅修复提取文本的拼写/排版时，可直接修改 Markdown，说明与原图的对应关系，刷新清单并递增模块版本。重建会覆盖手工修改，因此应尽量同时修复提取器。

## 增加模块

每个模块放在 `collections/<id>/`，包含 `manifest.json`、`pdfs/`，以及可选的 `kb/`。清单中的 `scope` 和 `provenance` 写明适用范围和来源。当前 CLI 显式注册 `technical` 和 `base`；增加模块时同时扩展两个脚本的模块选择、测试及双语 README。不要把未经验证的车型资料静默并入默认检索范围。

## 验证

```bash
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/python -m pytest -q
```

未下载 PDF 时，资料相关测试自动跳过；下载 technical 后运行完整回归。公共 CI 不需要真实手册，使用合成 PDF 验证页面转换和资料包完整性。原始手册只读处理，页面渲染及提取会在内存副本中过滤部分水印/广告，生成内容不作为原件替代品。

# EmpowR Manual Skill

[简体中文](README.md) | **English**

An Empow service-manual skill for agents with filesystem, terminal, and image-viewing capabilities. Includes a searchable Markdown knowledge base, PDF rendering tools, and independently downloadable document collections. No vector database or external inference service is required.

> These third-party documents were collected locally and have not been verified page by page. The project name “EmpowR,” model name, and year alone do not establish applicability. Check the manual title, engine, transmission, and supplier configuration.

## Quick start

Requires Python 3.11+ and Git. `rg` (ripgrep) is recommended; `grep` also works.

```bash
git clone https://github.com/dijia1124/empowr-manual-skill.git
cd empowr-manual-skill
python3 -m venv .venv
.venv/bin/python -m pip install -e .
python3 scripts/setup.py --download
```

On Windows, use `.venv\Scripts\python.exe`. Searching Markdown requires no Python dependencies; PDF viewing does. While the repository is private, cloning requires GitHub authentication, and the downloader requires `GH_TOKEN` or `GITHUB_TOKEN` with repository read access. Never commit or paste tokens. Public downloads require no token once the repository becomes public.

Give your agent the repository URL or local path:

> Read SKILL.md in this repository. Follow its retrieval, configuration matching, and source-image verification rules to find the P165000 diagnostic procedure for the 4B20J3 engine. Cite the source pages.

If your agent discovers skills in `~/.agents/skills/`, clone the **whole repository** into `~/.agents/skills/empowr-manual-skill`. For Claude Code, use `~/.claude/skills/empowr-manual-skill`. Follow other clients’ installation conventions. Copying only `SKILL.md` omits runtime resources. Tools and filesystem access are verified on Linux/Python 3.11; automatic discovery across all clients is not guaranteed.

## Document collections

| Collection | Contents | Installed by default | Markdown search |
|---|---|---|---|
| `technical` | Supplements 1–5, 4B20J3 engine, 8AT, and wiring diagrams; 98 chapters | Yes | Included |
| `base` | General manuals: maintenance, chassis, electrical, body, wiring, 7WF25A, etc.; 9 PDFs | No | Not converted |

```bash
python3 scripts/setup.py --module base --download
python3 scripts/setup.py --module all --check
```

Each collection has an independent `manifest.json`, version, and Release ZIP. Per-document records include PDF SHA-256, size, corresponding Markdown and its hash, review status, and notes. Passing integrity checks means the files match the manifest, **not that their technical contents have been verified**. Initial records are marked `unreviewed`.

Git tracks instructions, scripts, manifests, and Markdown. PDFs are distributed through separate GitHub Releases and downloaded into `collections/<module>/pdfs/`. Manifests pin release versions to keep PDFs and extracted text aligned. The downloader checks archive and file hashes and refuses to overwrite locally modified PDFs.

## Search and view source pages

```bash
rg -n 'P165000' collections/technical/kb/ -g '*.md'
.venv/bin/python scripts/page.py '技术增页（第五册）/2.14 门锁系统.md' 10
.venv/bin/python scripts/page.py '电路图/09 各系统电路图.md' 50 --grid 3x2 --cell 1
```

Open the printed PNG path with your agent’s image viewer. Page arguments are **1-based PDF page numbers**; printed page labels are recorded separately in the Markdown. Other PDFs, including the base collection, can be opened using a direct path:

```bash
.venv/bin/python scripts/page.py 'collections/base/pdfs/保养.pdf' 1
```

A fault code can refer to different engines or ECUs. Keep configurations separate. Verify pin assignments, wire colors, circuits, and scanned numerical values against source images. See [SKILL.md](SKILL.md) for retrieval rules and limitations (Chinese). The base collection is outside the current Markdown search scope; disclose that limitation and inspect its PDFs when needed.

## Contribute and replace documents

Corrections to OCR, page mapping, applicability, and document versions are welcome. See the [English contribution guide](CONTRIBUTING.en.md) / [中文贡献指南](CONTRIBUTING.md). Replace and rebuild individual chapters independently. Preserve different configurations as separate documents.

Maintainer workflow:

```bash
.venv/bin/python -m pip install -e '.[ocr,dev]'
.venv/bin/python scripts/build_kb.py --files '电路图/02 电器盒'
python3 scripts/package_collection.py technical --version 0.1.1
python3 scripts/setup.py --check
.venv/bin/python -m pytest -q
```

Run `scripts/build_kb.py` for a full rebuild, or add `--index-only` to rebuild indexes. OCR dependencies are needed only to rebuild scanned pages; first use may download models. The base collection remains PDF-only and its batch conversion has not been validated.

## License and provenance

Original code and skill instructions are licensed under [AGPL-3.0-only](LICENSE). PDF tools depend on PyMuPDF (AGPL/commercial dual licensing). Third-party PDFs, extracted text, and indexes retain their original rights and are **not relicensed under the code license**. See [NOTICE.md](NOTICE.md). This project is not affiliated with or certified by the vehicle manufacturer.

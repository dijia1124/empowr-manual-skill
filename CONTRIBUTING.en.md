# Contributing

[简体中文](CONTRIBUTING.md) | **English**

For corrections, include the collection/file, model/engine/supplier configuration, printed and PDF page numbers, the error, and supporting source/version. Use issues for reports and PRs for scripts, Markdown, and manifest changes.

## Replace a chapter

1. Download the collection and place the replacement PDF at the matching path under `collections/<module>/pdfs/`. PDFs are excluded from Git. Describe provenance, version, and retrieval instructions or provide confirmed comparison pages in your PR. Maintainers collect replacements and publish Release assets.
2. Preserve different model years, engines, or supplier configurations as separate documents/collections instead of overwriting existing variants.
3. Rebuild only the affected technical chapter: `.venv/bin/python scripts/build_kb.py --files '电路图/02 电器盒'`. This also refreshes indexes. Do not pair a replacement PDF with stale Markdown. Conversion of the base collection has not been validated.
4. Verify critical data/configuration against images. Record evidence in the document’s manifest `notes`. Use `review_status`: `unreviewed`, `partial`, `verified`, or `disputed`. Reserve `verified` for a full content, numerical, and configuration review; describe the scope of partial checks.
5. Maintainers run `python3 scripts/package_collection.py technical --version <new-version>` to refresh hashes and package PDFs. It preserves notes and existing review states; source changes automatically reset review state and require renewed review. To record a completed review, update the status after the first packaging pass and rerun the same command.
6. Run `python3 scripts/setup.py --module technical --check` and `.venv/bin/python -m pytest -q`. Upload the new ZIP from `dist/` to the new Release named by the manifest before merging the manifest/text changes. Keep historical assets immutable.

For extraction-only spelling/layout corrections, edit Markdown with a source reference, refresh the manifest, and increment the collection version. Rebuilding overwrites manual text edits, so fix the extractor when practical.

## Add a collection

Use `collections/<id>/` with `manifest.json`, `pdfs/`, and optional `kb/`. Document applicability and provenance in `scope` and `provenance`. Current CLIs explicitly register `technical` and `base`; adding collections also requires updating both scripts’ choices, tests, and bilingual READMEs. Keep unverified models out of the default search scope.

## Validation

```bash
.venv/bin/python -m pip install -e '.[dev]'
.venv/bin/python -m pytest -q
```

Document-specific tests skip when their PDFs are missing. Download the technical collection for full regression coverage. Public CI uses synthetic PDFs and needs no real manuals. Original PDFs are processed read-only; rendering/extraction filters some watermarks/advertising in memory. Generated output is not a replacement for the originals.

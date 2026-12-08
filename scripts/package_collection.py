"""Refresh a module manifest and build its deterministic PDF release archive."""
import argparse
import json
from pathlib import Path
import zipfile

from setup import ROOT, sha256


def package(module, version):
    root = ROOT / 'collections' / module
    manifest_path = root / 'manifest.json'
    old = json.loads(manifest_path.read_text(encoding='utf-8')) if manifest_path.exists() else {}
    previous = {f['source']: f for f in old.get('files', [])}
    files = []
    pdfs = sorted((root / 'pdfs').rglob('*.pdf'))
    if not pdfs:
        raise ValueError('no PDFs found')
    for pdf in pdfs:
        rel = pdf.relative_to(root).as_posix()
        entry = dict(previous.get(rel, {}))
        entry.update(source=rel, sha256=sha256(pdf), size=pdf.stat().st_size)
        entry.setdefault('review_status', 'unreviewed')
        entry.setdefault('notes', '')
        md = root / 'kb' / pdf.relative_to(root / 'pdfs').with_suffix('.md')
        if md.is_file():
            entry.update(knowledge_base=md.relative_to(root).as_posix(), kb_sha256=sha256(md))
        else:
            entry.pop('knowledge_base', None)
            entry.pop('kb_sha256', None)
        before = previous.get(rel, {})
        if before and (before.get('sha256') != entry['sha256'] or before.get('kb_sha256') != entry.get('kb_sha256')):
            entry['review_status'] = 'unreviewed'
        files.append(entry)
    name = f'{module}-pdfs-v{version}.zip'
    dist = ROOT / 'dist'
    dist.mkdir(exist_ok=True)
    archive = dist / name
    with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for entry in files:
            info = zipfile.ZipInfo(entry['source'], date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, (root / entry['source']).read_bytes())
    manifest = {
        'schema_version': 1, 'id': module, 'version': version,
        'title': old.get('title', '技术增页与动力总成' if module == 'technical' else '普通版通用手册'),
        'scope': old.get('scope', '98 个 Markdown 章节；多种动力与供应商配置。' if module == 'technical' else '仅原始 PDF；未编入 Markdown 知识库，适用配置需逐页确认。'),
        'provenance': old.get('provenance', '用户本地收集的第三方维修手册；未独立验证真实性、完整性或授权。'),
        'archive': {'tag': f'{module}-v{version}', 'name': name, 'sha256': sha256(archive)},
        'files': files,
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(archive)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('module', choices=['technical', 'base'])
    ap.add_argument('--version', required=True)
    a = ap.parse_args()
    package(a.module, a.version)


if __name__ == '__main__':
    main()

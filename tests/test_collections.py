import hashlib
import io
from pathlib import Path
import zipfile

import pymupdf
import pytest

import empowr_kb as kb
import setup as installer


def archive(tmp_path, name='pdfs/chapter.pdf', content=b'example'):
    path = tmp_path / 'asset.zip'
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr(name, content)
    return path


def test_extract_installs_only_verified_files(tmp_path):
    dest = tmp_path / 'module'
    dest.mkdir()
    installer.extract_checked(archive(tmp_path), dest, [{'source': 'pdfs/chapter.pdf', 'sha256': hashlib.sha256(b'example').hexdigest()}])
    assert (dest / 'pdfs/chapter.pdf').read_bytes() == b'example'


def test_checksum_failure_preserves_existing_file(tmp_path):
    dest = tmp_path / 'module'
    (dest / 'pdfs').mkdir(parents=True)
    target = dest / 'pdfs/chapter.pdf'
    target.write_bytes(b'local correction')
    with pytest.raises(ValueError, match='checksum mismatch'):
        installer.extract_checked(archive(tmp_path), dest, [{'source': 'pdfs/chapter.pdf', 'sha256': '0' * 64}])
    assert target.read_bytes() == b'local correction'


def test_valid_download_preserves_local_correction(tmp_path):
    dest = tmp_path / 'module'
    (dest / 'pdfs').mkdir(parents=True)
    target = dest / 'pdfs/chapter.pdf'
    target.write_bytes(b'local correction')
    with pytest.raises(ValueError, match='local modification'):
        installer.extract_checked(archive(tmp_path), dest, [{'source': 'pdfs/chapter.pdf', 'sha256': hashlib.sha256(b'example').hexdigest()}])
    assert target.read_bytes() == b'local correction'


def test_rejects_path_traversal(tmp_path):
    dest = tmp_path / 'module'
    dest.mkdir()
    with pytest.raises(ValueError, match='unsafe archive path'):
        installer.extract_checked(archive(tmp_path, 'pdfs/../../escape'), dest, [{'source': 'pdfs/../../escape', 'sha256': hashlib.sha256(b'example').hexdigest()}])
    assert not (tmp_path / 'escape').exists()


def test_synthetic_pdf_converts_with_source_page(tmp_path):
    folder = tmp_path / 'volume'
    folder.mkdir()
    pdf = folder / 'chapter.pdf'
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 100), 'Synthetic service manual: 12 V')
    doc.save(pdf)
    doc.close()
    md = kb.convert_pdf(pdf, ocr=lambda page: [])
    assert 'volume/chapter.pdf' in md
    assert 'PDF p.1' in md
    assert '12 V' in md


def test_checked_in_markdown_matches_manifests():
    for manifest_path in (installer.ROOT / 'collections').glob('*/manifest.json'):
        manifest = installer.load_manifest(manifest_path.parent.name)
        for entry in manifest['files']:
            if entry.get('knowledge_base'):
                assert installer.sha256(manifest_path.parent / entry['knowledge_base']) == entry['kb_sha256']


def test_replacing_document_resets_review_and_keeps_other_module(tmp_path, monkeypatch):
    import json
    import package_collection as packager
    monkeypatch.setattr(packager, 'ROOT', tmp_path)
    root = tmp_path / 'collections' / 'technical'
    (root / 'pdfs').mkdir(parents=True)
    pdf = root / 'pdfs/chapter.pdf'
    pdf.write_bytes(b'original')
    other = tmp_path / 'collections/base/manifest.json'
    other.parent.mkdir(parents=True)
    other.write_text('{"unchanged": true}')
    packager.package('technical', '0.1.0')
    manifest_path = root / 'manifest.json'
    manifest = json.loads(manifest_path.read_text())
    manifest['files'][0]['review_status'] = 'verified'
    manifest['files'][0]['notes'] = 'Original reviewed; replacement needs review.'
    manifest_path.write_text(json.dumps(manifest))
    pdf.write_bytes(b'replacement')
    packager.package('technical', '0.1.1')
    updated = json.loads(manifest_path.read_text())
    assert updated['files'][0]['review_status'] == 'unreviewed'
    assert updated['files'][0]['notes'] == manifest['files'][0]['notes']
    assert updated['files'][0]['sha256'] == installer.sha256(pdf)
    assert updated['archive']['tag'] == 'technical-v0.1.1'
    assert other.read_text() == '{"unchanged": true}'

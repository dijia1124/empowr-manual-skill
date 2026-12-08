"""Download and verify independently versioned manual collections (stdlib only)."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import tempfile
import urllib.error
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
REPO = 'dijia1124/empowr-manual-skill'


def sha256(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def load_manifest(module):
    return json.loads((ROOT / 'collections' / module / 'manifest.json').read_text(encoding='utf-8'))


def request(url, token=None, binary=False):
    headers = {'User-Agent': 'empowr-manual-skill', 'Accept': 'application/octet-stream' if binary else 'application/vnd.github+json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    return urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=120)


def extract_checked(archive, destination, files):
    """Validate every member and checksum before changing the installed collection."""
    expected = {f['source']: f['sha256'] for f in files}
    with zipfile.ZipFile(archive) as z:
        names = z.namelist()
        if len(names) != len(set(names)) or set(names) != set(expected):
            raise ValueError('archive file list differs from manifest')
        for name in names:
            p = PurePosixPath(name)
            if p.is_absolute() or '..' in p.parts or '\\' in name or not name.startswith('pdfs/'):
                raise ValueError('unsafe archive path: ' + name)
        with tempfile.TemporaryDirectory(dir=destination) as tmp:
            tmp = Path(tmp)
            for name in names:
                out = tmp / name
                out.parent.mkdir(parents=True, exist_ok=True)
                with z.open(name) as src, out.open('wb') as dst:
                    shutil.copyfileobj(src, dst)
                if sha256(out) != expected[name]:
                    raise ValueError('checksum mismatch: ' + name)
            # Preserve any local correction instead of silently replacing it.
            for name in names:
                target = destination / name
                if target.exists() and sha256(target) != expected[name]:
                    raise ValueError('local modification; move it aside before downloading: ' + str(target))
            for name in names:
                target = destination / name
                target.parent.mkdir(parents=True, exist_ok=True)
                os.replace(tmp / name, target)


def download(module, manifest):
    asset = manifest['archive']
    token = os.environ.get('GH_TOKEN') or os.environ.get('GITHUB_TOKEN')
    with request(f'https://api.github.com/repos/{REPO}/releases/tags/{asset["tag"]}', token) as f:
        release = json.load(f)
    match = next((a for a in release['assets'] if a['name'] == asset['name']), None)
    if match is None:
        raise ValueError('release asset not found: ' + asset['name'])
    # Asset API supports private repositories; browser_download_url is used for public access.
    url = match['url'] if token else match['browser_download_url']
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / asset['name']
        with request(url, token, binary=bool(token)) as src, path.open('wb') as dst:
            shutil.copyfileobj(src, dst)
        if sha256(path) != asset['sha256']:
            raise ValueError('archive checksum mismatch')
        extract_checked(path, ROOT / 'collections' / module, manifest['files'])


def check(module, manifest):
    errors = []
    root = ROOT / 'collections' / module
    for entry in manifest['files']:
        pairs = [(entry['source'], entry['sha256'])]
        if entry.get('knowledge_base'):
            pairs.append((entry['knowledge_base'], entry['kb_sha256']))
        for rel, digest in pairs:
            p = root / rel
            if not p.is_file():
                errors.append('missing: ' + rel)
            elif sha256(p) != digest:
                errors.append('modified: ' + rel)
    for error in errors:
        print(f'[{module}] {error}')
    print(f'[{module}] {len(manifest["files"])} sources; ' + ('OK' if not errors else f'{len(errors)} issues'))
    return not errors


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--module', choices=['technical', 'base', 'all'], default='technical')
    action = ap.add_mutually_exclusive_group()
    action.add_argument('--download', action='store_true')
    action.add_argument('--check', action='store_true')
    a = ap.parse_args()
    modules = ['technical', 'base'] if a.module == 'all' else [a.module]
    ok = True
    for module in modules:
        manifest = load_manifest(module)
        try:
            if a.download:
                # A second install avoids downloading an already complete module.
                root = ROOT / 'collections' / module
                if not all((root / f['source']).is_file() and sha256(root / f['source']) == f['sha256'] for f in manifest['files']):
                    download(module, manifest)
            ok = check(module, manifest) and ok
        except (OSError, ValueError, zipfile.BadZipFile) as e:
            print(f'[{module}] {e}')
            ok = False
    raise SystemExit(0 if ok else 1)


if __name__ == '__main__':
    main()

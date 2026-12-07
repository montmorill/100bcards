# Rewrite local js/css references in index.html with a content build id.
# Exposes bump(); run directly to rewrite index.html only.
import hashlib
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / 'index.html'
PATTERN = re.compile(r'(?P<attr>\b(?:src|href))="(?P<path>(?!https?:|//|data:|#)[^"?]+\.(?:css|js))(?:\?v=[^"]*)?"')
# Some assets are fetched by js/i18n/loader.js or app.js at runtime instead of a
# static index.html tag, so list them explicitly.
EXTRA_ASSETS = ['js/app.js']


def asset_paths(html):
    refs = {m.group('path') for m in PATTERN.finditer(html)}
    refs.update(EXTRA_ASSETS)
    refs.update(p.relative_to(ROOT).as_posix() for p in (ROOT / 'js/i18n').glob('*.js'))
    refs.update(p.relative_to(ROOT).as_posix() for p in (ROOT / 'data').glob('*.js'))
    return sorted(refs)


def build_id(paths):
    h = hashlib.md5()
    for rel in sorted(set(paths)):
        f = ROOT / rel
        if not f.is_file():
            raise SystemExit(f'missing asset: {rel}')
        h.update(rel.encode('utf-8'))
        h.update(b'\0')
        h.update(f.read_bytes())
        h.update(b'\0')
    return h.hexdigest()[:8]


def bump():
    """Rewrite local asset URLs with the current build id. Returns (build_id, assets)."""
    html = INDEX.read_text(encoding='utf-8')
    paths = asset_paths(html)
    if not paths:
        raise SystemExit('no local js/css references found in index.html')
    bid = build_id(paths)

    def repl(m):
        return f'{m.group("attr")}="{m.group("path")}?v={bid}"'

    out = PATTERN.sub(repl, html)
    if out != html:
        INDEX.write_text(out, encoding='utf-8')
    return bid, paths


def main():
    bid, paths = bump()
    print(f'build {bid}: {len(paths)} assets referenced, index.html updated')
    for rel in paths:
        print('  ', rel)


if __name__ == '__main__':
    main()

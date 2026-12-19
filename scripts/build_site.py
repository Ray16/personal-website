#!/usr/bin/env python3
"""Stage only public website files for GitHub Pages."""
from hashlib import sha256
import shutil
from check_site import PAGES, ROOT, check

check()
output = ROOT / 'dist'
if output.exists():
    shutil.rmtree(output)
output.mkdir()
for name in (*PAGES, 'styles.css', 'nav.js', 'theme-init.js', 'favicon.svg',
             'CNAME', 'robots.txt', 'sitemap.xml'):
    shutil.copy2(ROOT / name, output / name)
shutil.copytree(ROOT / 'assets', output / 'assets')
# Keep stable public paths for bookmarks. Change cache keys only for edited files.
versioned = {}
for name in ('styles.css', 'nav.js', 'theme-init.js', 'favicon.svg', 'assets/pdfs/Resume.pdf'):
    digest = sha256((output / name).read_bytes()).hexdigest()[:16]
    versioned[name] = f'{name}?v={digest}'
for name in PAGES:
    page = output / name
    html = page.read_text()
    for asset, url in versioned.items():
        html = html.replace(f'"{asset}"', f'"{url}"')
    page.write_text(html)
print('Public site staged in dist/ (local admin tools and source scripts excluded).')

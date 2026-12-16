"""Offline browser regression test on the standard GitHub Ubuntu image."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

data = json.loads(Path('data.json').read_text())
assert data['sources']['Shortregister']['rows']
assert data['sources']['Selskap']['articles']
source = Path('index.html').read_text()
checks = """
let tests=[]
function check(ok){tests.push(!!ok)}
check($('shortlist').innerText.includes('DNB'))
check($('feed').children.length>1)
$('tabs').children[1].click()
check($('feed').innerText.includes('Kongsberg'))
$('search').value='zzzzzzzz';feed();check($('feed').innerText.includes('Ingen'))
$('f0').value=2;$('f1').value=10;calc();check($('result').innerText.includes('0,105'))
$('f2').value=-2;calc();check($('result').innerText.includes('0,000'))
$('f3').value=101;calc();check($('result').innerText.includes('Kontroller'))
check(document.documentElement.scrollWidth<=innerWidth)
document.title=tests.map(Number).join('')
"""
fixture = json.dumps(data).replace('<', r'\u003c')
page = source.replace('\nstart()', '\nrender(' + fixture + ')\n' + checks)
chrome = shutil.which('google-chrome') or shutil.which('chromium')
assert chrome, 'Chrome required'
with tempfile.TemporaryDirectory() as folder:
    path = Path(folder) / 'test.html'
    path.write_text(page)
    for width in [390, 1280]:
        dom = subprocess.check_output([chrome, '--headless', '--disable-gpu',
            '--disable-background-networking', '--user-data-dir='+folder+'/profile',
            f'--window-size={width},900', '--dump-dom', path.as_uri()], timeout=45, text=True)
        assert '<title>11111111</title>' in dom, dom[:220]
        print(width, 'OK')

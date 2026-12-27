"""Collect pinned libraries and notices for the sealed, offline Pyodide worker.

Run by build.mjs only. No file names or URLs come from an email. Set
AD_OFFICE_CACHE to a pre-provisioned directory for an offline build.
"""
import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
from urllib.request import urlopen
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
CACHE = Path(os.environ.get('AD_OFFICE_CACHE', HERE/'node_modules'/'.cache'/'office'))
PYPI = 'https://files.pythonhosted.org/packages/'
EXTRA = {
    'msoffcrypto_tool-6.1.2-py3-none-any.whl': (
        PYPI+'2e/6b/2565bec54ff58538587358adf379d40ce323a4a63b6b07f43fc6e30349ce/',
        '8fdacbde6c57ba0b3b04eee8c18846da13c939bbdc74510d9feb6aade4b46584'),
    'olefile-0.47-py2.py3-none-any.whl': (
        PYPI+'17/d3/b64c356a907242d719fc668b71befd73324e47ab46c8ebbbede252c154b2/',
        '543c7da2a7adadf21214938bb79c83ea12b473a4b6ee4ad4bf854e7715e13d1f'),
    'OpenSSL-LICENSE.txt': (
        'https://raw.githubusercontent.com/openssl/openssl/OpenSSL_1_1_1w/LICENSE',
        'c32913b33252e71190af2066f08115c69bc9fddadf3bf29296e20c835389841c'),
}


def collect(item):
    name, (base, expected) = item
    path = CACHE / name
    if path.is_file():
        data = path.read_bytes()
    else:
        if 'AD_OFFICE_CACHE' in os.environ:
            raise FileNotFoundError(name)
        url = base + name if base.endswith('/') else base
        with urlopen(url, timeout=60) as response:
            data = response.read(8 * 1024**2)
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError('Unexpected build artifact: ' + name)
    if not path.exists():
        with tempfile.NamedTemporaryFile(dir=CACHE, delete=False) as out:
            out.write(data)
        os.replace(out.name, path)
    return name, data


def build():
    root = HERE/'node_modules'/'pyodide'
    lock = json.loads((root/'pyodide-lock.json').read_bytes())['packages']
    version = json.loads((root/'package.json').read_bytes())['version']
    packages = dict(EXTRA)
    for key in ('cryptography', 'cffi', 'libopenssl', 'pycparser', 'six'):
        spec = lock[key]
        packages[spec['file_name']] = ('https://cdn.jsdelivr.net/pyodide/v'+version+'/full/', spec['sha256'])
    CACHE.mkdir(parents=True, exist_ok=True)
    wheels, notices = {}, []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for name, data in pool.map(collect, packages.items()):
            if name.endswith('.txt'):
                notices.append(name+'\n'+data.decode())
                continue
            wheels[name] = base64.b64encode(data).decode()
            with ZipFile(io.BytesIO(data)) as archive:
                for path in archive.namelist():
                    if '.dist-info/' in path and path.split('/')[-1].startswith(('LICENSE','NOTICE')):
                        notices.append(name+' · '+path+'\n'+archive.read(path).decode())
    return dict(wheels=wheels, notices='\n\n'.join(notices))


if __name__ == '__main__':
    json.dump(build(), sys.stdout)

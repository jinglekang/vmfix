"""Check a built vmfix.pyz without installing packages or reading the clipboard."""
import hashlib
import io
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
from zipfile import ZipFile

from build import INPUTS, ROOT, SRC
from src.__main__ import CPP, DEB, SRC as SOURCE_HASH


def check(path):
    with ZipFile(path) as z:
        for key, (_, expected) in INPUTS.items():
            if hashlib.sha256(z.read(key)).hexdigest() != expected:
                raise ValueError(f'Unexpected input: {key}')
        if INPUTS['upstream.tar.xz'][1] != SOURCE_HASH or INPUTS['ubuntu-original.deb'][1] != DEB:
            raise ValueError('Installer and builder expect different Ubuntu inputs')
        for name in ('file-list.patch', '__main__.py', 'README.txt'):
            if (SRC / name).read_bytes() != z.read(name):
                raise ValueError(f'Stale package: {name}')
        with tarfile.open(fileobj=io.BytesIO(z.read('upstream.tar.xz'))) as src:
            relative = 'services/plugins/dndcp/copyPasteUIX11.cpp'
            raw = src.extractfile('open-vm-tools-stable-13.0.10/open-vm-tools/' + relative).read()
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / relative
            target.parent.mkdir(parents=True)
            target.write_bytes(raw)
            subprocess.run(['patch', '--batch', '--fuzz=0', '-p1'], cwd=tmp,
                           input=z.read('file-list.patch'), check=True)
            if hashlib.sha256(target.read_bytes()).hexdigest() != CPP:
                raise ValueError('Unexpected patched source')
    subprocess.run([sys.executable, path, 'patch'], stdout=subprocess.DEVNULL, check=True)
    print('Verified package inputs, installer entry point and patched C++ source.')


if __name__ == '__main__':
    check(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'dist/vmfix.pyz')

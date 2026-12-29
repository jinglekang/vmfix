"""Package the installer with verified Ubuntu inputs using Python 3.10+."""
import argparse
import hashlib
import os
from pathlib import Path
import tempfile
from urllib.request import urlopen
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent
SRC = ROOT / 'src'
MIRROR = 'https://archive.ubuntu.com/ubuntu/pool/main/o/open-vm-tools/'
REV = '13.0.10-0ubuntu0.24.04.2'
INPUTS = {
    'upstream.tar.xz': ('open-vm-tools_13.0.10.orig.tar.xz',
                        '90f09355e93b6248cc9a62d70ab5ac7d9c0a696313295c325d3acccfdd75a7bf'),
    'ubuntu-original.deb': (f'open-vm-tools-desktop_{REV}_amd64.deb',
                            '28aa62bd2631da5afb020da915d9f6442787817bac66ba078cf87eb34828a151'),
    'ubuntu-packaging.tar.xz': (f'open-vm-tools_{REV}.debian.tar.xz',
                                'bed8721223a791812fd75a3c9d2f06b39cd332b0d3448c22d6b81db8cfa8c2cf'),
    'ubuntu.dsc': (f'open-vm-tools_{REV}.dsc',
                   '8b0b20d87a476d1faed9e13cc4c89209110ffd0abe2ad52a338f491a9a05b74c'),
}


def load_input(name, mirror, local):
    filename, expected = INPUTS[name]
    if local is None:
        with urlopen(mirror.rstrip('/') + '/' + filename, timeout=45) as res:
            data = res.read(8 * 1024 * 1024)
    else:
        path = local / filename
        data = (path if path.exists() else local / name).read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f'SHA256 mismatch: {filename}')
    return data


def build(output, mirror=MIRROR, local=None):
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        staged = Path(tmp) / 'vmfix.pyz'
        with ZipFile(staged, 'w') as bundle:
            for name in ('__main__.py', *INPUTS, 'file-list.patch', 'README.txt'):
                data = (load_input(name, mirror, local) if name in INPUTS
                        else (SRC / name).read_bytes())
                entry = ZipInfo(name)  # Fixed timestamp, independent of checkout time.
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                bundle.writestr(entry, data)
        os.replace(staged, output)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    source = cli.add_mutually_exclusive_group()
    source.add_argument('--mirror', default=MIRROR, help='URL of the open-vm-tools pool directory')
    source.add_argument('--inputs', type=Path, help='Offline directory of the four Ubuntu inputs')
    cli.add_argument('-o', '--output', type=Path, default=ROOT / 'dist/vmfix.pyz')
    args = cli.parse_args()
    build(args.output, args.mirror, args.inputs)
    print(hashlib.sha256(args.output.read_bytes()).hexdigest(), args.output)

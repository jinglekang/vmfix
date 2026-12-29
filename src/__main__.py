#!/usr/bin/python3
"""Ubuntu 24.04 amd64 · open-vm-tools 13.0.10 · file clipboard fix 1"""
import argparse
import hashlib
import io
import os
import platform
import re
import subprocess as sp
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

PKG = 'open-vm-tools-desktop'
BASE = '2:13.0.10-0ubuntu0.24.04.2'
FIX = BASE + '+local.clipfix1'
SO = Path('/usr/lib/x86_64-linux-gnu/open-vm-tools/plugins/vmusr/libdndcp.so')
ORIG = 'dea13bb908b263b092b8e1aa3018a68fd69206b8092ab5c2e2b8905cce22a448'
SRC = '90f09355e93b6248cc9a62d70ab5ac7d9c0a696313295c325d3acccfdd75a7bf'
DEB = '28aa62bd2631da5afb020da915d9f6442787817bac66ba078cf87eb34828a151'
CPP = '88c73dbf7009b8cf9efc2dfa7a89c1c217f4bce436533d91cd6f5451a8664fc0'
WORK = Path.home() / '.local/share/vmtools-clipfix'
DEPS = '''build-essential autoconf automake libtool pkg-config patch binutils chrpath
 libfuse3-dev libgtkmm-3.0-dev libgtk-3-dev libglib2.0-dev libicu-dev libpam0g-dev
 libx11-dev libxext-dev libxinerama-dev libxss-dev libxtst-dev libxrender-dev
 libxi-dev libxrandr-dev libsm-dev libice-dev libssl-dev libudev-dev libdrm-dev
 libtirpc-dev rpcsvc-proto libcrypt-dev zlib1g-dev liblzma-dev'''.split()


def require(cond, msg):
    if not cond:
        raise RuntimeError(msg)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def output(*args):
    return sp.check_output(args, text=True).strip()


def version(name):
    return output('dpkg-query', '-W', '-f=${Version}', name)


def run(*args, **kwargs):
    sp.run(args, check=True, **kwargs)


def check_platform():
    require(sys.platform == 'linux' and platform.machine() == 'x86_64', '请在 Ubuntu 24.04 amd64 客户机中运行。')
    osinfo = platform.freedesktop_os_release()
    require(osinfo.get('ID') == 'ubuntu' and osinfo.get('VERSION_ID') == '24.04', '仅适配 Ubuntu 24.04。')
    require(os.geteuid() != 0, '请退出 root，用登录桌面的普通用户运行。安装时会单独调用 sudo。')
    require(output('dpkg', '--print-architecture') == 'amd64', '只支持 amd64。')


def status():
    v = version(PKG)
    print('桌面组件', v, '  核心组件', version('open-vm-tools'))
    if SO.is_file():
        print('当前插件 SHA256', digest(SO))
        inode = SO.stat().st_ino
        loaded = False
        for proc in Path('/proc').glob('[0-9]*'):
            try:
                if proc.stat().st_uid != os.getuid() or (proc/'comm').read_text().strip() != 'vmtoolsd':
                    continue
                for line in (proc/'maps').read_text().splitlines():
                    if str(SO) in line:
                        loaded = True
                        print('vmusr PID', proc.name, '已加载当前磁盘插件' if int(line.split()[4]) == inode else '仍使用旧插件，请注销再登录')
                        break
            except OSError:
                pass
        if not loaded:
            print('当前用户的 vmusr 未加载该插件。')
    return v


def stock():
    require(version(PKG) == BASE and version('open-vm-tools') == BASE,
            '与目标版本 ' + BASE + ' 不符。拒绝覆盖或降级系统软件。')
    require(SO.is_file() and not SO.is_symlink() and digest(SO) == ORIG,
            '现有插件与原厂文件不一致，未覆盖。')
    require(not output('dpkg-divert', '--list', str(SO)), '该插件已被其他软件接管，停止安装。')


def deps():
    records = sp.run(['dpkg-query','-W','-f=${Package} ${Status}\\n',*DEPS],
                     stdout=sp.PIPE, stderr=sp.DEVNULL, text=True).stdout.splitlines()
    missing = [p for p in DEPS if p + ' install ok installed' not in records]
    if missing:
        print('将通过 Ubuntu APT 安装缺少的编译依赖。请检查 APT 的安装清单。', flush=True)
        run('sudo', 'apt-get', 'update')
        run('sudo', 'apt-get', '--no-install-recommends', '--no-remove', 'install', *missing)
    stock()


def compile_plugin(tmp, bundle):
    src = tmp/'upstream.tar.xz'
    src.write_bytes(bundle.read('upstream.tar.xz'))
    require(digest(src) == SRC, '原始源码校验失败。')
    run('tar','-xJf',src,'--strip-components=1','--no-same-owner','-C',tmp)
    root = tmp/'open-vm-tools'
    plugin = root/'services/plugins/dndcp'
    run('patch','--batch','--fuzz=0','-p1',input=bundle.read('file-list.patch'),cwd=root)
    require(digest(plugin/'copyPasteUIX11.cpp') == CPP, '修复后的源码摘要不匹配。')
    env = dict(os.environ, LC_ALL='C', CFLAGS='-O2 -fPIC -fstack-protector-strong -Wno-error=deprecated-declarations -Wno-error=address-of-packed-member -Wno-nonnull',
               CXXFLAGS='-O2 -fPIC -fstack-protector-strong', CPPFLAGS='-D_FORTIFY_SOURCE=3',
               LDFLAGS='-Wl,-z,relro,-z,now')
    cpus = min(3, os.cpu_count() or 1)
    with (WORK/'build.log').open('w') as log:
        def step(*args):
            print('  ', ' '.join(args), flush=True)
            try:
                run(*args, cwd=root, env=env, stdout=log, stderr=sp.STDOUT)
            except sp.CalledProcessError:
                log.flush()
                print('\n'.join((WORK/'build.log').read_text(errors='replace').splitlines()[-25:]))
                raise RuntimeError('构建中止，原插件未更改。日志位于 ' + str(WORK/'build.log')) from None
        step('autoreconf','-fi')
        step('./configure','--prefix=/usr','--libdir=/usr/lib/x86_64-linux-gnu',
             '--without-kernel-modules','--with-pic','--with-gtk3','--with-fuse=fuse3',
             '--disable-containerinfo','--disable-deploypkg','--disable-vgauth',
             '--disable-tests','--disable-docs')
        for sub in ['lib','libguestStoreClient','libvmtools','libhgfs','services/plugins/dndcp']:
            step('make','-j'+str(cpus),'-C',sub)
    out = plugin/'.libs/libdndcp.so'
    require(out.is_file() and not out.is_symlink(), '未生成预期插件。')
    if re.search(r'\((RUNPATH|RPATH)\)',output('readelf','-d',out)):
        run('chrpath','-d',out)
    run('strip','--strip-unneeded',out)
    def libs(p):
        return set(re.findall(r'\(NEEDED\).*?\[(.*?)\]',output('readelf','-d',p)))
    require(not re.search(r'\((RUNPATH|RPATH)\)',output('readelf','-d',out)), '插件仍然依赖构建目录。')
    extra = libs(out)-libs(SO)
    require(not extra, '新增动态依赖，停止安装：' + str(extra))
    require(b'GetFiles already started, returning uriList' not in out.read_bytes(), '仍有未修复的逻辑。')
    run('/usr/bin/python3','-I','-c','import ctypes,sys; ctypes.CDLL(sys.argv[1]).ToolsOnLoad',out)
    return out


def make_deb(original, so, tmp):
    # Preserve file ownership, modes, symlinks and maintainer scripts from Ubuntu.
    # Only the plugin bytes and package metadata change.
    payload = so.read_bytes()
    rel = str(SO).lstrip('/')
    oldsize = SO.stat().st_size
    def repack(raw, ctrl):
        buf = io.BytesIO()
        changed = set()
        with tarfile.open(fileobj=io.BytesIO(raw),mode='r:') as src, tarfile.open(fileobj=buf,mode='w:xz') as dst:
            for ent in src:
                path = ent.name.removeprefix('./')
                if not ent.isfile():
                    dst.addfile(ent)
                    continue
                data = src.extractfile(ent).read()
                if not ctrl and path == rel:
                    require(hashlib.sha256(data).hexdigest() == ORIG, '包内插件指纹异常。')
                    data = payload
                    changed.add(path)
                if ctrl and path == 'control':
                    text = data.decode()
                    require('Version: ' + BASE + '\n' in text, '软件包版本不符。')
                    text = text.replace('Version: ' + BASE + '\n', 'Version: ' + FIX + '\n')
                    text = text.replace('Source: open-vm-tools\n','Source: open-vm-tools ('+BASE+')\n')
                    text = re.sub(r'(?m)^Installed-Size: (\d+)$',lambda m: 'Installed-Size: '+str(int(m[1])+(len(payload)+1023)//1024-(oldsize+1023)//1024), text)
                    data = text.replace('Description: Open VMware Tools','Description: [Local clipboard fix] Open VMware Tools').encode()
                    changed.add(path)
                if ctrl and path == 'md5sums':
                    md5 = hashlib.md5(payload, usedforsecurity=False).hexdigest()
                    text, n = re.subn(r'(?m)^[a-f0-9]{32}  '+re.escape(rel)+r'$',md5+'  '+rel,data.decode())
                    require(n == 1,'软件包插件清单异常。')
                    data = text.encode()
                    changed.add(path)
                ent.size = len(data)
                dst.addfile(ent,io.BytesIO(data))
        require(changed == ({'control','md5sums'} if ctrl else {rel}), '软件包内容不完整。')
        return buf.getvalue()
    for ctrl,option in [(True,'--ctrl-tarfile'),(False,'--fsys-tarfile')]:
        raw = sp.check_output(['dpkg-deb',option,original])
        (tmp/('control.tar.xz' if ctrl else 'data.tar.xz')).write_bytes(repack(raw,ctrl))
    (tmp/'debian-binary').write_bytes(b'2.0\n')
    deb = tmp/'vmtools-desktop-clipfix_amd64.deb'
    run('ar','rcD',deb,'debian-binary','control.tar.xz','data.tar.xz',cwd=tmp)
    require(output('dpkg-deb','-f',deb,'Version') == FIX,'本地包校验失败。')
    run('dpkg-deb','-x',deb,tmp/'check')
    require(digest(tmp/'check'/rel) == digest(so),'插件打包后校验失败。')
    return deb


def test_clipboard():
    os.environ['GDK_BACKEND'] = 'x11'
    import gi
    gi.require_version('Gtk','3.0')
    gi.require_version('Gdk','3.0')
    from gi.repository import Gtk, Gdk
    clip = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
    input('在 Windows 复制一个大于 4 MiB 的普通文件，回到此终端按回车。')
    ok, atoms = clip.wait_for_targets()
    require(ok and 'text/uri-list' in [a.name() for a in atoms], '未检测到文件剪贴板。')
    good = True
    for key, prefix in [('UTF8_STRING',b'x-special/nautilus-clipboard\ncopy\nfile:'),
                        ('text/uri-list',b'file:'),('x-special/gnome-copied-files',b'copy\nfile:')]:
        obj = clip.wait_for_contents(Gdk.Atom.intern(key,False))
        passed = bool(obj and (obj.get_data() or b'').startswith(prefix))
        print(key, '通过' if passed else '格式不符')
        good &= passed
    require(good,'三个格式未全部通过，请检查是否已重新登录并加载本地插件。')
    print('格式检查通过。请在 Ubuntu 文件管理器中用 Ctrl+V 实测。')


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('action', choices=['install','build','status','test','rollback','patch'],default='install',nargs='?')
    mode=cli.parse_args().action
    with zipfile.ZipFile(sys.argv[0]) as bundle:
        if mode == 'patch':
            print(bundle.read('file-list.patch').decode())
            return
        check_platform()
        os.environ.update(LC_ALL='C.UTF-8',PATH='/usr/sbin:/usr/bin:/sbin:/bin')
        v=status()
        if mode=='status': return
        if mode=='test': return test_clipboard()
        if mode=='install' and v==FIX:
            print('已安装此修复版本。用 test 检查三个格式。')
            return
        WORK.mkdir(parents=True,exist_ok=True,mode=0o700)
        with tempfile.TemporaryDirectory(prefix='clipfix-',dir='/tmp') as td:
            tmp=Path(td)
            original=tmp/'ubuntu-original.deb'
            original.write_bytes(bundle.read('ubuntu-original.deb'))
            require(digest(original)==DEB,'原厂 .deb 校验失败。')
            if mode=='rollback':
                require(v==FIX and version('open-vm-tools')==BASE, '当前不是本地修复版本，拒绝降级或覆盖。')
                run('sudo','dpkg','-i',original)
                require(version(PKG)==BASE and digest(SO)==ORIG,'原厂插件恢复检查失败。')
                print('已还原 Ubuntu 原版。编译依赖未卸载。')
            else:
                stock()
                print('将编译本地版桌面包。构建会安装所缺依赖，安装桌面包会重新挂载 vmblock。请先结束文件传输。',flush=True)
                deps()
                so=compile_plugin(tmp,bundle)
                local=make_deb(original,so,tmp)
                stock()
                if mode=='build':
                    dest=WORK/local.name
                    with dest.open('xb') as f: f.write(local.read_bytes())
                    print('已生成，尚未安装：',dest)
                    return
                print('插件加载测试通过，安装本地桌面包。',flush=True)
                run('sudo','dpkg','--no-act','-i',local)
                run('sudo','dpkg','-i',local)
                require(version(PKG)==FIX and digest(SO)==digest(so),'安装后的版本或文件校验失败。')
                print('已安装',FIX,'，原厂包保存在本安装器内。')
            print('请保存工作，注销 Ubuntu 并重新登录一次，让 vmusr 加载磁盘上的插件。')


if __name__ == '__main__':
    try:
        main()
    except (OSError, RuntimeError, sp.CalledProcessError, ImportError, zipfile.BadZipFile, EOFError) as exc:
        sys.exit('未完成：'+str(exc))
    except KeyboardInterrupt:
        sys.exit('用户取消。')

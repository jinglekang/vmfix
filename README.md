# vmfix

修复 Windows 主机复制文件到 Ubuntu 虚拟机时，文件管理器的「粘贴」变灰或没有反应的问题。典型表现是文字、小文件可以粘贴，较大的文件失败。

**适用范围**为 Ubuntu 24.04 LTS amd64，`open-vm-tools` 和 `open-vm-tools-desktop` 均须为 `2:13.0.10-0ubuntu0.24.04.2`。安装器会校验原始插件的 SHA256，遇到不同版本或已修改的插件会停止。

## 原理

`libdndcp.so` 处理文件列表时，会把第一次请求的结果复用于后续请求。例如 `UTF8_STRING` 先取得 Nautilus 格式后，`text/uri-list` 也可能收到带有 Nautilus 标头的内容。

[C++ 补丁](src/file-list.patch)让所有请求共用同一次文件传输，每次按请求的格式生成 URI 列表。路径转义在副本上进行，避免中文、`#` 和 `%` 被重复转义。安装后使用原生 Ctrl+C 和 Ctrl+V，无需常驻脚本。

## 构建和安装

在 Ubuntu 桌面普通用户的终端执行。打包需要 Python 3.10 或更新版本，验证补丁需要 GNU `patch`。

```bash
git clone https://github.com/jinglekang/vmfix.git
cd vmfix
python3 build.py
python3 test_bundle.py
python3 dist/vmfix.pyz install
```

打包时会从 Ubuntu 仓库下载指定版本的源码、打包规则、源码描述和原版桌面包，并逐项验证 SHA256。也可使用指定镜像或本地输入目录。离线目录可使用 Ubuntu 原文件名，或从已知可用的 `vmfix.pyz` 解出的四个依赖文件名。

```bash
python3 build.py --mirror https://mirrors.tuna.tsinghua.edu.cn/ubuntu/pool/main/o/open-vm-tools/
python3 build.py --inputs /path/to/inputs
```

安装前请结束文件传输。安装器会通过 `sudo` 调用 APT 补齐编译依赖，在普通用户权限下编译并检查插件，最后用 dpkg 安装本地版桌面包。请勿以 root 身份启动安装器。完成后注销 Ubuntu 并重新登录一次。

## 验证和回滚

```bash
python3 dist/vmfix.pyz status
python3 dist/vmfix.pyz test
```

`test` 需要桌面会话、PyGObject 和 GTK 3。根据提示在 Windows 复制一个大于 4 MiB 的文件，再回到终端按回车。检查三种格式后，在 Ubuntu 文件管理器中按 Ctrl+V 验证文件传输。

```bash
python3 dist/vmfix.pyz rollback
```

回滚使用安装器内置的原版桌面包，完成后需要重新登录。编译依赖会保留。本地版本带有 `+local.clipfix1` 后缀，官方更新仍可正常替换它。请保留安装器，避免旧版依赖从镜像下架后无法重新下载。

## 来源与许可

这是社区修复，适用于 [Ubuntu 的指定源码版本](https://launchpad.net/ubuntu/+source/open-vm-tools/2:13.0.10-0ubuntu0.24.04.2)。相关讨论见 [open-vm-tools #811](https://github.com/vmware/open-vm-tools/issues/811) 和 [PR #821](https://github.com/vmware/open-vm-tools/pull/821)。

本项目的安装器、构建工具和本地修改使用 [GPL-2.0-only](LICENSE)。补丁涉及的原始 VMware 源文件版权归 VMware, Inc. 所有，其许可为 [LGPL-2.1-only](COPYING.LESSER)。其他上游组件的许可见源码中的各级 `COPYING` 和 Ubuntu 打包规则中的 `debian/copyright`。

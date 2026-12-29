VMware Linux 文件粘贴修复包 1.0  |  Ubuntu 24.04 LTS amd64

适用版本
  open-vm-tools 和 open-vm-tools-desktop 均为 2:13.0.10-0ubuntu0.24.04.2。
  原插件 SHA256 为 dea13bb908b263b092b8e1aa3018a68fd69206b8092ab5c2e2b8905cce22a448。
  其他版本、架构和已替换的插件会被拒绝，以避免覆盖系统更新。

安装
  把 vmfix.pyz 复制到 Ubuntu。在文件所在目录打开终端，用桌面普通账户执行
  /usr/bin/python3 vmfix.pyz install
  不要用 sudo 启动安装器。缺少开发包时会通过 APT 联网安装，按提示确认。
  以普通用户编译，插件加载测试通过后才使用 sudo dpkg 安装本地版桌面包。
  安装时请先结束文件传输。Ubuntu 自带的包维护脚本会重载 vmblock 挂载。
  完成后保存工作，注销 Ubuntu 并重新登录一次。以后直接使用 Ctrl+C 和 Ctrl+V。

检查
  /usr/bin/python3 vmfix.pyz status
  /usr/bin/python3 vmfix.pyz test
  等待提示后到 Windows 复制一个超过 4 MiB 的文件，回终端按回车。
  三项通过后在 Ubuntu 的“文件”中粘贴并对比大小。test 仅检查剪贴板格式。

回滚
  /usr/bin/python3 vmfix.pyz rollback
  用包内 Ubuntu 原版桌面包恢复，之后注销再登录。不自动卸载 APT 安装的构建依赖。
  请留存此文件。更新到新版官方软件包后不会强行降级，不锁定安全更新。

其他命令
  /usr/bin/python3 vmfix.pyz patch     显示 C++ 差异
  /usr/bin/python3 vmfix.pyz build     安装所缺编译依赖并仅构建本地 deb，不替换桌面包
  构建日志位于 ~/.local/share/vmtools-clipfix/build.log 。
  本地版本 2:13.0.10-0ubuntu0.24.04.2+local.clipfix1 可由新版官方包正常替换。
  如果官方升级后症状复现，请先运行 test 检查。升级后的源码需单独适配。

源码与授权
  本包为本地修改版，与 VMware、Broadcom 或 Ubuntu 官方发行无关。
  变更针对 #811，在 LocalGetFileRequestCB 中为每个目标独立生成 URI 列表。
  参考 https://github.com/vmware/open-vm-tools/issues/811 和 https://github.com/vmware/open-vm-tools/pull/821
  https://launchpad.net/ubuntu/+source/open-vm-tools/2:13.0.10-0ubuntu0.24.04.2
  pyz 可用 unzip 解开。内含完整上游源码、Ubuntu 原始打包规则、原版桌面 deb 及本地补丁。
  open-vm-tools 各部分版权与许可见源码内 COPYING、各子目录和 Ubuntu 打包规则 debian/copyright。
  本地补丁和安装器依 GNU GPL v2 发布，按现状提供，不附带担保。

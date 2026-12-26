# SSH 反向隧道管理器

一个基于 Python 的桌面程序，用于保持一个或多个 SSH 反向隧道长期运行。通过
Tkinter/ttk 原生窗口管理隧道，无需反复维护 SSH 命令或配置文件。程序会在网络中断后
自动重连，并支持运行期间添加、启用、停用和删除隧道。

## 功能

- 使用 Python 标准库 Tkinter/ttk 构建原生桌面界面，无需 Web 服务或浏览器。
- 采用简洁浅色仪表盘布局和低饱和紫色强调色，保持轻量且无需 Qt 运行时。
- 支持多选，可批量启用、停用或删除隧道。
- 可通过“编辑”按钮或双击列表项修改隧道设置；修改后自动重建连接。
- 支持密码、SSH 公钥认证（包括加密私钥）、SSH agent，以及默认 SSH 配置/认证方式。
- 可指定 OpenSSH 客户端配置文件，以使用主机别名和连接选项。
- 密码和私钥口令保存在操作系统密钥库中，不写入隧道数据库或日志。
- 默认验证 SSH 主机密钥。
- 使用有上限的指数退避策略自动重连。

## 安装与启动

需要 Python 3.10 或更高版本、带 Tk 支持的 Python，以及用于密码或私钥口令认证的
安全操作系统密钥库后端。

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install .
python -m ssh_reverse_tunnel_manager
```

启动命令会直接打开桌面窗口。需要隧道持续运行时，请保持程序运行。在部分 Linux
发行版中，Tk 需要单独安装；请先安装系统 Tk 软件包（通常名为 `python3-tk`），再创建
虚拟环境。

Windows 下使用 `.venv\Scripts\activate` 激活虚拟环境，然后执行相同的启动命令。

也可以从 GitHub 仓库的 **Actions → Windows 桌面版构建** 下载预构建程序。下载并解压
`ssh-reverse-tunnel-manager-windows-x64.zip` 后，双击
`ssh-reverse-tunnel-manager.exe` 即可启动；`使用说明.md` 提供中文说明，
`SHA256SUMS.txt` 提供程序的 SHA-256 校验值。Windows 首次运行时，系统可能会显示未知发布者
提示；请仅在确认下载来源和校验值后运行。

## 添加隧道

在程序窗口中填写：

- **SSH 主机**：服务器地址，或 SSH 配置文件中的主机别名。
- **远程监听地址/端口**：在 SSH 服务器上开放的地址和端口。使用 `127.0.0.1` 可限制为
  仅服务器本机访问；`0.0.0.0` 可能会向其他机器开放端口，且需要服务器端 SSH 配置允许。
- **本地目标地址/端口**：运行本程序的机器上要转发到的服务地址和端口。
- **认证方式**：选择默认 SSH 行为、SSH agent、SSH 公钥认证或密码。公钥认证需要选择本地
  私钥；对应的 `.pub` 公钥必须预先写入 SSH 服务器的 `~/.ssh/authorized_keys`。程序不会将
  私钥发送给服务器。密码和私钥口令保存到操作系统密钥库；私钥路径和 SSH 配置文件路径
  作为普通设置保存。

SSH 服务器必须允许远程 TCP 转发（`AllowTcpForwarding remote`）。程序不会关闭主机密钥
校验；正式使用前，请通过可信方式连接一次服务器并确认其主机密钥。

## 开发

```bash
python -m unittest discover -s tests -v
```

项目约定见 [AGENTS.md](AGENTS.md)，安全说明见
[docs/SECURITY.md](docs/SECURITY.md)，运行说明见 [docs/OPERATIONS.md](docs/OPERATIONS.md)。

# 运行说明

在持续运行的用户会话中执行 `python -m ssh_reverse_tunnel_manager`。桌面程序负责维护所有
活动 SSH 连接。关闭窗口会关闭对应隧道；重新启动后，程序会从本地 SQLite 数据库读取已保存
的隧道，并重新连接已启用的隧道。

默认数据目录：

- Linux/macOS：`$XDG_DATA_HOME/ssh-reverse-tunnel-manager`，若未设置则使用
  `~/.local/share/ssh-reverse-tunnel-manager`
- Windows：`%LOCALAPPDATA%\ssh-reverse-tunnel-manager`

可通过 `--data-dir` 指定其他数据目录。

桌面窗口需要交互式图形会话。请使用拥有 SSH 密钥和密钥库的同一用户账户运行程序。
部分桌面密钥库会在用户会话结束时锁定；如需密码或加密私钥认证，请提前配置合适的安全
操作系统密钥库后端。

添加、启用、停用和删除操作无需重启程序即可生效。停用或删除隧道会关闭当前 SSH 转发
监听器。SSH 服务器必须允许远程转发及所选的远程监听地址。

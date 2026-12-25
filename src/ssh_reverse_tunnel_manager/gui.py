from __future__ import annotations

import logging
import sqlite3
import tkinter as tk
import uuid
from tkinter import filedialog, messagebox, ttk

from .credentials import delete_credentials, store_credentials
from .database import TunnelStore, parse_tunnel
from .manager import TunnelManager

LOGGER = logging.getLogger(__name__)
AUTH_METHODS = {
    "默认 SSH 配置 / 密钥": "default",
    "SSH agent": "agent",
    "私钥文件": "key",
    "密码": "password",
}


class TunnelManagerApp:
    def __init__(self, root: tk.Tk, store: TunnelStore, manager: TunnelManager):
        self.root = root
        self.store = store
        self.manager = manager
        self.variables: dict[str, tk.StringVar] = {}
        self.inputs: dict[str, tk.Widget] = {}
        self.tree: ttk.Treeview
        self.message = tk.StringVar()

        root.title("SSH 反向隧道管理器")
        root.geometry("1120x740")
        root.minsize(850, 580)
        root.columnconfigure(0, weight=1)
        root.rowconfigure(1, weight=1)
        root.protocol("WM_DELETE_WINDOW", self._close)

        self._build_form()
        self._build_tunnel_list()
        ttk.Label(root, textvariable=self.message, anchor="w").grid(
            row=2, column=0, sticky="ew", padx=12, pady=(0, 8)
        )
        self.refresh()

    def _build_form(self) -> None:
        frame = ttk.LabelFrame(self.root, text="添加隧道")
        frame.grid(row=0, column=0, sticky="ew", padx=12, pady=12)
        for column in (1, 3):
            frame.columnconfigure(column, weight=1)

        self._add_entry(frame, 0, 0, "隧道名称", "name")
        self._add_entry(frame, 0, 1, "SSH 主机 / 别名", "ssh_host")
        self._add_entry(frame, 1, 0, "SSH 端口（可选）", "ssh_port")
        self._add_entry(frame, 1, 1, "SSH 用户名", "username")
        self._add_entry(frame, 2, 0, "远程监听地址", "remote_host", "127.0.0.1")
        self._add_entry(frame, 2, 1, "远程监听端口", "remote_port")
        self._add_entry(frame, 3, 0, "本地目标地址", "local_host", "127.0.0.1")
        self._add_entry(frame, 3, 1, "本地目标端口", "local_port")
        self._add_auth_selector(frame, 4, 0)
        self._add_entry(frame, 4, 1, "SSH 配置文件（可选）", "ssh_config_file")
        self._add_file_entry(frame, 5, 0, "私钥文件", "key_file")
        self._add_entry(frame, 5, 1, "SSH 密码", "password", show="*")
        self._add_entry(frame, 6, 0, "私钥口令（可选）", "passphrase", show="*")

        note = (
            "密码和私钥口令仅保存在系统密钥库。远程监听地址使用 0.0.0.0 "
            "可能会将服务暴露给 SSH 服务器以外的主机。"
        )
        ttk.Label(frame, text=note, wraplength=1050).grid(
            row=7, column=0, columnspan=4, sticky="w", padx=8, pady=(7, 2)
        )
        ttk.Button(frame, text="添加隧道", command=self.add_tunnel).grid(
            row=8, column=0, columnspan=4, sticky="e", padx=8, pady=8
        )
        self._update_auth_fields()

    def _add_entry(
        self,
        parent: ttk.LabelFrame,
        row: int,
        pair: int,
        label: str,
        key: str,
        default: str = "",
        show: str | None = None,
    ) -> None:
        self.variables[key] = tk.StringVar(value=default)
        column = pair * 2
        ttk.Label(parent, text=label).grid(
            row=row, column=column, sticky="w", padx=(8, 5), pady=5
        )
        entry = ttk.Entry(parent, textvariable=self.variables[key], show=show)
        entry.grid(row=row, column=column + 1, sticky="ew", padx=(0, 10), pady=5)
        self.inputs[key] = entry

    def _add_file_entry(
        self, parent: ttk.LabelFrame, row: int, pair: int, label: str, key: str
    ) -> None:
        self.variables[key] = tk.StringVar()
        column = pair * 2
        ttk.Label(parent, text=label).grid(
            row=row, column=column, sticky="w", padx=(8, 5), pady=5
        )
        field = ttk.Frame(parent)
        field.grid(row=row, column=column + 1, sticky="ew", padx=(0, 10), pady=5)
        field.columnconfigure(0, weight=1)
        entry = ttk.Entry(field, textvariable=self.variables[key])
        entry.grid(row=0, column=0, sticky="ew")
        ttk.Button(field, text="浏览…", command=self._choose_key_file).grid(
            row=0, column=1, padx=(5, 0)
        )
        self.inputs[key] = entry

    def _add_auth_selector(self, parent: ttk.LabelFrame, row: int, pair: int) -> None:
        key = "auth_method"
        self.variables[key] = tk.StringVar(value="默认 SSH 配置 / 密钥")
        column = pair * 2
        ttk.Label(parent, text="认证方式").grid(
            row=row, column=column, sticky="w", padx=(8, 5), pady=5
        )
        selector = ttk.Combobox(
            parent,
            textvariable=self.variables[key],
            state="readonly",
            values=tuple(AUTH_METHODS),
        )
        selector.grid(row=row, column=column + 1, sticky="ew", padx=(0, 10), pady=5)
        selector.bind("<<ComboboxSelected>>", self._update_auth_fields)
        self.inputs[key] = selector

    def _build_tunnel_list(self) -> None:
        frame = ttk.LabelFrame(self.root, text="隧道列表（可多选）")
        frame.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 12))
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)

        columns = ("name", "ssh", "route", "auth", "status")
        self.tree = ttk.Treeview(
            frame, columns=columns, show="headings", selectmode="extended"
        )
        headings = {
            "name": ("名称", 150),
            "ssh": ("SSH 主机", 190),
            "route": ("远程端口 → 本地目标", 290),
            "auth": ("认证方式", 125),
            "status": ("状态", 270),
        }
        for column, (title, width) in headings.items():
            self.tree.heading(column, text=title)
            self.tree.column(column, width=width, minwidth=80, anchor="w")
        self.tree.grid(row=0, column=0, sticky="nsew", padx=(8, 0), pady=8)

        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        scrollbar.grid(row=0, column=1, sticky="ns", padx=(0, 8), pady=8)
        self.tree.configure(yscrollcommand=scrollbar.set)

        actions = ttk.Frame(frame)
        actions.grid(row=1, column=0, columnspan=2, sticky="ew", padx=8, pady=(0, 8))
        ttk.Button(actions, text="刷新", command=self.refresh).pack(side="left")
        ttk.Button(actions, text="启用 / 停用所选", command=self.toggle_selected).pack(
            side="left", padx=6
        )
        ttk.Button(actions, text="删除所选", command=self.delete_selected).pack(
            side="left"
        )

    def _update_auth_fields(self, _event=None) -> None:
        method = AUTH_METHODS.get(self.variables["auth_method"].get(), "default")
        enabled_fields = {
            "key_file": method == "key",
            "password": method == "password",
            "passphrase": method == "key",
        }
        for key, enabled in enabled_fields.items():
            self.inputs[key].configure(state="normal" if enabled else "disabled")
            if not enabled:
                self.variables[key].set("")

    def _choose_key_file(self) -> None:
        path = filedialog.askopenfilename(title="选择 SSH 私钥")
        if path:
            self.variables["key_file"].set(path)

    def add_tunnel(self) -> None:
        payload = {key: value.get().strip() for key, value in self.variables.items()}
        payload["auth_method"] = AUTH_METHODS.get(payload["auth_method"], "default")
        tunnel_id = str(uuid.uuid4())
        credentials_saved = False
        try:
            tunnel, credentials = parse_tunnel(payload, tunnel_id)
            credentials_saved = bool(credentials)
            store_credentials(tunnel_id, credentials)
            self.store.add_tunnel(tunnel)
        except ValueError as error:
            messagebox.showerror("输入无效", str(error), parent=self.root)
            return
        except sqlite3.IntegrityError:
            if credentials_saved:
                delete_credentials(tunnel_id)
            messagebox.showerror("添加失败", "隧道名称已存在。", parent=self.root)
            return
        except Exception as error:
            if credentials_saved:
                delete_credentials(tunnel_id)
            LOGGER.exception("Unable to add tunnel.")
            messagebox.showerror("添加失败", str(error), parent=self.root)
            return

        self._clear_form()
        self.message.set(f"已添加隧道“{tunnel.name}”，正在连接。")
        self.refresh()

    def _clear_form(self) -> None:
        for key, variable in self.variables.items():
            if key == "auth_method":
                variable.set("默认 SSH 配置 / 密钥")
            elif key in {"remote_host", "local_host"}:
                variable.set("127.0.0.1")
            else:
                variable.set("")
        self._update_auth_fields()

    def selected_ids(self) -> list[str]:
        return list(self.tree.selection())

    def toggle_selected(self) -> None:
        tunnels = [self.store.get_tunnel(tunnel_id) for tunnel_id in self.selected_ids()]
        tunnels = [tunnel for tunnel in tunnels if tunnel is not None]
        if not tunnels:
            self.message.set("请先在列表中选择隧道。")
            return
        enabled = not all(tunnel.enabled for tunnel in tunnels)
        for tunnel in tunnels:
            self.store.set_enabled(tunnel.id, enabled)
        self.message.set("已更新所选隧道状态。")
        self.refresh()

    def delete_selected(self) -> None:
        tunnel_ids = self.selected_ids()
        if not tunnel_ids:
            self.message.set("请先在列表中选择要删除的隧道。")
            return
        count = len(tunnel_ids)
        if not messagebox.askyesno(
            "确认删除", f"确定删除选中的 {count} 条隧道吗？", parent=self.root
        ):
            return
        for tunnel_id in tunnel_ids:
            if self.store.delete_tunnel(tunnel_id):
                delete_credentials(tunnel_id)
        self.message.set(f"已删除 {count} 条隧道。")
        self.refresh()

    def refresh(self) -> None:
        try:
            tunnels = self.store.list_tunnels()
            statuses = self.manager.statuses()
        except Exception:
            LOGGER.exception("Unable to refresh tunnel list.")
            self.message.set("读取隧道列表失败，请查看日志。")
            self.root.after(1000, self.refresh)
            return

        existing = set(self.tree.get_children())
        auth_labels = {
            "default": "默认 SSH",
            "agent": "SSH agent",
            "key": "私钥",
            "password": "密码",
        }
        state_labels = {
            "connecting": "连接中",
            "connected": "已连接",
            "reconnecting": "重连中",
            "stopped": "已停用",
        }
        for index, tunnel in enumerate(tunnels):
            status = statuses.get(tunnel.id)
            if not tunnel.enabled:
                status_text = "已停用"
            else:
                status = status or {"state": "connecting", "attempts": 0}
                status_text = state_labels.get(status.get("state"), "未知")
                if status.get("attempts", 0) > 1:
                    status_text += f"（第 {status['attempts']} 次尝试）"
                if status.get("error"):
                    status_text += f"：{status['error']}"
            values = (
                tunnel.name,
                tunnel.ssh_host,
                f"{tunnel.remote_host}:{tunnel.remote_port} → "
                f"{tunnel.local_host}:{tunnel.local_port}",
                auth_labels.get(tunnel.auth_method, tunnel.auth_method),
                status_text,
            )
            if tunnel.id in existing:
                self.tree.item(tunnel.id, values=values)
                self.tree.move(tunnel.id, "", index)
                existing.remove(tunnel.id)
            else:
                self.tree.insert("", index, iid=tunnel.id, values=values)
        for tunnel_id in existing:
            self.tree.delete(tunnel_id)
        self.root.after(1000, self.refresh)

    def _close(self) -> None:
        self.root.destroy()

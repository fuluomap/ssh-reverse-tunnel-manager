from __future__ import annotations

import logging
import sqlite3
import tkinter as tk
import uuid
from dataclasses import replace
from tkinter import filedialog, messagebox, ttk

from .credentials import (
    delete_credentials,
    get_credentials,
    replace_credentials,
)
from .database import TunnelStore, parse_tunnel
from .manager import TunnelManager

LOGGER = logging.getLogger(__name__)
AUTH_METHODS = {
    "默认 SSH 配置 / 密钥": "default",
    "SSH agent": "agent",
    "SSH 公钥认证": "key",
    "密码": "password",
}


class TunnelDialog(tk.Toplevel):
    def __init__(self, parent: tk.Misc, tunnel=None):
        super().__init__(parent)
        self.tunnel = tunnel
        self.payload: dict[str, str] | None = None
        self.variables: dict[str, tk.StringVar] = {}
        self.entries: dict[str, ttk.Entry] = {}

        self.title("编辑隧道" if tunnel else "添加隧道")
        self.transient(parent)
        self.resizable(False, False)
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.bind("<Escape>", lambda _event: self.destroy())

        self.configure(background="#ffffff")
        card = ttk.Frame(self, style="Surface.TFrame", padding=(24, 20))
        card.grid(sticky="nsew")
        card.columnconfigure(1, weight=1)
        card.columnconfigure(3, weight=1)
        ttk.Label(
            card,
            text="编辑隧道" if tunnel else "新建隧道",
            style="DialogTitle.TLabel",
        ).grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 4))
        ttk.Label(
            card,
            text="公钥认证使用本地私钥签名；对应 .pub 公钥需预先添加到服务器 authorized_keys。",
            style="CardMuted.TLabel",
        ).grid(row=1, column=0, columnspan=4, sticky="w", pady=(0, 16))

        self._entry(card, 2, 0, "隧道名称", "name")
        self._entry(card, 2, 1, "SSH 主机 / 别名", "ssh_host")
        self._entry(card, 3, 0, "SSH 端口（可选）", "ssh_port")
        self._entry(card, 3, 1, "SSH 用户名", "username")
        self._entry(card, 4, 0, "远程监听地址", "remote_host", "127.0.0.1")
        self._entry(card, 4, 1, "远程监听端口", "remote_port")
        self._entry(card, 5, 0, "本地目标地址", "local_host", "127.0.0.1")
        self._entry(card, 5, 1, "本地目标端口", "local_port")
        self._auth_selector(card, 6, 0)
        self._entry(card, 6, 1, "SSH 配置文件（可选）", "ssh_config_file")
        self._file_entry(card, 7, 0, "私钥文件", "key_file")
        self._entry(
            card,
            7,
            1,
            "SSH 密码",
            "password",
            show="●",
            hint="留空可保留当前密码" if tunnel else None,
        )
        self._entry(
            card,
            8,
            0,
            "私钥口令（可选）",
            "passphrase",
            show="●",
            hint="留空可保留当前口令" if tunnel else None,
        )
        ttk.Label(
            card,
            text="远程监听使用 0.0.0.0 会允许其他主机尝试访问该端口。",
            style="CardMuted.TLabel",
        ).grid(row=17, column=0, columnspan=4, sticky="w", pady=(10, 8))

        buttons = ttk.Frame(card)
        buttons.grid(row=18, column=0, columnspan=4, sticky="e", pady=(8, 0))
        ttk.Button(buttons, text="取消", command=self.destroy).pack(
            side="right", padx=(8, 0)
        )
        ttk.Button(
            buttons,
            text="保存修改" if tunnel else "添加隧道",
            style="Primary.TButton",
            command=self._accept,
        ).pack(side="right")

        self._populate(tunnel)
        self._update_auth_fields()
        self.grab_set()
        self.after(50, self._center)
        self.wait_window()

    def _center(self) -> None:
        self.update_idletasks()
        parent = self.master
        x = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_width()) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_height()) // 2
        self.geometry(f"+{max(x, 0)}+{max(y, 0)}")

    def _label(self, parent: ttk.Frame, row: int, pair: int, text: str) -> ttk.Label:
        label = ttk.Label(parent, text=text, style="Field.TLabel")
        label.grid(
            row=row * 2 - 2,
            column=pair * 2,
            sticky="w",
            padx=(0, 8),
            pady=(7, 4),
        )
        return label

    def _entry(
        self,
        parent: ttk.Frame,
        row: int,
        pair: int,
        label: str,
        key: str,
        default: str = "",
        show: str | None = None,
        hint: str | None = None,
    ) -> None:
        if hint:
            label = f"{label}（{hint}）"
        self._label(parent, row, pair, label)
        self.variables[key] = tk.StringVar(value=default)
        entry = ttk.Entry(parent, textvariable=self.variables[key], show=show)
        entry.grid(row=row * 2 - 1, column=pair * 2, columnspan=2, sticky="ew", padx=(0, 12))
        self.entries[key] = entry

    def _file_entry(
        self, parent: ttk.Frame, row: int, pair: int, label: str, key: str
    ) -> None:
        self._label(parent, row, pair, label)
        self.variables[key] = tk.StringVar()
        field = ttk.Frame(parent, style="Surface.TFrame")
        field.grid(
            row=row * 2 - 1, column=pair * 2, columnspan=2, sticky="ew", padx=(0, 12)
        )
        field.columnconfigure(0, weight=1)
        entry = ttk.Entry(field, textvariable=self.variables[key])
        entry.grid(row=0, column=0, sticky="ew")
        ttk.Button(field, text="选择…", command=self._choose_key_file).grid(
            row=0, column=1, padx=(6, 0)
        )
        self.entries[key] = entry

    def _auth_selector(self, parent: ttk.Frame, row: int, pair: int) -> None:
        self._label(parent, row, pair, "认证方式")
        self.variables["auth_method"] = tk.StringVar(value=next(iter(AUTH_METHODS)))
        selector = ttk.Combobox(
            parent,
            textvariable=self.variables["auth_method"],
            state="readonly",
            values=tuple(AUTH_METHODS),
        )
        selector.grid(
            row=row * 2 - 1,
            column=pair * 2,
            columnspan=2,
            sticky="ew",
            padx=(0, 12),
        )
        selector.bind("<<ComboboxSelected>>", self._update_auth_fields)

    def _populate(self, tunnel) -> None:
        if not tunnel:
            return
        for key in (
            "name",
            "ssh_host",
            "username",
            "remote_host",
            "remote_port",
            "local_host",
            "local_port",
            "key_file",
            "ssh_config_file",
        ):
            value = getattr(tunnel, key)
            self.variables[key].set("" if value is None else str(value))
        self.variables["ssh_port"].set(
            "" if tunnel.ssh_port is None else str(tunnel.ssh_port)
        )
        label = next(
            name for name, method in AUTH_METHODS.items() if method == tunnel.auth_method
        )
        self.variables["auth_method"].set(label)

    def _update_auth_fields(self, _event=None) -> None:
        method = AUTH_METHODS.get(self.variables["auth_method"].get(), "default")
        enabled = {
            "key_file": method == "key",
            "password": method == "password",
            "passphrase": method == "key",
        }
        for key, active in enabled.items():
            self.entries[key].configure(state="normal" if active else "disabled")

    def _choose_key_file(self) -> None:
        path = filedialog.askopenfilename(
            parent=self, title="选择用于公钥认证的 SSH 私钥"
        )
        if path:
            self.variables["key_file"].set(path)

    def _accept(self) -> None:
        self.payload = {
            key: variable.get().strip()
            for key, variable in self.variables.items()
        }
        self.payload["auth_method"] = AUTH_METHODS.get(
            self.payload["auth_method"], "default"
        )
        self.destroy()


class TunnelManagerApp:
    def __init__(self, root: tk.Tk, store: TunnelStore, manager: TunnelManager):
        self.root = root
        self.store = store
        self.manager = manager
        self.tree: ttk.Treeview
        self.message = tk.StringVar()
        self._refresh_after_id: str | None = None
        self.stat_total = tk.StringVar(value="0")
        self.stat_connected = tk.StringVar(value="0")
        self.stat_reconnecting = tk.StringVar(value="0")

        self._configure_style()
        root.title("SSH 反向隧道管理器")
        root.geometry("1200x780")
        root.minsize(900, 620)
        root.configure(background="#f7f7f8")
        root.columnconfigure(0, weight=1)
        root.rowconfigure(2, weight=1)
        root.protocol("WM_DELETE_WINDOW", self._close)

        self._build_header()
        self._build_stats()
        self._build_tunnel_list()
        ttk.Label(root, textvariable=self.message, anchor="w", style="Muted.TLabel").grid(
            row=3, column=0, sticky="ew", padx=28, pady=(0, 12)
        )
        self.refresh()

    def _configure_style(self) -> None:
        style = ttk.Style(self.root)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        background = "#f7f7f8"
        surface = "#ffffff"
        foreground = "#202127"
        muted = "#737782"
        border = "#e7e7ea"
        accent = "#5e6ad2"
        style.configure(".", font=("Segoe UI", 10), background=background, foreground=foreground)
        style.configure("TFrame", background=background)
        style.configure("Surface.TFrame", background=surface)
        style.configure(
            "Card.TFrame",
            background=surface,
            bordercolor=border,
            borderwidth=1,
            relief="solid",
        )
        style.configure("TLabel", background=background, foreground=foreground)
        style.configure("Card.TLabel", background=surface, foreground=foreground)
        style.configure("Muted.TLabel", background=background, foreground=muted)
        style.configure("CardMuted.TLabel", background=surface, foreground=muted)
        style.configure("Field.TLabel", background=surface, foreground="#484a54")
        style.configure("Title.TLabel", font=("Segoe UI", 21, "bold"), background=background)
        style.configure("Subtitle.TLabel", font=("Segoe UI", 10), foreground=muted)
        style.configure("DialogTitle.TLabel", font=("Segoe UI", 16, "bold"), background=surface)
        style.configure("StatValue.TLabel", font=("Segoe UI", 14, "bold"), background=surface)
        style.configure("StatCaption.TLabel", foreground=muted, background=surface)
        style.configure("CardTitle.TLabel", font=("Segoe UI", 12, "bold"), background=surface)
        style.configure(
            "Primary.TButton", background=accent, foreground="#ffffff", padding=(13, 8)
        )
        style.map("Primary.TButton", background=[("active", "#4f5cc7")])
        style.configure("Danger.TButton", foreground="#c44755", padding=(10, 7))
        style.configure("TButton", padding=(10, 7), bordercolor=border)
        style.configure("TEntry", padding=(8, 7), fieldbackground=surface)
        style.configure("TCombobox", padding=(7, 6), fieldbackground=surface)
        style.configure(
            "Modern.Treeview",
            background=surface,
            fieldbackground=surface,
            foreground=foreground,
            rowheight=36,
            borderwidth=0,
            font=("Segoe UI", 10),
        )
        style.configure(
            "Modern.Treeview.Heading",
            background="#fbfbfc",
            foreground=muted,
            relief="flat",
            bordercolor=border,
            font=("Segoe UI", 9, "bold"),
            padding=(10, 9),
        )
        style.map(
            "Modern.Treeview",
            background=[("selected", "#eeeffb")],
            foreground=[("selected", foreground)],
        )

    def _build_header(self) -> None:
        header = ttk.Frame(self.root)
        header.grid(row=0, column=0, sticky="ew", padx=28, pady=(24, 10))
        header.columnconfigure(0, weight=1)
        ttk.Label(header, text="SSH 反向隧道", style="Title.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(
            header,
            text="集中管理连接，断线自动恢复",
            style="Subtitle.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(2, 0))
        ttk.Button(
            header, text="＋  添加隧道", style="Primary.TButton", command=self.add_tunnel
        ).grid(row=0, column=1, rowspan=2, sticky="e")

    def _build_stats(self) -> None:
        stats = ttk.Frame(self.root, style="Card.TFrame", padding=(14, 8))
        stats.grid(row=1, column=0, sticky="ew", padx=28, pady=(14, 12))
        self._stat_item(stats, 0, "全部", self.stat_total, "#5e6ad2")
        ttk.Separator(stats, orient="vertical").grid(
            row=0, column=1, sticky="ns", padx=16
        )
        self._stat_item(stats, 2, "运行中", self.stat_connected, "#25875a")
        ttk.Separator(stats, orient="vertical").grid(
            row=0, column=3, sticky="ns", padx=16
        )
        self._stat_item(stats, 4, "重连中", self.stat_reconnecting, "#a96b17")

    def _stat_item(
        self, parent: ttk.Frame, column: int, caption: str, value: tk.StringVar, color: str
    ) -> None:
        item = ttk.Frame(parent, style="Surface.TFrame")
        item.grid(row=0, column=column, sticky="w")
        ttk.Label(item, textvariable=value, style="StatValue.TLabel", foreground=color).pack(
            side="left"
        )
        ttk.Label(item, text=caption, style="StatCaption.TLabel").pack(
            side="left", padx=(6, 0)
        )

    def _build_tunnel_list(self) -> None:
        frame = ttk.Frame(self.root, style="Card.TFrame", padding=(18, 16))
        frame.grid(row=2, column=0, sticky="nsew", padx=28, pady=(0, 12))
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(1, weight=1)

        title_row = ttk.Frame(frame, style="Surface.TFrame")
        title_row.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        title_row.columnconfigure(0, weight=1)
        ttk.Label(title_row, text="隧道列表", style="CardTitle.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(
            title_row,
            text="双击隧道即可编辑，也可使用 Ctrl / Shift 多选批量操作",
            style="CardMuted.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(3, 0))
        ttk.Button(
            title_row, text="刷新", command=self.refresh, style="Card.TButton"
        ).grid(row=0, column=1, rowspan=2, sticky="e")

        columns = ("name", "ssh", "route", "auth", "status")
        self.tree = ttk.Treeview(
            frame, columns=columns, show="headings", selectmode="extended",
            style="Modern.Treeview",
        )
        headings = {
            "name": ("隧道名称", 180),
            "ssh": ("SSH 服务器", 210),
            "route": ("远程端口 → 本地服务", 300),
            "auth": ("认证", 130),
            "status": ("连接状态", 245),
        }
        for column, (title, width) in headings.items():
            self.tree.heading(column, text=title)
            self.tree.column(column, width=width, minwidth=90, anchor="w")
        self.tree.bind("<Double-1>", self._double_click_row)
        self.tree.grid(row=1, column=0, sticky="nsew")

        scrollbar = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        scrollbar.grid(row=1, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.tag_configure("connected", foreground="#16855b")
        self.tree.tag_configure("reconnecting", foreground="#a56812")
        self.tree.tag_configure("stopped", foreground="#7b8494")

        actions = ttk.Frame(frame, style="Surface.TFrame")
        actions.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        ttk.Button(actions, text="编辑", command=self.edit_selected).pack(side="left")
        ttk.Button(
            actions, text="启用 / 停用", command=self.toggle_selected
        ).pack(side="left", padx=8)
        ttk.Button(
            actions,
            text="删除",
            command=self.delete_selected,
            style="Danger.TButton",
        ).pack(side="left")
        ttk.Label(
            actions, text="选择一条或多条隧道进行操作", style="CardMuted.TLabel"
        ).pack(side="right")

    def _double_click_row(self, event) -> None:
        item = self.tree.identify_row(event.y)
        if item:
            self.tree.selection_set(item)
            self.edit_selected()

    def _show_dialog(self, tunnel=None) -> None:
        dialog = TunnelDialog(self.root, tunnel)
        if dialog.payload is None:
            return
        self._save_tunnel(dialog.payload, tunnel)

    def add_tunnel(self) -> None:
        self._show_dialog()

    def edit_selected(self, _event=None) -> None:
        selected = self.selected_ids()
        if len(selected) != 1:
            self.message.set("编辑时请只选择一条隧道。")
            return
        tunnel = self.store.get_tunnel(selected[0])
        if tunnel is None:
            self.message.set("所选隧道已不存在，请刷新列表。")
            self.refresh()
            return
        self._show_dialog(tunnel)

    def _save_tunnel(self, payload: dict[str, str], existing=None) -> None:
        tunnel_id = existing.id if existing else str(uuid.uuid4())
        old_credentials: dict[str, str] = {}
        new_credentials: dict[str, str] = {}
        try:
            if existing:
                old_credentials = get_credentials(tunnel_id)
            tunnel, supplied_credentials = parse_tunnel(
                payload,
                tunnel_id,
                allow_missing_password=existing is not None,
            )
            if existing and tunnel.auth_method == existing.auth_method:
                new_credentials.update(old_credentials)
            new_credentials.update(supplied_credentials)
            if tunnel.auth_method == "password" and not new_credentials.get("password"):
                raise ValueError("请填写 SSH 密码，或切换到其他认证方式。")
            allowed = {
                "password": {"password"},
                "key": {"passphrase"},
            }.get(tunnel.auth_method, set())
            new_credentials = {
                key: value
                for key, value in new_credentials.items()
                if key in allowed
            }

            if existing:
                tunnel = replace(tunnel, enabled=existing.enabled)
            replace_credentials(tunnel_id, new_credentials)
            try:
                if existing:
                    if not self.store.update_tunnel(tunnel):
                        raise RuntimeError("隧道已不存在，请刷新后重试。")
                else:
                    self.store.add_tunnel(tunnel)
            except Exception:
                replace_credentials(tunnel_id, old_credentials)
                raise
        except ValueError as error:
            messagebox.showerror("信息有误", str(error), parent=self.root)
            return
        except sqlite3.IntegrityError:
            messagebox.showerror(
                "保存失败", "已经存在同名隧道，请修改隧道名称。", parent=self.root
            )
            return
        except Exception as error:
            LOGGER.exception("保存隧道失败。")
            messagebox.showerror("保存失败", str(error), parent=self.root)
            return

        verb = "已更新" if existing else "已添加"
        self.message.set(f"{verb}隧道“{tunnel.name}”，正在应用连接设置。")
        self.refresh()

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
        if self._refresh_after_id is not None:
            try:
                self.root.after_cancel(self._refresh_after_id)
            except tk.TclError:
                pass
            self._refresh_after_id = None
        try:
            tunnels = self.store.list_tunnels()
            statuses = self.manager.statuses()
        except Exception:
            LOGGER.exception("读取隧道列表失败。")
            self.message.set("读取隧道列表失败，请查看日志。")
            self._refresh_after_id = self.root.after(1000, self.refresh)
            return

        existing = set(self.tree.get_children())
        connected_count = 0
        reconnecting_count = 0
        auth_labels = {
            "default": "默认 SSH",
            "agent": "SSH agent",
            "key": "公钥认证",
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
                tag = "stopped"
            else:
                status = status or {"state": "connecting", "attempts": 0}
                state = status.get("state")
                status_text = state_labels.get(state, "未知")
                tag = state if state in {"connected", "reconnecting"} else ""
                connected_count += state == "connected"
                reconnecting_count += state == "reconnecting"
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
                self.tree.item(tunnel.id, values=values, tags=(tag,) if tag else ())
                self.tree.move(tunnel.id, "", index)
                existing.remove(tunnel.id)
            else:
                self.tree.insert(
                    "", index, iid=tunnel.id, values=values, tags=(tag,) if tag else ()
                )
        for tunnel_id in existing:
            self.tree.delete(tunnel_id)
        self.stat_total.set(str(len(tunnels)))
        self.stat_connected.set(str(connected_count))
        self.stat_reconnecting.set(str(reconnecting_count))
        if not tunnels:
            self.message.set("还没有隧道，点击右上角“添加隧道”开始配置。")
        self._refresh_after_id = self.root.after(1000, self.refresh)

    def _close(self) -> None:
        self.root.destroy()

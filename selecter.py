import subprocess
import re
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import os
import sys

def get_forcebindip_path():
    """
    Return ForceBindIP.exe path:
    - dev: same directory as .py
    - packaged: extracted binary from PyInstaller (_MEIPASS)
    """
    if getattr(sys, 'frozen', False):
        base = sys._MEIPASS
    else:
        base = os.path.dirname(os.path.abspath(__file__))

    return os.path.join(base, "ForceBindIP.exe")


FORCEBINDIP_PATH = get_forcebindip_path()

# -----------------------------
# Network utilities
# -----------------------------

def get_adapters():
    """
    Use netsh to query IPv4 addresses reliably.
    Returns:
    {
        adapter_name: {
            'ip': 'x.x.x.x' or None
        }
    }
    """
    cmd = ["netsh", "interface", "ipv4", "show", "addresses"]
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="ignore"
    ).stdout

    adapters = {}
    current_iface = None

    for line in result.splitlines():
        line = line.strip()

        # Interface name
        if line.startswith("Configuration for interface"):
            # English
            current_iface = line.split('"')[1]
            adapters[current_iface] = {"ip": None}
            continue

        if line.startswith("接口"):
            # Chinese
            current_iface = line.split('"')[1]
            adapters[current_iface] = {"ip": None}
            continue

        # IPv4 address
        if current_iface:
            m = re.search(r"IP(v4)? Address|IPv4 地址|IP 地址", line)
            if m:
                ip_match = re.search(r"([\d]+\.[\d]+\.[\d]+\.[\d]+)", line)
                if ip_match:
                    adapters[current_iface]["ip"] = ip_match.group(1)

    # Add type prefix for display
    pretty = {}
    for name, info in adapters.items():
        label = name
        if "Wi-Fi" in name or "WLAN" in name:
            label = f"无线网络 - {name}"
        elif "Ethernet" in name or "以太网" in name:
            label = f"以太网 - {name}"
        else:
            label = f"其他 - {name}"

        pretty[label] = info

    return pretty

def run_forcebindip(ip, exe_path):
    if not os.path.exists(FORCEBINDIP_PATH):
        raise FileNotFoundError("ForceBindIP.exe not found")

    if not os.path.exists(exe_path):
        raise FileNotFoundError("Target exe not found")

    cmd = [
        FORCEBINDIP_PATH,
        ip,
        exe_path
    ]

    subprocess.Popen(cmd, shell=False)


# -----------------------------
# GUI
# -----------------------------

class ForceBindIPGUI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("ForceBindIP Wi-Fi 自动绑定工具")
        self.geometry("650x350")
        self.set_window_icon()

        self.adapters = {}

        self.create_widgets()
        self.refresh_adapters()
    def set_window_icon(self):
        """
        Set Tkinter window icon for:
        - top-left window icon
        - taskbar icon
        """
        try:
            if getattr(sys, 'frozen', False):
                base = sys._MEIPASS
            else:
                base = os.path.dirname(os.path.abspath(__file__))

            icon_path = os.path.join(base, "icon.ico")

            # Windows 下必须用 iconbitmap
            self.iconbitmap(default=icon_path)

            # 同时设置 iconphoto（防止某些 Tk 版本不生效）
            img = tk.PhotoImage(file=icon_path)
            self.iconphoto(True, img)

        except Exception as e:
            print("Failed to set window icon:", e)

    def create_widgets(self):
        frm = ttk.Frame(self, padding=10)
        frm.pack(fill=tk.BOTH, expand=True)

        # Adapter
        ttk.Label(frm, text="选择网络适配器（Wi-Fi / Ethernet）：").grid(row=0, column=0, sticky="w")
        self.adapter_cb = ttk.Combobox(frm, width=60, state="readonly")
        self.adapter_cb.grid(row=1, column=0, columnspan=2, sticky="we", pady=5)

        ttk.Button(frm, text="刷新适配器", command=self.refresh_adapters)\
            .grid(row=1, column=2, padx=5)

        # IP display
        self.ip_var = tk.StringVar()
        ttk.Label(frm, textvariable=self.ip_var, foreground="blue")\
            .grid(row=2, column=0, columnspan=3, sticky="w")

        # Exe
        ttk.Label(frm, text="选择要绑定的程序（exe）：").grid(row=3, column=0, sticky="w", pady=(15, 0))
        self.exe_entry = ttk.Entry(frm, width=60)
        self.exe_entry.grid(row=4, column=0, columnspan=2, sticky="we")

        ttk.Button(frm, text="浏览", command=self.select_exe)\
            .grid(row=4, column=2, padx=5)

        # Run
        ttk.Button(frm, text="一键绑定并运行", command=self.bind_and_run)\
            .grid(row=6, column=0, columnspan=3, pady=25)

        frm.columnconfigure(1, weight=1)

        self.adapter_cb.bind("<<ComboboxSelected>>", self.on_adapter_change)

    def refresh_adapters(self):
        self.adapters = get_adapters()
        names = list(self.adapters.keys())
        self.adapter_cb["values"] = names
        if names:
            self.adapter_cb.current(0)
            self.on_adapter_change()

    def on_adapter_change(self, event=None):
        key = self.adapter_cb.get()
        if not key:
            return

        ip = self.adapters[key]["ip"]
        if ip:
            self.ip_var.set(f"当前 DHCP IPv4 地址：{ip}")
        else:
            self.ip_var.set("⚠️ 未获取到 IPv4 地址（可能未连接）")

    def select_exe(self):
        path = filedialog.askopenfilename(
            filetypes=[("Executable", "*.exe")]
        )
        if path:
            self.exe_entry.delete(0, tk.END)
            self.exe_entry.insert(0, path)

    def bind_and_run(self):
        key = self.adapter_cb.get()
        exe = self.exe_entry.get().strip()

        if not key:
            messagebox.showerror("错误", "请选择网络适配器")
            return

        ip = self.adapters[key]["ip"]
        if not ip:
            messagebox.showerror("错误", "该适配器没有 IPv4 地址")
            return

        if not exe:
            messagebox.showerror("错误", "请选择要运行的程序")
            return

        try:
            run_forcebindip(ip, exe)
            messagebox.showinfo(
                "成功",
                f"已使用 IP {ip} 绑定并启动程序：\n{exe}"
            )
        except Exception as e:
            messagebox.showerror("失败", str(e))


# -----------------------------
# Entry
# -----------------------------

if __name__ == "__main__":
    if os.name != "nt":
        print("This tool is for Windows only.")
        sys.exit(1)

    app = ForceBindIPGUI()
    app.mainloop()

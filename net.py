import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import sys
import ctypes
import os
import shutil
import urllib.request
import urllib.error
import subprocess
import threading
import re
import time
from datetime import datetime

# ================= 配置区域 =================
HOSTS_URLS = [
    "https://hosts.gitcdn.top/hosts.txt",       # 源1 (GitHub520)
    "https://raw.hellogithub.com/hosts",        # 源2 (HelloGitHub)
]
HOSTS_PATH = r"C:\Windows\System32\drivers\etc\hosts"
TAG_START = "# === GITHUB AUTO FIX START ==="
TAG_END = "# === GITHUB AUTO FIX END ==="

DNS_SERVERS = [
    {"name": "阿里DNS (主)", "ip": "223.5.5.5"},
    {"name": "阿里DNS (备)", "ip": "223.6.6.6"},
    {"name": "腾讯DNS (主)", "ip": "119.29.29.29"},
    {"name": "腾讯DNS (备)", "ip": "182.254.116.116"},
    {"name": "Google", "ip": "8.8.8.8"},
    {"name": "Cloudflare", "ip": "1.1.1.1"},
    {"name": "114DNS", "ip": "114.114.114.114"},
    {"name": "百度DNS", "ip": "180.76.76.76"}
]

# ================= 核心逻辑类 =================
class NetBoosterApp:
    def __init__(self, root):
        self.root = root
        self.root.title("网络加速工具箱 (GitHub + DNS)")
        # 修改：调整为宽屏布局，以容纳右侧日志栏
        self.root.geometry("1000x700")
        self.root.configure(bg="#f0f2f5")

        # 样式设置
        style = ttk.Style()
        style.theme_use('clam')
        style.configure("TButton", font=("Microsoft YaHei", 10, "bold"), padding=6)
        style.configure("TLabel", background="#f0f2f5", font=("Microsoft YaHei", 10))
        style.configure("TFrame", background="#f0f2f5")
        
        # Treeview 样式
        style.configure("Treeview", font=("Consolas", 9), rowheight=25)
        style.configure("Treeview.Heading", font=("Microsoft YaHei", 9, "bold"))

        self.create_widgets()
        self.create_context_menu()
        
        # 初始化加载
        self.log("系统就绪。")
        self.log(f"Hosts 路径: {HOSTS_PATH}")
        self.refresh_current_dns_display()
        self.load_local_github_hosts()

        # === 自动操作 ===
        # 延时 500ms 后自动开始测速
        self.root.after(500, lambda: self.run_thread(lambda: self.smart_dns(auto_apply=False)))

    def create_widgets(self):
        # === 1. 主容器 (左右分栏) ===
        main_layout = tk.Frame(self.root, bg="#f0f2f5")
        main_layout.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # === 2. 左侧操作区 (带滚动条) ===
        left_panel = tk.Frame(main_layout, bg="#f0f2f5")
        left_panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 10))

        # 左侧滚动逻辑
        canvas = tk.Canvas(left_panel, bg="#f0f2f5", highlightthickness=0)
        scrollbar = ttk.Scrollbar(left_panel, orient="vertical", command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas)

        # 绑定重绘事件，确保 scrollable_frame 宽度跟随 canvas 变化
        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        # 在 canvas 中创建窗口，并保存 id 用于调整宽度
        canvas_frame = canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")

        # 这一步很关键：确保内部 frame 宽度填满 canvas
        def on_canvas_configure(event):
            canvas.itemconfig(canvas_frame, width=event.width)
        canvas.bind("<Configure>", on_canvas_configure)

        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # === 3. 右侧日志区 (固定宽度或比例) ===
        right_panel = tk.Frame(main_layout, bg="#f0f2f5", width=320)
        right_panel.pack(side=tk.RIGHT, fill=tk.BOTH, expand=False)
        right_panel.pack_propagate(False) # 固定宽度，不随内容收缩

        # ================= 左侧内容填充 =================

        # 标题
        title_label = tk.Label(scrollable_frame, text="🚀 网络加速助手", 
                               font=("Microsoft YaHei", 16, "bold"), bg="#f0f2f5", fg="#2c3e50")
        title_label.pack(pady=(0, 15))

        # --- 模块 1: GitHub ---
        gh_frame = tk.LabelFrame(scrollable_frame, text=" GitHub 修复 & 本地预览 ", font=("Microsoft YaHei", 11), bg="white", fg="#2980b9", padx=10, pady=10)
        gh_frame.pack(fill=tk.X, pady=10, padx=5)
        
        btn_update = tk.Button(gh_frame, text="一键更新 GitHub Hosts", bg="#27ae60", fg="white", 
                               font=("Microsoft YaHei", 10, "bold"), relief="flat", padx=15, pady=5,
                               command=lambda: self.run_thread(self.update_hosts))
        btn_update.pack(fill=tk.X, pady=(0, 10))

        tk.Label(gh_frame, text="本地 Hosts (仅显示 GitHub 相关条目):", bg="white", fg="#7f8c8d", font=("Microsoft YaHei", 9)).pack(anchor="w")
        self.hosts_text = scrolledtext.ScrolledText(gh_frame, height=8, font=("Consolas", 8), bg="#fdfefe", fg="#34495e")
        self.hosts_text.pack(fill=tk.X, pady=5)

        # --- 模块 2: DNS ---
        dns_frame = tk.LabelFrame(scrollable_frame, text=" DNS 优选 & 测速 ", font=("Microsoft YaHei", 11), bg="white", fg="#2980b9", padx=10, pady=10)
        dns_frame.pack(fill=tk.X, pady=10, padx=5)

        self.current_dns_var = tk.StringVar(value="正在获取...")
        curr_dns_lbl = tk.Label(dns_frame, textvariable=self.current_dns_var, bg="#ecf0f1", fg="#c0392b", font=("Consolas", 10, "bold"), padx=5, pady=5, relief="groove")
        curr_dns_lbl.pack(fill=tk.X, pady=(0, 10))

        btn_box = tk.Frame(dns_frame, bg="white")
        btn_box.pack(fill=tk.X, pady=(0,10))

        btn_dns = tk.Button(btn_box, text="测速并自动应用前两名", bg="#3498db", fg="white",
                            font=("Microsoft YaHei", 10, "bold"), relief="flat", padx=10, pady=5,
                            command=lambda: self.run_thread(lambda: self.smart_dns(auto_apply=True)))
        btn_dns.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))

        btn_reset = tk.Button(btn_box, text="恢复自动获取", bg="#e74c3c", fg="white",
                              font=("Microsoft YaHei", 10, "bold"), relief="flat", padx=10, pady=5,
                              command=lambda: self.run_thread(self.reset_dns))
        btn_reset.pack(side=tk.RIGHT, fill=tk.X, expand=True, padx=(5, 0))

        tk.Label(dns_frame, text="DNS 测速结果 (右键可手动设置):", bg="white", fg="#7f8c8d", font=("Microsoft YaHei", 9)).pack(anchor="w")
        columns = ("name", "ip", "latency")
        self.dns_tree = ttk.Treeview(dns_frame, columns=columns, show="headings", height=8)
        self.dns_tree.heading("name", text="服务商名称")
        self.dns_tree.heading("ip", text="IP地址")
        self.dns_tree.heading("latency", text="延迟 (ms)")
        
        self.dns_tree.column("name", width=120)
        self.dns_tree.column("ip", width=120)
        self.dns_tree.column("latency", width=80, anchor="center")
        self.dns_tree.pack(fill=tk.X, pady=5)

        # ================= 右侧内容填充 (日志) =================
        log_frame = ttk.LabelFrame(right_panel, text=" 运行日志 ")
        log_frame.pack(fill=tk.BOTH, expand=True)

        self.log_text = scrolledtext.ScrolledText(log_frame, font=("Consolas", 9), bg="#2c3e50", fg="#ecf0f1")
        self.log_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # 配置日志颜色标签
        self.log_text.tag_config("INFO", foreground="#ecf0f1")
        self.log_text.tag_config("SUCCESS", foreground="#2ecc71")
        self.log_text.tag_config("ERROR", foreground="#e74c3c")
        self.log_text.tag_config("WARN", foreground="#f1c40f")

    # ================= 右键菜单逻辑 =================
    def create_context_menu(self):
        self.context_menu = tk.Menu(self.root, tearoff=0)
        self.context_menu.add_command(label="★ 设为 主 DNS (Primary)", command=lambda: self.manual_set_dns("primary"))
        self.context_menu.add_command(label="☆ 设为 副 DNS (Secondary)", command=lambda: self.manual_set_dns("secondary"))
        
        self.dns_tree.bind("<Button-3>", self.show_context_menu)

    def show_context_menu(self, event):
        item = self.dns_tree.identify_row(event.y)
        if item:
            self.dns_tree.selection_set(item)
            self.context_menu.post(event.x_root, event.y_root)

    def manual_set_dns(self, mode):
        selected_item = self.dns_tree.selection()
        if not selected_item:
            return
        
        item_data = self.dns_tree.item(selected_item[0])
        dns_ip = item_data['values'][1]
        dns_name = item_data['values'][0]

        self.run_thread(lambda: self.apply_specific_dns(dns_ip, dns_name, mode))

    def apply_specific_dns(self, ip, name, mode):
        interface_name = self.get_active_interface()
        
        if mode == "primary":
            self.log(f"正在将 {name} ({ip}) 设为主 DNS...", "WARN")
            cmd = f'netsh interface ip set dns name="{interface_name}" source=static addr={ip}'
        else:
            self.log(f"正在将 {name} ({ip}) 设为副 DNS...", "WARN")
            cmd = f'netsh interface ip add dns name="{interface_name}" addr={ip} index=2'

        try:
            subprocess.run(cmd, shell=True, check=True, creationflags=0x08000000)
            self.log(f"设置成功: {name} ({ip})", "SUCCESS")
            self.flush_dns()
            self.root.after(1000, self.refresh_current_dns_display)
        except subprocess.CalledProcessError as e:
            self.log(f"设置失败。如果是设置副 DNS，请确保先设置主 DNS。", "ERROR")
            self.log(f"错误详情: {e}", "ERROR")

    # ================= 辅助函数 =================
    def log(self, msg, level="INFO"):
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.insert(tk.END, f"[{timestamp}] {msg}\n", level)
        self.log_text.see(tk.END)

    def run_thread(self, func):
        t = threading.Thread(target=func)
        t.daemon = True
        t.start()

    def is_admin(self):
        try:
            return ctypes.windll.shell32.IsUserAnAdmin()
        except:
            return False

    def get_active_interface(self):
        try:
            result = subprocess.run('netsh interface show interface', capture_output=True, text=True, encoding='gbk')
            lines = result.stdout.split('\n')
            for line in lines:
                if "已连接" in line or "Connected" in line:
                    parts = line.split()
                    if len(parts) >= 4:
                        return parts[-1] 
            return "WLAN" 
        except Exception as e:
            self.log(f"获取网卡失败: {e}", "ERROR")
            return "WLAN"

    def flush_dns(self):
        try:
            subprocess.run("ipconfig /flushdns", shell=True, stdout=subprocess.DEVNULL)
            self.log("DNS 缓存已刷新。", "SUCCESS")
        except:
            pass

    # ================= 功能逻辑: 读取 Hosts =================
    def load_local_github_hosts(self):
        if not os.path.exists(HOSTS_PATH):
            self.hosts_text.delete(1.0, tk.END)
            self.hosts_text.insert(tk.END, "未找到 Hosts 文件。")
            return

        try:
            with open(HOSTS_PATH, 'r', encoding='utf-8', errors='ignore') as f:
                lines = f.readlines()
            
            filtered_content = ""
            in_tag_block = False

            for line in lines:
                clean_line = line.strip()
                if TAG_START in clean_line:
                    in_tag_block = True
                    filtered_content += line
                    continue
                if TAG_END in clean_line:
                    in_tag_block = False
                    filtered_content += line
                    continue
                
                if in_tag_block or "github" in clean_line.lower():
                    if clean_line or in_tag_block:
                        filtered_content += line

            self.hosts_text.delete(1.0, tk.END)
            if filtered_content:
                self.hosts_text.insert(tk.END, filtered_content)
            else:
                self.hosts_text.insert(tk.END, "# 未在本地 Hosts 中找到 GitHub 相关条目。")
        except Exception as e:
            self.hosts_text.insert(tk.END, f"读取失败: {e}")

    # ================= 功能逻辑: 获取当前 DNS =================
    def refresh_current_dns_display(self):
        interface = self.get_active_interface()
        try:
            cmd = f'netsh interface ip show config name="{interface}"'
            result = subprocess.run(cmd, capture_output=True, text=True, encoding='gbk', shell=True)
            output = result.stdout
            
            dns_list = []
            capture_mode = False
            
            for line in output.split('\n'):
                line = line.strip()
                if "DNS" in line and ("服务器" in line or "Servers" in line):
                    capture_mode = True
                    parts = line.split(':')
                    if len(parts) > 1:
                        ip = parts[1].strip()
                        if ip: dns_list.append(ip)
                    continue
                
                if capture_mode:
                    if not line or ":" in line: 
                        capture_mode = False
                        continue
                    if re.match(r"^\d{1,3}\.", line):
                        dns_list.append(line)

            if dns_list:
                display_text = f"当前接口 [{interface}] DNS: " + " | ".join(dns_list)
            else:
                display_text = f"当前接口 [{interface}] DNS: 自动获取 (DHCP) 或 未知"
            
            self.current_dns_var.set(display_text)
            
        except Exception as e:
            self.current_dns_var.set(f"获取 DNS 失败: {e}")

    # ================= 功能逻辑: Update Hosts =================
    def update_hosts(self):
        self.log("正在准备更新 Hosts...", "WARN")
        content = ""
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
        
        for url in HOSTS_URLS:
            self.log(f"尝试从 {url} 下载...", "INFO")
            try:
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=10) as response:
                    data = response.read()
                    content = data.decode('utf-8')
                    if "# GitHub520" in content or "github" in content.lower():
                        self.log("下载成功！", "SUCCESS")
                        break
            except Exception as e:
                self.log(f"下载失败: {e}", "ERROR")
        
        if not content:
            self.log("所有源均下载失败，请检查网络。", "ERROR")
            return

        try:
            if os.path.exists(HOSTS_PATH):
                shutil.copy(HOSTS_PATH, HOSTS_PATH + ".bak")
                with open(HOSTS_PATH, 'r', encoding='utf-8', errors='ignore') as f:
                    old_content = f.read()
            else:
                old_content = ""
        except Exception as e:
            self.log(f"读取/备份 Hosts 失败: {e}", "ERROR")
            return

        pattern = re.compile(re.escape(TAG_START) + r".*?" + re.escape(TAG_END), re.DOTALL)
        clean_content = re.sub(pattern, "", old_content).strip()

        new_hosts_block = f"\n{TAG_START}\n# 更新时间: {datetime.now()}\n{content}\n{TAG_END}\n"
        final_content = clean_content + "\n" + new_hosts_block

        try:
            with open(HOSTS_PATH, 'w', encoding='utf-8') as f:
                f.write(final_content)
            self.log("Hosts 文件写入成功！", "SUCCESS")
            self.flush_dns()
            self.root.after(100, self.load_local_github_hosts)
        except Exception as e:
            self.log(f"写入 Hosts 失败 (是否被杀毒软件拦截?): {e}", "ERROR")

    # ================= 功能逻辑: Smart DNS =================
    def smart_dns(self, auto_apply=True):
        action_name = "自动测速" if not auto_apply else "测速及应用"
        self.log(f"开始 {action_name} (Ping)...", "WARN")
        
        for item in self.dns_tree.get_children():
            self.dns_tree.delete(item)

        results = []

        def ping_server(server_info):
            ip = server_info['ip']
            name = server_info['name']
            try:
                cmd = ["ping", "-n", "1", "-w", "1000", ip]
                start = time.time()
                proc = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000)
                end = time.time()
                
                if proc.returncode == 0:
                    latency = int((end - start) * 1000)
                    return (latency, ip, name)
                else:
                    return (9999, ip, name)
            except:
                return (9999, ip, name)

        lock = threading.Lock()
        
        def thread_task(server):
            res = ping_server(server)
            with lock:
                results.append(res)
                display_latency = f"{res[0]} ms" if res[0] < 9999 else "超时"
                self.dns_tree.insert("", "end", values=(res[2], res[1], display_latency))

        threads = []
        for server in DNS_SERVERS:
            t = threading.Thread(target=thread_task, args=(server,))
            threads.append(t)
            t.start()
        
        for t in threads:
            t.join()

        if not results:
            self.log("测速全部失败，请检查网络连接。", "ERROR")
            return

        for item in self.dns_tree.get_children():
            self.dns_tree.delete(item)

        results.sort(key=lambda x: x[0])
        
        for res in results:
            display_latency = f"{res[0]} ms" if res[0] < 9999 else "超时"
            self.dns_tree.insert("", "end", values=(res[2], res[1], display_latency))

        # 选取最优
        valid_results = [r for r in results if r[0] < 9999]
        if not valid_results:
             self.log("所有 DNS 均超时。", "ERROR")
             return

        best_dns1 = valid_results[0]
        best_dns2 = valid_results[1] if len(valid_results) > 1 else valid_results[0]

        self.log(f"测速完成。最优 DNS: {best_dns1[2]} ({best_dns1[1]})", "SUCCESS")
        
        if not auto_apply:
            self.log("✅ 自动测速已完成。右键点击列表可手动设置，或点击按钮应用最优。", "SUCCESS")
            return

        # 应用设置
        interface_name = self.get_active_interface()
        self.log(f"正在应用到网卡: {interface_name}...", "WARN")

        try:
            cmd1 = f'netsh interface ip set dns name="{interface_name}" source=static addr={best_dns1[1]}'
            subprocess.run(cmd1, shell=True, check=True, creationflags=0x08000000)
            
            cmd2 = f'netsh interface ip add dns name="{interface_name}" addr={best_dns2[1]} index=2'
            subprocess.run(cmd2, shell=True, creationflags=0x08000000)
            
            self.log("DNS 设置成功！", "SUCCESS")
            self.flush_dns()
            self.root.after(1000, self.refresh_current_dns_display)
        except subprocess.CalledProcessError:
            self.log(f"设置失败。未找到网卡 '{interface_name}' 或权限不足。", "ERROR")

    # ================= 功能逻辑: Reset DNS =================
    def reset_dns(self):
        interface_name = self.get_active_interface()
        if not messagebox.askyesno("确认", f"确定要将网卡 '{interface_name}' 恢复为自动获取 DNS 吗？"):
            return

        self.log(f"正在恢复自动获取 DNS (网卡: {interface_name})...", "WARN")
        try:
            cmd = f'netsh interface ip set dns name="{interface_name}" source=dhcp'
            subprocess.run(cmd, shell=True, check=True, creationflags=0x08000000)
            self.log("已恢复默认设置。", "SUCCESS")
            self.flush_dns()
            self.root.after(1000, self.refresh_current_dns_display)
        except:
            self.log("恢复失败，请手动检查网络设置。", "ERROR")

# ================= 主程序入口 =================
if __name__ == "__main__":
    if not ctypes.windll.shell32.IsUserAnAdmin():
        ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, __file__, None, 1)
        sys.exit()
    else:
        root = tk.Tk()
        app = NetBoosterApp(root)
        root.mainloop()

#!/usr/bin/env python3
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import json
import os
import subprocess
import threading
import signal
import atexit
import resource
from typing import Dict, Optional

class ShadowsocksClient:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Shadowsocks Client")
        self.root.geometry("600x500")
        self.root.resizable(True, True)
        
        self.config_file = "ss_config.json"
        self.ss_process = None
        self.http_process = None  # 保留兼容性
        self.http_proxy_instance = None  # 新的HTTP代理实例
        self.http_proxy_thread = None  # HTTP代理线程
        self.is_connected = False
        self.current_protocol = "socks5"
        
        # 设置清理处理程序
        self.setup_cleanup_handlers()
        
        # 检查系统资源
        self.check_system_resources()
        
        self.setup_gui()
        self.load_config()
        
    def setup_gui(self):
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)
        
        ttk.Label(main_frame, text="服务器地址:").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.server_var = tk.StringVar()
        ttk.Entry(main_frame, textvariable=self.server_var, width=40).grid(row=0, column=1, sticky=(tk.W, tk.E), pady=5)
        
        ttk.Label(main_frame, text="服务器端口:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.port_var = tk.StringVar()
        ttk.Entry(main_frame, textvariable=self.port_var, width=40).grid(row=1, column=1, sticky=(tk.W, tk.E), pady=5)
        
        ttk.Label(main_frame, text="密码:").grid(row=2, column=0, sticky=tk.W, pady=5)
        self.password_var = tk.StringVar()
        ttk.Entry(main_frame, textvariable=self.password_var, width=40, show="*").grid(row=2, column=1, sticky=(tk.W, tk.E), pady=5)
        
        ttk.Label(main_frame, text="加密方式:").grid(row=3, column=0, sticky=tk.W, pady=5)
        self.method_var = tk.StringVar()
        method_combo = ttk.Combobox(main_frame, textvariable=self.method_var, width=37)
        method_combo['values'] = ('aes-256-gcm', 'aes-256-cfb', 'aes-128-gcm', 'aes-128-cfb', 
                                  'chacha20-ietf-poly1305', 'chacha20-ietf', 'rc4-md5')
        method_combo.grid(row=3, column=1, sticky=(tk.W, tk.E), pady=5)
        method_combo.current(0)
        
        ttk.Label(main_frame, text="本地端口:").grid(row=4, column=0, sticky=tk.W, pady=5)
        self.local_port_var = tk.StringVar(value="1080")
        ttk.Entry(main_frame, textvariable=self.local_port_var, width=40).grid(row=4, column=1, sticky=(tk.W, tk.E), pady=5)
        
        ttk.Label(main_frame, text="本地地址:").grid(row=5, column=0, sticky=tk.W, pady=5)
        self.local_address_var = tk.StringVar(value="127.0.0.1")
        ttk.Entry(main_frame, textvariable=self.local_address_var, width=40).grid(row=5, column=1, sticky=(tk.W, tk.E), pady=5)
        
        ttk.Label(main_frame, text="代理协议:").grid(row=6, column=0, sticky=tk.W, pady=5)
        self.protocol_var = tk.StringVar(value="socks5")
        protocol_combo = ttk.Combobox(main_frame, textvariable=self.protocol_var, width=37, state="readonly")
        protocol_combo['values'] = ('socks5', 'http')
        protocol_combo.grid(row=6, column=1, sticky=(tk.W, tk.E), pady=5)
        protocol_combo.bind('<<ComboboxSelected>>', self.on_protocol_change)
        
        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=7, column=0, columnspan=2, pady=20)
        
        self.connect_button = ttk.Button(button_frame, text="连接", command=self.toggle_connection)
        self.connect_button.pack(side=tk.LEFT, padx=5)
        
        ttk.Button(button_frame, text="保存配置", command=self.save_config).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="加载配置", command=self.load_config_file).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="导出配置", command=self.export_config).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="系统检查", command=self.show_system_check).pack(side=tk.LEFT, padx=5)
        
        status_frame = ttk.LabelFrame(main_frame, text="状态", padding="10")
        status_frame.grid(row=8, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=10)
        status_frame.columnconfigure(0, weight=1)
        
        self.status_var = tk.StringVar(value="未连接")
        ttk.Label(status_frame, textvariable=self.status_var).grid(row=0, column=0, sticky=tk.W)
        
        log_frame = ttk.LabelFrame(main_frame, text="日志", padding="10")
        log_frame.grid(row=9, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), pady=10)
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        main_frame.rowconfigure(9, weight=1)
        
        self.log_text = tk.Text(log_frame, height=10, width=70)
        scrollbar = ttk.Scrollbar(log_frame, orient="vertical", command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=scrollbar.set)
        self.log_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        
        # 添加系统状态显示
        system_frame = ttk.LabelFrame(main_frame, text="系统状态", padding="5")
        system_frame.grid(row=10, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=5)
        
        self.system_status_var = tk.StringVar()
        ttk.Label(system_frame, textvariable=self.system_status_var, font=('TkDefaultFont', 8)).grid(row=0, column=0, sticky=tk.W)
        
        # 定期更新系统状态
        self.update_system_status()
        self.root.after(30000, self.update_system_status)  # 每30秒更新一次
        
    def log_message(self, message: str):
        self.log_text.insert(tk.END, f"{message}\n")
        self.log_text.see(tk.END)
        
    def get_config(self) -> Dict:
        return {
            "server": self.server_var.get(),
            "server_port": int(self.port_var.get()) if self.port_var.get().isdigit() else 8388,
            "password": self.password_var.get(),
            "method": self.method_var.get(),
            "local_address": self.local_address_var.get(),
            "local_port": int(self.local_port_var.get()) if self.local_port_var.get().isdigit() else 1080,
            "protocol": self.protocol_var.get()
        }
        
    def set_config(self, config: Dict):
        self.server_var.set(config.get("server", ""))
        self.port_var.set(str(config.get("server_port", 8388)))
        self.password_var.set(config.get("password", ""))
        self.method_var.set(config.get("method", "aes-256-gcm"))
        self.local_address_var.set(config.get("local_address", "127.0.0.1"))
        self.local_port_var.set(str(config.get("local_port", 1080)))
        self.protocol_var.set(config.get("protocol", "socks5"))
        
    def validate_config(self) -> bool:
        config = self.get_config()
        if not config["server"]:
            messagebox.showerror("错误", "请输入服务器地址")
            return False
        if not config["password"]:
            messagebox.showerror("错误", "请输入密码")
            return False
        if not (1 <= config["server_port"] <= 65535):
            messagebox.showerror("错误", "服务器端口必须在1-65535之间")
            return False
        if not (1 <= config["local_port"] <= 65535):
            messagebox.showerror("错误", "本地端口必须在1-65535之间")
            return False
        return True
        
    def save_config(self):
        try:
            config = self.get_config()
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=2, ensure_ascii=False)
            self.log_message("配置已保存到 ss_config.json")
            messagebox.showinfo("成功", "配置保存成功")
        except Exception as e:
            self.log_message(f"保存配置失败: {e}")
            messagebox.showerror("错误", f"保存配置失败: {e}")
            
    def load_config(self):
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                self.set_config(config)
                self.log_message("已加载配置文件")
        except Exception as e:
            self.log_message(f"加载配置失败: {e}")
            
    def load_config_file(self):
        file_path = filedialog.askopenfilename(
            title="选择配置文件",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )
        if file_path:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                self.set_config(config)
                self.log_message(f"已加载配置文件: {file_path}")
                messagebox.showinfo("成功", "配置文件加载成功")
            except Exception as e:
                self.log_message(f"加载配置文件失败: {e}")
                messagebox.showerror("错误", f"加载配置文件失败: {e}")
                
    def export_config(self):
        file_path = filedialog.asksaveasfilename(
            title="导出配置文件",
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")]
        )
        if file_path:
            try:
                config = self.get_config()
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(config, f, indent=2, ensure_ascii=False)
                self.log_message(f"配置已导出到: {file_path}")
                messagebox.showinfo("成功", "配置导出成功")
            except Exception as e:
                self.log_message(f"导出配置失败: {e}")
                messagebox.showerror("错误", f"导出配置失败: {e}")
                
    def on_protocol_change(self, event=None):
        protocol = self.protocol_var.get()
        if protocol == "http":
            default_port = "8080"
        else:
            default_port = "1080"
        
        if self.local_port_var.get() in ["1080", "8080"]:
            self.local_port_var.set(default_port)
            
        self.log_message(f"代理协议已切换到: {protocol.upper()}")
        
    def _start_connection_thread(self):
        """在后台线程中启动连接，避免阻塞UI"""
        try:
            success = self._do_start_shadowsocks()
            # 在主线程中更新UI
            self.root.after(0, lambda: self._connection_result_callback(success))
        except Exception as e:
            # 在主线程中处理错误
            self.root.after(0, lambda: self._connection_error_callback(str(e)))
    
    def _connection_result_callback(self, success):
        """连接结果回调，在主线程中执行"""
        if success:
            self.connect_button.config(text="断开连接", state="normal")
        else:
            self.connect_button.config(text="连接", state="normal")
            self.status_var.set("连接失败")
    
    def _connection_error_callback(self, error_msg):
        """连接错误回调，在主线程中执行"""
        self.log_message(f"启动失败: {error_msg}")
        messagebox.showerror("错误", f"启动失败: {error_msg}")
        self.is_connected = False
        self.status_var.set("连接失败")
        self.connect_button.config(text="连接", state="normal")
    
    def _do_start_shadowsocks(self):
        try:
            config = self.get_config()
            protocol = config["protocol"]
            
            if protocol == "http":
                # HTTP 模式：ss-local 使用不同端口，HTTP 代理使用用户指定端口
                socks_port = config["local_port"] + 1000  # 避免端口冲突
                http_port = config["local_port"]
                
                cmd = [
                    "ss-local",
                    "-s", config["server"],
                    "-p", str(config["server_port"]),
                    "-l", str(socks_port),
                    "-k", config["password"],
                    "-m", config["method"],
                    "-b", config["local_address"]
                ]
                
                self.root.after(0, lambda: self.log_message(f"启动 SOCKS5 后端在端口 {socks_port}"))
            else:
                # SOCKS5 模式：直接使用用户指定端口
                cmd = [
                    "ss-local",
                    "-s", config["server"],
                    "-p", str(config["server_port"]),
                    "-l", str(config["local_port"]),
                    "-k", config["password"],
                    "-m", config["method"],
                    "-b", config["local_address"]
                ]
            
            self.ss_process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                universal_newlines=True,
                encoding='utf-8',
                errors='replace'
            )
            
            # 等待 ss-local 启动
            import time
            time.sleep(1)
            
            # 检查 ss-local 是否启动成功
            if self.ss_process.poll() is not None:
                # 进程已退出，获取错误信息
                stdout, stderr = self.ss_process.communicate()
                error_msg = stderr or stdout or "ss-local 启动失败"
                self.root.after(0, lambda msg=error_msg: self.log_message(f"ss-local 启动失败: {msg}"))
                raise Exception(f"ss-local 启动失败: {error_msg}")
            
            if protocol == "http":
                # 启动 HTTP 代理
                if not self._start_http_proxy_threaded(http_port, socks_port):
                    # HTTP 代理启动失败，清理 ss-local
                    self.ss_process.terminate()
                    self.ss_process.wait()
                    self.ss_process = None
                    raise Exception("HTTP 代理启动失败")
            
            # 成功启动，更新状态
            self.is_connected = True
            self.current_protocol = protocol
            
            # 使用root.after确保UI更新在主线程中执行
            self.root.after(0, lambda: self.status_var.set(f"已连接 ({protocol.upper()})"))
            self.root.after(0, lambda: self.log_message(f"Shadowsocks 客户端已启动 ({protocol.upper()} 模式)"))
            self.root.after(0, lambda: self.log_message(f"本地代理: {config['local_address']}:{config['local_port']} ({protocol.upper()})"))
            
            # 启动监控线程
            threading.Thread(target=self.monitor_process, daemon=True).start()
        
            return True  # 返回成功状态
            
        except FileNotFoundError:
            self.root.after(0, lambda: self.log_message("错误: 未找到 ss-local 命令，请确保已安装 shadowsocks-libev"))
            raise Exception("未找到 ss-local 命令\n请安装 shadowsocks-libev:\nsudo apt-get install shadowsocks-libev")
        except Exception as e:
            # 清理已创建的进程
            if hasattr(self, 'ss_process') and self.ss_process:
                try:
                    self.ss_process.terminate()
                    self.ss_process.wait()
                    self.ss_process = None
                except:
                    pass
            raise e
            
    def _start_http_proxy_threaded(self, http_port: int, socks_port: int) -> bool:
        """线程安全版本的HTTP代理启动方法"""
        try:
            self.root.after(0, lambda: self.log_message("正在启动 HTTP 代理..."))
            
            # 直接导入并启动HTTP代理，而不是通过subprocess
            import simple_http_proxy
            
            # 创建HTTP代理实例
            self.http_proxy_instance = simple_http_proxy.SimpleHTTPProxy(http_port, socks_port)
            
            # 在单独线程中启动HTTP代理
            def run_http_proxy():
                try:
                    self.http_proxy_instance.start()
                except Exception as e:
                    self.root.after(0, lambda msg=str(e): self.log_message(f"HTTP代理线程异常: {msg}"))
            
            self.http_proxy_thread = threading.Thread(target=run_http_proxy, daemon=True)
            self.http_proxy_thread.start()
            
            # 等待一下确保启动
            import time
            time.sleep(1)
            
            # 检查代理是否正在运行
            if not self.http_proxy_instance.running:
                self.root.after(0, lambda: self.log_message("HTTP 代理启动失败"))
                return False
            
            self.root.after(0, lambda: self.log_message(f"HTTP 代理已启动在端口 {http_port}"))
            self.root.after(0, lambda: self.log_message(f"SOCKS5 后端端口: {socks_port}"))
            return True
            
        except Exception as e:
            error_msg = str(e)
            self.root.after(0, lambda msg=error_msg: self.log_message(f"启动 HTTP 代理失败: {msg}"))
            return False
    
    def start_http_proxy(self, http_port: int, socks_port: int) -> bool:
        try:
            self.log_message("正在启动 HTTP 代理...")
            
            # 直接导入并启动HTTP代理，而不是通过subprocess
            import simple_http_proxy
            import threading
            
            # 创建HTTP代理实例
            self.http_proxy_instance = simple_http_proxy.SimpleHTTPProxy(http_port, socks_port)
            
            # 在单独线程中启动HTTP代理
            def run_http_proxy():
                try:
                    self.http_proxy_instance.start()
                except Exception as e:
                    self.log_message(f"HTTP代理线程异常: {e}")
            
            self.http_proxy_thread = threading.Thread(target=run_http_proxy, daemon=True)
            self.http_proxy_thread.start()
            
            # 等待一下确保启动
            import time
            time.sleep(1)
            
            # 检查代理是否正在运行
            if not self.http_proxy_instance.running:
                self.log_message("HTTP 代理启动失败")
                return False
            
            self.log_message(f"HTTP 代理已启动在端口 {http_port}")
            self.log_message(f"SOCKS5 后端端口: {socks_port}")
            return True
            
        except Exception as e:
            self.log_message(f"启动 HTTP 代理失败: {e}")
            return False
    
    def _stop_connection_thread(self):
        """在后台线程中断开连接，避免阻塞UI"""
        try:
            success = self._do_stop_shadowsocks()
            # 在主线程中更新UI
            self.root.after(0, lambda: self._disconnection_result_callback(success))
        except Exception as e:
            # 在主线程中处理错误
            self.root.after(0, lambda: self._disconnection_error_callback(str(e)))
    
    def _disconnection_result_callback(self, success):
        """断开连接结果回调，在主线程中执行"""
        if success:
            self.is_connected = False
            self.status_var.set("未连接")
            self.connect_button.config(text="连接", state="normal")
            self.log_message("代理客户端已停止")
        else:
            # 即使失败，也要重置状态
            self.is_connected = False
            self.status_var.set("断开连接时出现错误")
            self.connect_button.config(text="连接", state="normal")
    
    def _disconnection_error_callback(self, error_msg):
        """断开连接错误回调，在主线程中执行"""
        self.log_message(f"断开连接时出错: {error_msg}")
        # 即使出错，也要重置状态
        self.is_connected = False
        self.status_var.set("断开连接时出现错误")
        self.connect_button.config(text="连接", state="normal")
    
    def _do_stop_shadowsocks(self):
        """执行实际的断开连接操作"""
        success = True
        
        # 停止shadowsocks进程
        if self.ss_process:
            try:
                self.ss_process.terminate()
                # 等待进程结束，避免僵尸进程
                self.ss_process.wait(timeout=3)  # 最多等待3秒
                self.ss_process = None
                self.root.after(0, lambda: self.log_message("Shadowsocks 进程已停止"))
            except subprocess.TimeoutExpired:
                # 如果进程不响应terminate，强制杀死
                try:
                    self.ss_process.kill()
                    self.ss_process.wait()
                    self.ss_process = None
                    self.root.after(0, lambda: self.log_message("Shadowsocks 进程已强制停止"))
                except Exception as e:
                    self.root.after(0, lambda msg=str(e): self.log_message(f"强制停止进程失败: {msg}"))
                    success = False
            except Exception as e:
                self.root.after(0, lambda msg=str(e): self.log_message(f"停止Shadowsocks进程时出错: {msg}"))
                success = False
            
        # 停止HTTP代理 - 改进的清理逻辑
        if hasattr(self, 'http_proxy_instance') and self.http_proxy_instance:
            try:
                self.http_proxy_instance.stop()
                # 强制清理连接池
                if hasattr(self.http_proxy_instance, 'socks_pool'):
                    self.http_proxy_instance.socks_pool.close_all()
                self.http_proxy_instance = None
                self.root.after(0, lambda: self.log_message("HTTP代理实例已停止"))
            except Exception as e:
                self.root.after(0, lambda msg=str(e): self.log_message(f"停止HTTP代理时出错: {msg}"))
                success = False
        
        # 等待HTTP代理线程结束
        if hasattr(self, 'http_proxy_thread') and self.http_proxy_thread:
            try:
                # 等待线程结束，最多3秒（比之前的5秒减少了等待时间）
                self.http_proxy_thread.join(timeout=3)
                if self.http_proxy_thread.is_alive():
                    self.root.after(0, lambda: self.log_message("警告: HTTP代理线程未能在3秒内正常结束，但不影响断开"))
                else:
                    self.root.after(0, lambda: self.log_message("HTTP代理线程已正常结束"))
            except Exception as e:
                self.root.after(0, lambda msg=str(e): self.log_message(f"等待HTTP代理线程结束时出错: {msg}"))
            finally:
                self.http_proxy_thread = None
        
        return success
    
    def stop_shadowsocks(self):
        """保持向后兼容的停止方法 - 现在使用线程版本"""
        # 立即更新UI状态
        self.connect_button.config(text="断开中...", state="disabled")
        self.status_var.set("正在断开连接...")
        
        # 在后台线程断开连接
        threading.Thread(target=self._stop_connection_thread, daemon=True).start()
        
    def monitor_process(self):
        if self.ss_process:
            for line in iter(self.ss_process.stderr.readline, ''):
                if line:
                    self.root.after(0, lambda l=line.strip(): self.log_message(f"SS: {l}"))
                    
            self.ss_process.wait()
            if self.is_connected:
                self.root.after(0, lambda: self.log_message("Shadowsocks 进程意外退出"))
                self.root.after(0, self.stop_shadowsocks)
    
    def monitor_http_process(self):
        if self.http_process:
            for line in iter(self.http_process.stdout.readline, ''):
                if line:
                    self.root.after(0, lambda l=line.strip(): self.log_message(f"HTTP: {l}"))
            
            for line in iter(self.http_process.stderr.readline, ''):
                if line:
                    self.root.after(0, lambda l=line.strip(): self.log_message(f"HTTP: {l}"))
                    
            self.http_process.wait()
            if self.is_connected and self.current_protocol == "http":
                self.root.after(0, lambda: self.log_message("HTTP 代理进程意外退出"))
                self.root.after(0, self.stop_shadowsocks)
                
    def toggle_connection(self):
        if not self.is_connected:
            if self.validate_config():
                # 立即更新UI状态
                self.connect_button.config(text="连接中...", state="disabled")
                self.status_var.set("正在连接...")
                
                # 在后台线程启动连接
                threading.Thread(target=self._start_connection_thread, daemon=True).start()
        else:
            self.stop_shadowsocks()
            
    def setup_cleanup_handlers(self):
        """设置清理处理程序"""
        def cleanup():
            if self.is_connected:
                try:
                    self.stop_shadowsocks()
                except:
                    pass
        
        # 注册atexit处理程序
        atexit.register(cleanup)
        
        # 信号处理程序
        def signal_handler(signum, frame):
            self.log_message(f"收到信号 {signum}，正在清理...")
            cleanup()
            os._exit(0)
        
        try:
            signal.signal(signal.SIGTERM, signal_handler)
            signal.signal(signal.SIGINT, signal_handler)
        except:
            pass  # 在某些环境中可能不支持信号处理
    
    def check_system_resources(self):
        """检查系统资源"""
        try:
            soft_limit, hard_limit = resource.getrlimit(resource.RLIMIT_NOFILE)
            if soft_limit < 16384:
                self.log_message(f"警告: 文件描述符限制较低 ({soft_limit})，可能影响5000并发性能")
                self.log_message("建议运行 python3 system_check.py 检查和优化系统配置")
        except:
            pass
    
    def update_system_status(self):
        """更新系统状态显示"""
        try:
            # 获取文件描述符使用情况
            pid = os.getpid()
            fd_count = len(os.listdir(f'/proc/{pid}/fd'))
            soft_limit, _ = resource.getrlimit(resource.RLIMIT_NOFILE)
            usage_percent = (fd_count / soft_limit) * 100
            
            status_text = f"FD使用: {fd_count}/{soft_limit} ({usage_percent:.1f}%)"
            
            # 如果连接了HTTP代理，显示代理统计信息
            if (self.is_connected and self.current_protocol == "http" and 
                self.http_proxy_instance and hasattr(self.http_proxy_instance, 'get_stats')):
                stats = self.http_proxy_instance.get_stats()
                status_text += f" | 活跃连接: {stats.get('active_connections', 0)}"
            
            self.system_status_var.set(status_text)
            
            # 如果使用率过高，发出警告
            if usage_percent > 80:
                self.log_message(f"警告: 文件描述符使用率过高 ({usage_percent:.1f}%)")
                
        except Exception as e:
            self.system_status_var.set(f"系统状态检查失败: {e}")
        
        # 每30秒更新一次
        self.root.after(30000, self.update_system_status)
    
    def show_system_check(self):
        """显示系统检查对话框"""
        dialog = tk.Toplevel(self.root)
        dialog.title("系统检查")
        dialog.geometry("500x400")
        dialog.resizable(True, True)
        
        # 创建文本框显示检查结果
        text_frame = ttk.Frame(dialog, padding="10")
        text_frame.pack(fill=tk.BOTH, expand=True)
        
        text_widget = tk.Text(text_frame, wrap=tk.WORD)
        scrollbar = ttk.Scrollbar(text_frame, orient="vertical", command=text_widget.yview)
        text_widget.configure(yscrollcommand=scrollbar.set)
        
        text_widget.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 执行系统检查并显示结果
        try:
            import system_check
            import io
            import contextlib
            
            # 捕获system_check的输出
            f = io.StringIO()
            with contextlib.redirect_stdout(f):
                system_check.main()
            output = f.getvalue()
            
            text_widget.insert(tk.END, output)
            
        except ImportError:
            text_widget.insert(tk.END, "system_check.py 模块未找到\n")
            text_widget.insert(tk.END, "请确保 system_check.py 文件存在于当前目录")
        except Exception as e:
            text_widget.insert(tk.END, f"系统检查失败: {e}")
        
        text_widget.config(state=tk.DISABLED)
        
        # 关闭按钮
        button_frame = ttk.Frame(dialog, padding="10")
        button_frame.pack(fill=tk.X)
        ttk.Button(button_frame, text="关闭", command=dialog.destroy).pack(side=tk.RIGHT)
    
    def on_closing(self):
        """程序关闭处理"""
        if self.is_connected:
            self.log_message("正在安全关闭连接...")
            try:
                # 直接调用阻塞版本的清理，因为程序即将退出
                self._do_stop_shadowsocks()
            except Exception as e:
                self.log_message(f"关闭时出错: {e}")
        
        # 强制清理资源
        try:
            if hasattr(self, 'http_proxy_instance') and self.http_proxy_instance:
                if hasattr(self.http_proxy_instance, 'socks_pool'):
                    self.http_proxy_instance.socks_pool.close_all()
        except:
            pass
        
        self.root.destroy()
        
    def run(self):
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        self.root.mainloop()

if __name__ == "__main__":
    app = ShadowsocksClient()
    app.run()
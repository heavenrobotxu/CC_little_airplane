#!/usr/bin/env python3
import socket
import threading
import sys
import signal
import time
import errno
import select
import queue
import logging
import resource
import os
import weakref
from threading import BoundedSemaphore, Lock, RLock, Event
from collections import defaultdict
from typing import Optional, Dict, Tuple, Set

# 设置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# 确保标准输出使用 UTF-8 编码
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')

def safe_print(message):
    """安全地打印消息，避免编码问题"""
    try:
        logger.info(message)
        print(message)
    except UnicodeEncodeError:
        logger.info(repr(message))
        print(repr(message))

class SOCKS5ConnectionPool:
    """SOCKS5连接池管理 - 改进版本，支持连接健康检查和自动清理"""
    def __init__(self, socks_port: int, max_pool_size: int = 50):
        self.socks_port = socks_port
        self.max_pool_size = max_pool_size
        self.pools: Dict[str, queue.Queue] = defaultdict(lambda: queue.Queue())
        self.pool_locks: Dict[str, Lock] = defaultdict(Lock)
        self.active_connections = 0
        self.connection_lock = Lock()
        self.running = True

        # 跟踪所有活跃的socket，用于泄漏检测
        self.all_sockets: Set[int] = set()  # 存储socket的fileno
        self.socket_create_time: Dict[int, float] = {}  # socket创建时间
        self.sockets_lock = Lock()

        # 连接池维护配置
        self.max_connection_age = 120  # 连接最大存活时间（秒）
        self.health_check_interval = 30  # 健康检查间隔
        self.last_health_check = time.time()

        # SOCKS5 后端健康状态
        self.socks5_healthy = True
        self.consecutive_failures = 0
        self.max_consecutive_failures = 10  # 连续失败阈值
        self.last_success_time = time.time()

        # 启动后台维护线程
        self._start_maintenance_thread()

    def _start_maintenance_thread(self):
        """启动后台维护线程"""
        def maintenance_loop():
            while self.running:
                try:
                    time.sleep(self.health_check_interval)
                    if self.running:
                        self._perform_maintenance()
                except Exception as e:
                    logger.error(f"连接池维护线程异常: {e}")

        maintenance_thread = threading.Thread(target=maintenance_loop, daemon=True, name="PoolMaintenance")
        maintenance_thread.start()

    def _perform_maintenance(self):
        """执行连接池维护"""
        now = time.time()
        cleaned = 0

        # 清理过期的池化连接
        for pool_key in list(self.pools.keys()):
            try:
                with self.pool_locks[pool_key]:
                    pool = self.pools[pool_key]
                    valid_connections = []

                    while not pool.empty():
                        try:
                            sock = pool.get_nowait()
                            fileno = sock.fileno() if sock else -1

                            # 检查连接是否过期
                            create_time = self.socket_create_time.get(fileno, 0)
                            if now - create_time > self.max_connection_age:
                                self._safe_close_socket(sock)
                                cleaned += 1
                                continue

                            # 检查连接是否有效
                            if self._is_socket_alive(sock):
                                valid_connections.append(sock)
                            else:
                                self._safe_close_socket(sock)
                                cleaned += 1
                        except queue.Empty:
                            break
                        except Exception as e:
                            logger.debug(f"维护检查异常: {e}")

                    # 将有效连接放回池中
                    for sock in valid_connections:
                        try:
                            pool.put_nowait(sock)
                        except queue.Full:
                            self._safe_close_socket(sock)
            except Exception as e:
                logger.error(f"清理池 {pool_key} 时出错: {e}")

        if cleaned > 0:
            logger.info(f"连接池维护：清理了 {cleaned} 个过期/无效连接")

        # 检查连接泄漏
        self._check_connection_leaks()

        # 检查 SOCKS5 后端健康状态
        if not self.socks5_healthy:
            if now - self.last_success_time > 60:
                logger.warning("SOCKS5后端持续不健康，尝试重置状态")
                self.socks5_healthy = True
                self.consecutive_failures = 0

    def _is_socket_alive(self, sock: socket.socket) -> bool:
        """检查socket是否仍然存活"""
        try:
            if not sock or sock.fileno() == -1:
                return False

            # 使用select检查是否有待读数据或错误
            sock.setblocking(False)
            try:
                ready = select.select([sock], [], [sock], 0)
                if ready[2]:  # 有错误
                    return False
                if ready[0]:  # 有数据可读 - 对于空闲连接来说可能是对端关闭
                    # 尝试读取，如果返回空数据则表示对端关闭
                    try:
                        data = sock.recv(1, socket.MSG_PEEK)
                        if not data:
                            return False
                    except:
                        return False
            finally:
                sock.setblocking(True)

            # 检查socket错误状态
            error = sock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
            return error == 0

        except Exception:
            return False

    def _check_connection_leaks(self):
        """检查连接泄漏"""
        with self.sockets_lock:
            now = time.time()
            leaked = []

            for fileno, create_time in list(self.socket_create_time.items()):
                # 如果连接存活超过10分钟，可能是泄漏
                if now - create_time > 600:
                    leaked.append(fileno)

            if leaked:
                logger.warning(f"检测到 {len(leaked)} 个可能泄漏的连接 (存活>10分钟)")

                # 清理泄漏记录（实际socket可能已关闭）
                for fileno in leaked:
                    self.socket_create_time.pop(fileno, None)
                    self.all_sockets.discard(fileno)

    def get_connection(self, host: str, port: int) -> Optional[socket.socket]:
        """从连接池获取或创建新的SOCKS5连接"""
        # 检查SOCKS5后端健康状态
        if not self.socks5_healthy and self.consecutive_failures >= self.max_consecutive_failures:
            logger.warning(f"SOCKS5后端不健康，拒绝新连接请求 (连续失败: {self.consecutive_failures})")
            return None

        pool_key = f"{host}:{port}"

        with self.pool_locks[pool_key]:
            pool = self.pools[pool_key]

            # 尝试从池中获取可用连接
            attempts = 0
            max_attempts = 3  # 最多尝试3次从池中获取

            while not pool.empty() and attempts < max_attempts:
                attempts += 1
                try:
                    sock = pool.get_nowait()

                    # 检查连接是否有效
                    if self._is_socket_alive(sock):
                        sock.settimeout(None)
                        return sock
                    else:
                        # 连接已失效，关闭并继续尝试
                        self._safe_close_socket(sock)
                        continue

                except queue.Empty:
                    break
                except Exception as e:
                    logger.debug(f"从池获取连接失败: {e}")
                    continue

        # 创建新连接
        return self._create_socks5_connection(host, port)

    def return_connection(self, host: str, port: int, sock: socket.socket):
        """将连接返回池中"""
        if not sock:
            return

        # 检查连接是否仍然有效
        if not self._is_socket_alive(sock):
            self._safe_close_socket(sock)
            return

        pool_key = f"{host}:{port}"

        with self.pool_locks[pool_key]:
            pool = self.pools[pool_key]
            if pool.qsize() < self.max_pool_size:
                try:
                    sock.settimeout(None)
                    pool.put_nowait(sock)
                    return
                except queue.Full:
                    pass

        # 池已满，关闭连接
        self._safe_close_socket(sock)

    def _create_socks5_connection(self, host: str, port: int) -> Optional[socket.socket]:
        """创建新的SOCKS5连接"""
        sock = None
        try:
            with self.connection_lock:
                if self.active_connections >= 5000:
                    logger.warning(f"连接数已达上限: {self.active_connections}")
                    return None
                self.active_connections += 1

            logger.debug(f"创建SOCKS5连接到 {host}:{port}")

            # 连接到 SOCKS5 代理
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(10)  # 连接超时10秒

            # 优化socket设置
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 131072)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 131072)

            # 设置TCP keepalive参数（Linux特有）
            try:
                sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPIDLE, 60)
                sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPINTVL, 10)
                sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPCNT, 3)
            except (AttributeError, OSError):
                pass  # 非Linux系统可能不支持

            # 记录socket
            with self.sockets_lock:
                fileno = sock.fileno()
                self.all_sockets.add(fileno)
                self.socket_create_time[fileno] = time.time()

            sock.connect(('127.0.0.1', self.socks_port))

            # SOCKS5 握手
            sock.send(b'\x05\x01\x00')
            response = sock.recv(2)
            if len(response) != 2 or response[0] != 5 or response[1] != 0:
                raise Exception(f"SOCKS5 握手失败: {response.hex() if response else 'no response'}")

            # 连接请求 - 优先使用域名
            host_bytes = host.encode('utf-8')
            if len(host_bytes) > 255:
                raise Exception(f"主机名过长: {host}")

            host_len = len(host_bytes).to_bytes(1, 'big')
            port_bytes = port.to_bytes(2, 'big')

            request = b'\x05\x01\x00\x03' + host_len + host_bytes + port_bytes
            sock.send(request)

            response = sock.recv(10)
            if len(response) < 2:
                raise Exception("SOCKS5 连接响应不完整")
            if response[0] != 5:
                raise Exception(f"SOCKS5 版本错误: {response[0]}")
            if response[1] != 0:
                error_codes = {
                    1: "一般性故障", 2: "不允许的连接", 3: "网络不可达",
                    4: "主机不可达", 5: "连接被拒绝", 6: "TTL过期",
                    7: "不支持的命令", 8: "不支持的地址类型"
                }
                error_msg = error_codes.get(response[1], f"未知错误代码: {response[1]}")
                raise Exception(f"SOCKS5 连接失败: {error_msg}")

            # 成功，更新健康状态
            self.socks5_healthy = True
            self.consecutive_failures = 0
            self.last_success_time = time.time()

            logger.debug(f"SOCKS5连接成功建立到 {host}:{port}")
            return sock

        except socket.timeout:
            logger.error(f"SOCKS5 连接超时: {host}:{port}")
            self._handle_connection_failure()
            if sock:
                self._safe_close_socket(sock)
            with self.connection_lock:
                if self.active_connections > 0:
                    self.active_connections -= 1
            return None

        except Exception as e:
            logger.error(f"SOCKS5 连接失败: {e}")
            self._handle_connection_failure()
            if sock:
                self._safe_close_socket(sock)
            with self.connection_lock:
                if self.active_connections > 0:
                    self.active_connections -= 1
            return None

    def _handle_connection_failure(self):
        """处理连接失败"""
        self.consecutive_failures += 1
        if self.consecutive_failures >= self.max_consecutive_failures:
            self.socks5_healthy = False
            logger.warning(f"SOCKS5后端标记为不健康 (连续失败: {self.consecutive_failures})")

    def _safe_close_socket(self, sock):
        """安全地关闭socket"""
        if not sock:
            return

        try:
            fileno = sock.fileno() if hasattr(sock, 'fileno') else -1

            # 从跟踪集合中移除
            if fileno != -1:
                with self.sockets_lock:
                    self.all_sockets.discard(fileno)
                    self.socket_create_time.pop(fileno, None)

            # 更新活跃连接计数
            with self.connection_lock:
                if self.active_connections > 0:
                    self.active_connections -= 1

            if fileno != -1:
                try:
                    sock.shutdown(socket.SHUT_RDWR)
                except (OSError, socket.error):
                    pass
                sock.close()
        except (OSError, socket.error):
            pass

    def close_all(self):
        """关闭所有连接"""
        self.running = False
        closed_count = 0

        for pool in self.pools.values():
            while not pool.empty():
                try:
                    sock = pool.get_nowait()
                    self._safe_close_socket(sock)
                    closed_count += 1
                except:
                    pass

        with self.connection_lock:
            logger.info(f"关闭了 {closed_count} 个池化连接")
            self.active_connections = 0

        with self.sockets_lock:
            self.all_sockets.clear()
            self.socket_create_time.clear()

        self.pools.clear()
        self.pool_locks.clear()

    def get_stats(self) -> Dict:
        """获取连接池统计信息"""
        with self.connection_lock:
            active = self.active_connections

        with self.sockets_lock:
            tracked = len(self.all_sockets)

        pool_size = sum(p.qsize() for p in self.pools.values())

        return {
            'active_connections': active,
            'tracked_sockets': tracked,
            'pooled_connections': pool_size,
            'socks5_healthy': self.socks5_healthy,
            'consecutive_failures': self.consecutive_failures
        }

class OptimizedHTTPProxy:
    """优化的HTTP代理服务器 - 改进版本，更好的连接管理和错误恢复"""
    def __init__(self, http_port: int, socks_port: int):
        self.http_port = http_port
        self.socks_port = socks_port
        self.running = True

        # 检查和设置系统资源限制
        self._check_and_adjust_limits()

        # 连接管理
        self.max_connections = min(5000, self._get_safe_fd_limit())
        self.connection_semaphore = BoundedSemaphore(self.max_connections)
        self.active_threads = set()
        self.threads_lock = RLock()

        # 活跃连接跟踪
        self.active_tunnels: Dict[int, Tuple[socket.socket, socket.socket, float]] = {}
        self.tunnels_lock = Lock()

        # 文件描述符监控
        self._fd_check_interval = 30
        self._last_fd_check = time.time()
        self._fd_warning_threshold = 0.85

        # SOCKS5连接池
        self.socks_pool = SOCKS5ConnectionPool(socks_port, max_pool_size=500)

        # 缓存配置 - 优化超时设置
        self.buffer_size = 131072  # 128KB
        self.socket_timeout = 120  # 降低到2分钟，减少资源占用
        self.relay_timeout = 30  # 转发超时30秒
        self.idle_timeout = 60  # 空闲超时60秒

        # 统计信息
        self.stats = {
            'total_connections': 0,
            'active_connections': 0,
            'total_bytes_transferred': 0,
            'connect_requests': 0,
            'http_requests': 0,
            'fd_count': 0,
            'fd_limit': self._get_fd_limit(),
            'connection_errors': 0,
            'socket_close_errors': 0,
            'tunnel_timeouts': 0,
            'tunnel_cleanup': 0
        }
        self.stats_lock = Lock()

        # 启动隧道清理线程
        self._start_tunnel_cleanup_thread()

    def _start_tunnel_cleanup_thread(self):
        """启动隧道清理线程"""
        def cleanup_loop():
            while self.running:
                try:
                    time.sleep(30)  # 每30秒检查一次
                    if self.running:
                        self._cleanup_stale_tunnels()
                except Exception as e:
                    logger.error(f"隧道清理线程异常: {e}")

        cleanup_thread = threading.Thread(target=cleanup_loop, daemon=True, name="TunnelCleanup")
        cleanup_thread.start()

    def _cleanup_stale_tunnels(self):
        """清理过期的隧道连接"""
        now = time.time()
        stale_tunnels = []

        with self.tunnels_lock:
            for tunnel_id, (client_sock, target_sock, start_time) in list(self.active_tunnels.items()):
                # 隧道存活超过10分钟，检查是否需要清理
                if now - start_time > 600:
                    stale_tunnels.append((tunnel_id, client_sock, target_sock))

        # 清理过期隧道
        for tunnel_id, client_sock, target_sock in stale_tunnels:
            try:
                logger.info(f"清理过期隧道 {tunnel_id}")
                self._safe_close_sockets([client_sock, target_sock])

                with self.tunnels_lock:
                    self.active_tunnels.pop(tunnel_id, None)

                with self.stats_lock:
                    self.stats['tunnel_cleanup'] += 1
            except Exception as e:
                logger.error(f"清理隧道 {tunnel_id} 失败: {e}")

    def _register_tunnel(self, client_sock: socket.socket, target_sock: socket.socket) -> int:
        """注册活跃隧道"""
        tunnel_id = id(client_sock)
        with self.tunnels_lock:
            self.active_tunnels[tunnel_id] = (client_sock, target_sock, time.time())
        return tunnel_id

    def _unregister_tunnel(self, tunnel_id: int):
        """注销隧道"""
        with self.tunnels_lock:
            self.active_tunnels.pop(tunnel_id, None)

    def _check_and_adjust_limits(self):
        """检查并调整系统资源限制"""
        try:
            # 获取当前文件描述符限制
            soft_limit, hard_limit = resource.getrlimit(resource.RLIMIT_NOFILE)
            logger.info(f"当前文件描述符限制: soft={soft_limit}, hard={hard_limit}")
            
            # 如果软限制太低，尝试提高支持5000并发
            recommended_soft = min(16384, hard_limit)  # 提高建议值支持5000并发
            if soft_limit < recommended_soft:
                try:
                    resource.setrlimit(resource.RLIMIT_NOFILE, (recommended_soft, hard_limit))
                    logger.info(f"已调整文件描述符软限制从 {soft_limit} 到 {recommended_soft}")
                except (ValueError, OSError) as e:
                    logger.warning(f"无法调整文件描述符限制: {e}")
            
        except Exception as e:
            logger.warning(f"检查系统资源限制失败: {e}")
    
    def _get_fd_limit(self) -> int:
        """获取文件描述符限制"""
        try:
            soft_limit, _ = resource.getrlimit(resource.RLIMIT_NOFILE)
            return soft_limit
        except:
            return 1024  # 默认值
    
    def _get_safe_fd_limit(self) -> int:
        """获取安全的文件描述符使用上限(预留一些给系统)"""
        fd_limit = self._get_fd_limit()
        # 为系统预留至少500个文件描述符，提高利用率支持5000并发
        safe_limit = max(5000, int(fd_limit * 0.8))  # 使用80%的限制，提高利用率
        logger.info(f"设置安全文件描述符限制: {safe_limit} (系统限制: {fd_limit})")
        return safe_limit
    
    def _check_fd_usage(self) -> bool:
        """检查文件描述符使用情况"""
        now = time.time()
        if now - self._last_fd_check < self._fd_check_interval:
            return True
        
        self._last_fd_check = now
        
        try:
            # 获取当前进程打开的文件描述符数量
            pid = os.getpid()
            fd_count = len(os.listdir(f'/proc/{pid}/fd'))
            fd_limit = self._get_fd_limit()
            
            with self.stats_lock:
                self.stats['fd_count'] = fd_count
                self.stats['fd_limit'] = fd_limit
            
            usage_ratio = fd_count / fd_limit
            
            if usage_ratio > self._fd_warning_threshold:
                logger.warning(f"文件描述符使用率过高: {fd_count}/{fd_limit} ({usage_ratio:.1%})")
                
                # 如果使用率超过90%，强制清理连接池
                if usage_ratio > 0.9:
                    logger.warning("文件描述符使用率超过90%，强制清理连接池")
                    self.socks_pool.close_all()
                    return False
                    
            return True
            
        except Exception as e:
            logger.error(f"检查文件描述符使用情况失败: {e}")
            return True
    
    def get_stats(self) -> dict:
        """获取统计信息 - 增强版"""
        with self.stats_lock:
            stats = self.stats.copy()

        # 实时更新FD使用情况
        try:
            pid = os.getpid()
            stats['fd_count'] = len(os.listdir(f'/proc/{pid}/fd'))
        except:
            pass

        # 添加连接池统计
        try:
            pool_stats = self.socks_pool.get_stats()
            stats['pool_active'] = pool_stats.get('active_connections', 0)
            stats['pool_size'] = pool_stats.get('pooled_connections', 0)
            stats['socks5_healthy'] = pool_stats.get('socks5_healthy', True)
            stats['socks5_failures'] = pool_stats.get('consecutive_failures', 0)
        except:
            pass

        # 添加隧道统计
        try:
            with self.tunnels_lock:
                stats['active_tunnels'] = len(self.active_tunnels)
        except:
            pass

        return stats
    
    def handle_connect(self, client_socket: socket.socket, host: str, port: int):
        """处理 HTTP CONNECT 方法 - 优化版本"""
        target_socket = None
        try:
            logger.debug(f"建立CONNECT隧道到 {host}:{port}")
            
            # 统计更新
            with self.stats_lock:
                self.stats['connect_requests'] += 1
            
            # 从连接池获取SOCKS5连接
            target_socket = self.socks_pool.get_connection(host, port)
            if not target_socket:
                logger.error(f"无法通过SOCKS5连接到 {host}:{port}")
                client_socket.send(b'HTTP/1.1 502 Bad Gateway\r\nConnection: close\r\n\r\n')
                return
            
            logger.debug(f"SOCKS5连接到 {host}:{port} 成功")
            
            # 优化socket设置
            try:
                client_socket.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
                client_socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                client_socket.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, self.buffer_size)
                client_socket.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, self.buffer_size)
                
                target_socket.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
                target_socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                target_socket.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, self.buffer_size)
                target_socket.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, self.buffer_size)
            except Exception as e:
                logger.warning(f"设置socket选项失败(非致命): {e}")
            
            # 发送成功响应 - 改进HTTP/1.1兼容性
            response = b'HTTP/1.1 200 Connection established\r\n\r\n'
            client_socket.send(response)
            logger.debug(f"CONNECT隧道建立成功，开始数据转发")
            
            # 开始高效数据转发
            self.efficient_relay_data(client_socket, target_socket, host, port)
            
        except Exception as e:
            logger.error(f"CONNECT 处理失败: {e}")
            try:
                error_response = b'HTTP/1.1 502 Bad Gateway\r\nConnection: close\r\n\r\n'
                client_socket.send(error_response)
            except:
                pass
        finally:
            # 不在这里关闭连接，由efficient_relay_data负责
            # 这里只做日志记录
            logger.debug(f"退出CONNECT处理函数")
            pass
    
    def handle_http_request(self, client_socket: socket.socket, request_line: str, headers: list, body: bytes) -> bool:
        """处理普通 HTTP 请求 - 优化版本"""
        target_socket = None
        try:
            # 统计更新
            with self.stats_lock:
                self.stats['http_requests'] += 1
            
            # 解析请求行
            parts = request_line.split(' ', 2)
            if len(parts) < 2:
                logger.warning(f"无效的请求行: {request_line}")
                client_socket.send(b'HTTP/1.1 400 Bad Request\r\nConnection: close\r\n\r\n')
                return False
            
            method = parts[0]
            url = parts[1]
            version = parts[2] if len(parts) > 2 else "HTTP/1.1"
            
            # 解析URL和主机
            host, port, path = self._parse_url(url, headers)
            if not host:
                logger.warning(f"无法解析主机: {url}")
                client_socket.send(b'HTTP/1.1 400 Bad Request\r\nConnection: close\r\n\r\n')
                return False
            
            logger.debug(f"处理HTTP请求: {method} {host}:{port}{path}")
            
            # 从连接池获取SOCKS5连接
            target_socket = self.socks_pool.get_connection(host, port)
            if not target_socket:
                logger.error(f"无法连接到 {host}:{port}")
                client_socket.send(b'HTTP/1.1 502 Bad Gateway\r\nConnection: close\r\n\r\n')
                return False
            
            # 重建请求 - 优化头部处理
            new_request = f"{method} {path} {version}\r\n"
            connection_close = False
            
            for header in headers:
                header_lower = header.lower()
                if header_lower.startswith('proxy-'):
                    continue  # 跳过代理头部
                if header_lower.startswith('connection:') and 'close' in header_lower:
                    connection_close = True
                new_request += header + "\r\n"
            
            # 添加Connection: close头部以简化连接管理
            if not any(h.lower().startswith('connection:') for h in headers):
                new_request += "Connection: close\r\n"
                connection_close = True
            
            new_request += "\r\n"
            
            # 发送请求
            try:
                target_socket.send(new_request.encode('utf-8', errors='replace'))
                if body:
                    target_socket.send(body)
            except Exception as e:
                logger.error(f"发送请求失败: {e}")
                return False
            
            # 转发响应
            success = self.forward_http_response_optimized(client_socket, target_socket)
            
            # 如果是持久连接且成功，返回True继续处理
            return success and not connection_close
            
        except Exception as e:
            logger.error(f"HTTP 请求处理失败: {e}")
            try:
                client_socket.send(b'HTTP/1.1 502 Bad Gateway\r\nConnection: close\r\n\r\n')
            except:
                pass
            return False
        finally:
            # target_socket 在响应转发后已关闭
            pass
    
    def _parse_url(self, url: str, headers: list) -> Tuple[Optional[str], int, str]:
        """解析URL获取host, port, path"""
        try:
            if url.startswith('http://'):
                url = url[7:]
                if '/' in url:
                    host_port, path = url.split('/', 1)
                    path = '/' + path
                else:
                    host_port = url
                    path = '/'
            else:
                # 相对路径，从 Host 头获取主机
                host_port = None
                for header in headers:
                    if header.lower().startswith('host:'):
                        host_port = header.split(':', 1)[1].strip()
                        break
                if not host_port:
                    return None, 0, url
                path = url
            
            # 解析主机和端口
            if ':' in host_port:
                try:
                    host, port_str = host_port.split(':', 1)
                    port = int(port_str)
                    return host, port, path
                except ValueError:
                    return None, 0, path
            else:
                return host_port, 80, path
                
        except Exception:
            return None, 0, url
    
    def forward_http_response_optimized(self, client_socket: socket.socket, target_socket: socket.socket) -> bool:
        """优化的HTTP响应转发"""
        try:
            # 使用更大的buffer读取响应头
            response_data = b''
            header_complete = False
            
            while not header_complete:
                try:
                    chunk = target_socket.recv(self.buffer_size)
                    if not chunk:
                        logger.warning("读取响应时连接关闭")
                        return False
                    
                    response_data += chunk
                    
                    # 检查是否包含完整的HTTP头
                    if b'\r\n\r\n' in response_data:
                        header_complete = True
                    elif len(response_data) > 1048576:  # 1MB limit for headers
                        logger.error("响应头过大")
                        return False
                        
                except socket.timeout:
                    logger.error("读取响应超时")
                    return False
                except Exception as e:
                    logger.error(f"读取响应失败: {e}")
                    return False
            
            if not response_data:
                return False
            
            # 解析响应头
            try:
                header_end = response_data.find(b'\r\n\r\n')
                headers_bytes = response_data[:header_end]
                body_start = response_data[header_end + 4:]
                
                headers_str = headers_bytes.decode('utf-8', errors='replace')
                content_length = None
                is_chunked = False
                
                for line in headers_str.split('\r\n'):
                    line_lower = line.lower()
                    if line_lower.startswith('content-length:'):
                        try:
                            content_length = int(line.split(':', 1)[1].strip())
                        except (ValueError, IndexError):
                            pass
                    elif line_lower.startswith('transfer-encoding:') and 'chunked' in line_lower:
                        is_chunked = True
                        
            except Exception as e:
                logger.error(f"解析响应头失败: {e}")
                return False
            
            # 发送响应头给客户端
            try:
                client_socket.send(response_data[:header_end + 4])
                
                # 处理响应体
                if is_chunked:
                    # Chunked 编码 - 简化处理
                    self._forward_chunked_response(client_socket, target_socket, body_start)
                elif content_length is not None:
                    # 有Content-Length
                    self._forward_content_length_response(client_socket, target_socket, body_start, content_length)
                else:
                    # 无明确长度，读到连接关闭
                    self._forward_until_close(client_socket, target_socket, body_start)
                
                # 更新统计
                with self.stats_lock:
                    self.stats['total_bytes_transferred'] += len(response_data)
                
                return True
                
            except Exception as e:
                logger.error(f"发送响应失败: {e}")
                return False
                
        except Exception as e:
            logger.error(f"转发HTTP响应失败: {e}")
            return False
        finally:
            if target_socket:
                self._safe_close_socket(target_socket)
    
    def _forward_content_length_response(self, client_socket: socket.socket, target_socket: socket.socket, 
                                       body_start: bytes, content_length: int):
        """转发有Content-Length的响应"""
        try:
            # 先发送已读取的body部分
            bytes_sent = len(body_start)
            if body_start:
                client_socket.send(body_start)
            
            # 继续读取剩余数据
            remaining = content_length - bytes_sent
            while remaining > 0:
                chunk_size = min(self.buffer_size, remaining)
                chunk = target_socket.recv(chunk_size)
                if not chunk:
                    break
                client_socket.send(chunk)
                remaining -= len(chunk)
                
                with self.stats_lock:
                    self.stats['total_bytes_transferred'] += len(chunk)
                    
        except Exception as e:
            logger.error(f"转发Content-Length响应失败: {e}")
    
    def _forward_chunked_response(self, client_socket: socket.socket, target_socket: socket.socket, body_start: bytes):
        """转发Chunked编码响应 - 简化版本"""
        try:
            # 先发送已读取的部分
            if body_start:
                client_socket.send(body_start)
                with self.stats_lock:
                    self.stats['total_bytes_transferred'] += len(body_start)
            
            # 简化处理：直接转发数据直到连接关闭
            while True:
                chunk = target_socket.recv(self.buffer_size)
                if not chunk:
                    break
                client_socket.send(chunk)
                with self.stats_lock:
                    self.stats['total_bytes_transferred'] += len(chunk)
                    
        except Exception as e:
            logger.error(f"转发Chunked响应失败: {e}")
    
    def _forward_until_close(self, client_socket: socket.socket, target_socket: socket.socket, body_start: bytes):
        """转发数据直到连接关闭"""
        try:
            # 先发送已读取的部分
            if body_start:
                client_socket.send(body_start)
                with self.stats_lock:
                    self.stats['total_bytes_transferred'] += len(body_start)
            
            # 转发剩余数据
            while True:
                chunk = target_socket.recv(self.buffer_size)
                if not chunk:
                    break
                client_socket.send(chunk)
                with self.stats_lock:
                    self.stats['total_bytes_transferred'] += len(chunk)
                    
        except Exception as e:
            logger.error(f"转发无限长度响应失败: {e}")

    def efficient_relay_data(self, client_socket: socket.socket, target_socket: socket.socket,
                           host: str, port: int):
        """高效的双向数据转发 - 用于CONNECT隧道，改进版本"""
        tunnel_id = None
        stop_event = Event()

        try:
            logger.debug(f"开始高效双向数据转发 {host}:{port}")

            # 注册隧道
            tunnel_id = self._register_tunnel(client_socket, target_socket)

            # 设置超时
            client_socket.settimeout(self.relay_timeout)
            target_socket.settimeout(self.relay_timeout)

            # 使用线程实现双向转发
            client_to_target_thread = threading.Thread(
                target=self._relay_direction,
                args=(client_socket, target_socket, "client->target", stop_event),
                daemon=True,
                name=f"Relay-C2T-{tunnel_id}"
            )
            target_to_client_thread = threading.Thread(
                target=self._relay_direction,
                args=(target_socket, client_socket, "target->client", stop_event),
                daemon=True,
                name=f"Relay-T2C-{tunnel_id}"
            )

            client_to_target_thread.start()
            target_to_client_thread.start()

            # 等待任意一个方向结束，然后通知另一方停止
            # 使用超时机制避免无限等待
            while client_to_target_thread.is_alive() and target_to_client_thread.is_alive():
                client_to_target_thread.join(timeout=1.0)
                if not self.running:
                    break

            # 通知所有转发线程停止
            stop_event.set()

            # 关闭socket以强制阻塞的recv/send返回
            try:
                client_socket.shutdown(socket.SHUT_RDWR)
            except:
                pass
            try:
                target_socket.shutdown(socket.SHUT_RDWR)
            except:
                pass

            # 等待线程结束（短超时）
            client_to_target_thread.join(timeout=2.0)
            target_to_client_thread.join(timeout=2.0)

            logger.debug(f"CONNECT隧道 {host}:{port} 转发结束")

        except Exception as e:
            logger.error(f"数据转发异常: {e}")
            stop_event.set()
        finally:
            # 注销隧道
            if tunnel_id:
                self._unregister_tunnel(tunnel_id)

            # 安全关闭连接
            logger.debug(f"清理CONNECT隧道连接 {host}:{port}")
            self._safe_close_sockets([client_socket, target_socket])

    def _relay_direction(self, src_socket: socket.socket, dst_socket: socket.socket,
                        direction: str, stop_event: Event):
        """单向数据转发 - 改进版本，支持停止事件"""
        total_bytes = 0
        consecutive_timeouts = 0
        max_consecutive_timeouts = 10  # 连续10次超时后退出

        try:
            while self.running and not stop_event.is_set():
                try:
                    # 检查是否应该停止
                    if stop_event.is_set():
                        break

                    data = src_socket.recv(self.buffer_size)
                    if not data:
                        logger.debug(f"{direction} 源连接关闭")
                        break

                    # 重置超时计数器
                    consecutive_timeouts = 0

                    # 确保全部数据发送
                    total_sent = 0
                    while total_sent < len(data) and not stop_event.is_set():
                        try:
                            sent = dst_socket.send(data[total_sent:])
                            if sent == 0:
                                logger.debug(f"{direction} 目标连接关闭")
                                stop_event.set()
                                return
                            total_sent += sent
                        except (BrokenPipeError, ConnectionResetError):
                            logger.debug(f"{direction} 目标连接已断开")
                            stop_event.set()
                            return
                        except Exception as e:
                            logger.debug(f"{direction} 发送失败: {e}")
                            stop_event.set()
                            return

                    total_bytes += len(data)

                except socket.timeout:
                    consecutive_timeouts += 1
                    if consecutive_timeouts >= max_consecutive_timeouts:
                        logger.debug(f"{direction} 连续超时 {consecutive_timeouts} 次，关闭连接")
                        with self.stats_lock:
                            self.stats['tunnel_timeouts'] += 1
                        break
                    continue

                except OSError as e:
                    if e.errno in [errno.EBADF, errno.ECONNRESET, errno.EPIPE, errno.ENOTCONN]:
                        logger.debug(f"{direction} 连接已断开 (errno: {e.errno})")
                    else:
                        logger.error(f"{direction} 转发错误: {e}")
                    break

                except Exception as e:
                    logger.error(f"{direction} 转发异常: {e}")
                    break

        except Exception as e:
            logger.error(f"{direction} 转发异常: {e}")
        finally:
            # 通知对方停止
            stop_event.set()

            # 更新统计
            if total_bytes > 0:
                with self.stats_lock:
                    self.stats['total_bytes_transferred'] += total_bytes
            logger.debug(f"{direction} 转发结束，总字节数: {total_bytes}")
    
    def parse_http_request_optimized(self, data: bytes) -> Tuple[Optional[str], Optional[list], Optional[bytes]]:
        """优化的HTTP请求解析"""
        try:
            # 使用二进制方式查找头部结束
            header_end = data.find(b'\r\n\r\n')
            if header_end == -1:
                logger.warning("未找到HTTP头部结束")
                return None, None, None
            
            # 分离头部和体部
            headers_bytes = data[:header_end]
            body = data[header_end + 4:] if len(data) > header_end + 4 else None
            
            # 解析头部
            try:
                headers_str = headers_bytes.decode('utf-8', errors='replace')
            except Exception:
                logger.error("解析HTTP头部编码失败")
                return None, None, None
            
            lines = headers_str.split('\r\n')
            if not lines or not lines[0].strip():
                logger.warning("收到空的HTTP请求")
                return None, None, None
                
            request_line = lines[0].strip()
            
            # 验证请求行格式
            if ' ' not in request_line:
                logger.warning(f"无效的HTTP请求行格式: {request_line}")
                return None, None, None
            
            # 解析头部行
            headers = [line for line in lines[1:] if line.strip()]
            
            return request_line, headers, body
            
        except Exception as e:
            logger.error(f"解析HTTP请求失败: {e}")
            return None, None, None
    
    def _safe_close_socket(self, sock):
        """安全地关闭单个socket"""
        try:
            if sock and hasattr(sock, 'fileno'):
                try:
                    if sock.fileno() != -1:
                        sock.shutdown(socket.SHUT_RDWR)
                except (OSError, socket.error):
                    pass  # socket可能已经关闭或不支持shutdown
                sock.close()
        except (OSError, socket.error) as e:
            with self.stats_lock:
                self.stats['socket_close_errors'] += 1
            logger.debug(f"关闭socket时出错: {e}")
    
    def _safe_close_sockets(self, sockets):
        """安全地关闭多个socket"""
        for sock in sockets:
            self._safe_close_socket(sock)
    
    def handle_client_optimized(self, client_socket: socket.socket):
        """优化的客户端连接处理 - 支持HTTP/1.1 Keep-Alive"""
        client_info = "unknown"
        try:
            client_info = client_socket.getpeername() if client_socket else "unknown"
        except:
            pass
        
        # 检查文件描述符使用情况
        if not self._check_fd_usage():
            logger.warning(f"文件描述符使用率过高，拒绝新连接 {client_info}")
            self._safe_close_socket(client_socket)
            with self.stats_lock:
                self.stats['connection_errors'] += 1
            return
        
        # 获取连接信号量
        if not self.connection_semaphore.acquire(blocking=False):
            logger.warning(f"连接数已达上限，拒绝连接 {client_info}")
            self._safe_close_socket(client_socket)
            with self.stats_lock:
                self.stats['connection_errors'] += 1
            return
        
        try:
            # 统计更新
            with self.stats_lock:
                self.stats['total_connections'] += 1
                self.stats['active_connections'] += 1
            
            # 线程管理
            current_thread = threading.current_thread()
            with self.threads_lock:
                self.active_threads.add(current_thread)
            
            try:
                # 优化socket设置
                client_socket.settimeout(self.socket_timeout)
                client_socket.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
                client_socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                client_socket.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, self.buffer_size)
                client_socket.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, self.buffer_size)
                
                logger.debug(f"新客户端连接: {client_info}")
                
                # HTTP/1.1 连接复用循环
                while self.running:
                    # 接收HTTP请求
                    request_data = self._receive_http_request(client_socket)
                    if not request_data:
                        logger.debug(f"客户端 {client_info} 关闭连接")
                        break
                    
                    # 解析请求
                    request_line, headers, body = self.parse_http_request_optimized(request_data)
                    if not request_line:
                        logger.warning(f"解析请求失败，关闭连接 {client_info}")
                        break
                    
                    logger.debug(f"收到请求: {request_line} 从 {client_info}")
                    
                    # 检查连接管理
                    keep_alive = self._should_keep_alive(headers)
                    
                    # 处理请求
                    parts = request_line.split(' ', 2)
                    if len(parts) < 2:
                        logger.warning(f"无效请求行: {request_line}")
                        self._send_error_response(client_socket, 400, "Bad Request")
                        break
                    
                    method = parts[0].upper()
                    
                    if method == 'CONNECT':
                        # HTTPS 隧道 - CONNECT会接管连接
                        host_port = parts[1]
                        if ':' not in host_port:
                            self._send_error_response(client_socket, 400, "Bad Request")
                            break
                        
                        try:
                            host, port = host_port.rsplit(':', 1)
                            port = int(port)
                            self.handle_connect(client_socket, host, port)
                            return  # CONNECT接管连接，不返回
                        except (ValueError, IndexError) as e:
                            logger.error(f"CONNECT请求解析失败: {e}")
                            self._send_error_response(client_socket, 400, "Bad Request")
                            break
                    else:
                        # 普通HTTP请求
                        success = self.handle_http_request(client_socket, request_line, headers, body)
                        
                        # 如果请求失败或不支持keep-alive，关闭连接
                        if not success or not keep_alive:
                            break
                        
                        logger.debug(f"保持连接 {client_info} 活跃")
                        
            except socket.timeout:
                logger.debug(f"客户端 {client_info} 超时")
            except Exception as e:
                logger.error(f"处理客户端 {client_info} 失败: {e}")
            finally:
                # 清理线程信息
                with self.threads_lock:
                    self.active_threads.discard(current_thread)
                
        finally:
            # 统计更新
            with self.stats_lock:
                self.stats['active_connections'] -= 1
            
            # 安全关闭连接
            self._safe_close_socket(client_socket)
            
            # 释放信号量
            self.connection_semaphore.release()
            logger.debug(f"客户端 {client_info} 连接已关闭")
    
    def _receive_http_request(self, client_socket: socket.socket) -> Optional[bytes]:
        """接收完整的HTTP请求"""
        try:
            data = b''
            while b'\r\n\r\n' not in data:
                chunk = client_socket.recv(self.buffer_size)
                if not chunk:
                    return None
                data += chunk
                
                # 防止请求过大
                if len(data) > 1048576:  # 1MB
                    logger.warning("请求过大")
                    return None
            
            return data
            
        except Exception as e:
            logger.error(f"接收HTTP请求失败: {e}")
            return None
    
    def _should_keep_alive(self, headers: list) -> bool:
        """判断是否应该保持连接活跃"""
        for header in headers:
            if header.lower().startswith('connection:'):
                connection_value = header.split(':', 1)[1].strip().lower()
                return 'keep-alive' in connection_value and 'close' not in connection_value
        
        # HTTP/1.1 默认保持连接
        return True
    
    def _send_error_response(self, client_socket: socket.socket, status_code: int, status_text: str):
        """发送错误响应"""
        try:
            response = f"HTTP/1.1 {status_code} {status_text}\r\nConnection: close\r\n\r\n"
            client_socket.send(response.encode('utf-8'))
        except Exception as e:
            logger.error(f"发送错误响应失败: {e}")
    
    def start(self):
        """启动代理服务器"""
        server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        
        try:
            server_socket.bind(('127.0.0.1', self.http_port))
            server_socket.listen(128)  # 大幅增加监听队列长度以支持高并发
            safe_print(f"HTTP 代理启动在端口 {self.http_port}，转发到 SOCKS5 端口 {self.socks_port}")
            safe_print(f"最大并发连接数: {self.max_connections}")
            
            while self.running:
                try:
                    client_socket, addr = server_socket.accept()
                    
                    # 为新连接设置socket选项
                    try:
                        client_socket.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
                        client_socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                        # 设置socket buffer大小 - 提高到128KB
                        client_socket.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, self.buffer_size)
                        client_socket.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, self.buffer_size)
                    except Exception as e:
                        safe_print(f"设置客户端socket选项失败(非致命): {e}")
                    
                    client_thread = threading.Thread(
                        target=self.handle_client_optimized,
                        args=(client_socket,),
                        name=f"Client-{addr[0]}:{addr[1]}"
                    )
                    client_thread.daemon = True
                    client_thread.start()
                except Exception as e:
                    if self.running:
                        safe_print(f"接受连接失败: {e}")
                        time.sleep(0.1)  # 短暂等待以避免忙循环
                        
        except Exception as e:
            safe_print(f"启动 HTTP 代理失败: {e}")
        finally:
            server_socket.close()
            # 等待所有活跃线程结束
            safe_print("等待活跃连接结束...")
            for thread in list(self.active_threads):
                if thread.is_alive():
                    thread.join(timeout=5)  # 最多等待5秒
    
    def stop(self):
        """停止代理服务器 - 改进版清理"""
        self.running = False
        safe_print(f"正在停止代理服务器，当前活跃连接: {len(self.active_threads)}")

        # 关闭所有活跃隧道
        try:
            with self.tunnels_lock:
                tunnel_count = len(self.active_tunnels)
                for tunnel_id, (client_sock, target_sock, _) in list(self.active_tunnels.items()):
                    try:
                        self._safe_close_sockets([client_sock, target_sock])
                    except:
                        pass
                self.active_tunnels.clear()
            if tunnel_count > 0:
                safe_print(f"已关闭 {tunnel_count} 个活跃隧道")
        except Exception as e:
            logger.error(f"关闭隧道时出错: {e}")

        # 关闭连接池
        try:
            self.socks_pool.close_all()
            safe_print("连接池已清理")
        except Exception as e:
            logger.error(f"清理连接池时出错: {e}")

# 为了向后兼容，保留旧类名作为别名
SimpleHTTPProxy = OptimizedHTTPProxy

def main():
    if len(sys.argv) != 3:
        safe_print("用法: python3 simple_http_proxy.py <http_port> <socks_port>")
        sys.exit(1)
    
    http_port = int(sys.argv[1])
    socks_port = int(sys.argv[2])
    
    proxy = OptimizedHTTPProxy(http_port, socks_port)
    
    def signal_handler(sig, frame):
        safe_print("正在停止 HTTP 代理...")
        proxy.stop()
        sys.exit(0)
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    try:
        proxy.start()
    except KeyboardInterrupt:
        safe_print("HTTP 代理已停止")

if __name__ == "__main__":
    main()
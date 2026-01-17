#!/usr/bin/env python3
import http.server
import socketserver
import urllib.request
import urllib.parse
import socket
import threading
import sys
import signal
from http.server import BaseHTTPRequestHandler

class ProxyHTTPRequestHandler(BaseHTTPRequestHandler):
    socks_port = None  # 类变量，由外部设置
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
    
    def do_GET(self):
        self.proxy_request()
    
    def do_POST(self):
        self.proxy_request()
    
    def do_CONNECT(self):
        self.handle_connect()
    
    def proxy_request(self):
        try:
            url = self.path
            if not url.startswith('http'):
                url = 'http://' + self.headers.get('Host', '') + url
            
            opener = urllib.request.build_opener(
                urllib.request.ProxyHandler({
                    'http': f'socks5://127.0.0.1:{self.socks_port}',
                    'https': f'socks5://127.0.0.1:{self.socks_port}'
                })
            )
            
            req = urllib.request.Request(url)
            for header, value in self.headers.items():
                if header.lower() not in ['host', 'connection']:
                    req.add_header(header, value)
            
            if self.command == 'POST':
                content_length = int(self.headers.get('Content-Length', 0))
                post_data = self.rfile.read(content_length)
                req.data = post_data
            
            response = opener.open(req)
            
            self.send_response(response.getcode())
            for header, value in response.headers.items():
                if header.lower() not in ['connection', 'transfer-encoding']:
                    self.send_header(header, value)
            self.end_headers()
            
            self.wfile.write(response.read())
            
        except Exception as e:
            self.send_error(500, str(e))
    
    def handle_connect(self):
        try:
            host, port = self.path.split(':')
            port = int(port)
            
            # 创建连接到 SOCKS5 代理的隧道
            try:
                import socks
                sock = socks.socksocket()
                sock.set_proxy(socks.SOCKS5, '127.0.0.1', self.socks_port)
                sock.connect((host, port))
            except ImportError:
                # 如果没有 PySocks，尝试简单的 socket 转发
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                # 直接连接到目标主机（这种情况下不通过代理）
                sock.connect((host, port))
            
            self.send_response(200, 'Connection Established')
            self.end_headers()
            
            import select
            client_socket = self.connection
            
            while True:
                ready_sockets, _, _ = select.select([client_socket, sock], [], [], 1)
                if not ready_sockets:
                    continue
                
                for ready_socket in ready_sockets:
                    if ready_socket is client_socket:
                        data = client_socket.recv(4096)
                        if not data:
                            return
                        sock.send(data)
                    elif ready_socket is sock:
                        data = sock.recv(4096)
                        if not data:
                            return
                        client_socket.send(data)
                        
        except Exception as e:
            self.send_error(500, str(e))
    
    def log_message(self, format, *args):
        pass

def create_proxy_handler(socks_port):
    ProxyHTTPRequestHandler.socks_port = socks_port
    return ProxyHTTPRequestHandler

def start_http_proxy(http_port, socks_port):
    handler_class = create_proxy_handler(socks_port)
    
    with socketserver.ThreadingTCPServer(('127.0.0.1', http_port), handler_class) as httpd:
        print(f"HTTP proxy started on port {http_port}, forwarding to SOCKS5 port {socks_port}")
        
        def signal_handler(sig, frame):
            print("Shutting down HTTP proxy...")
            httpd.shutdown()
            sys.exit(0)
        
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
        
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("HTTP proxy stopped")

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python3 http_proxy.py <http_port> <socks_port>")
        sys.exit(1)
    
    http_port = int(sys.argv[1])
    socks_port = int(sys.argv[2])
    
    start_http_proxy(http_port, socks_port)
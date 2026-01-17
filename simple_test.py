#!/usr/bin/env python3
import socket
import threading
import time

def create_mock_socks5_server():
    """创建一个模拟的SOCKS5服务器用于测试"""
    def handle_socks5_client(client_socket):
        try:
            # SOCKS5握手
            data = client_socket.recv(1024)
            if data[0:3] == b'\x05\x01\x00':
                client_socket.send(b'\x05\x00')  # 无认证
                
                # 连接请求
                data = client_socket.recv(1024)
                if data[0:4] == b'\x05\x01\x00\x01':  # IPv4连接
                    # 发送成功响应
                    client_socket.send(b'\x05\x00\x00\x01\x00\x00\x00\x00\x00\x00')
                    
                    # 创建到目标的连接
                    target_ip = socket.inet_ntoa(data[4:8])
                    target_port = int.from_bytes(data[8:10], 'big')
                    
                    print(f"SOCKS5: 连接到 {target_ip}:{target_port}")
                    
                    # 模拟连接到目标并转发数据
                    try:
                        target_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                        target_socket.connect((target_ip, target_port))
                        
                        # 简单的双向转发
                        while True:
                            ready = []
                            import select
                            ready_read, _, _ = select.select([client_socket, target_socket], [], [], 1)
                            
                            if client_socket in ready_read:
                                data = client_socket.recv(4096)
                                if not data:
                                    break
                                target_socket.send(data)
                                
                            if target_socket in ready_read:
                                data = target_socket.recv(4096)
                                if not data:
                                    break
                                client_socket.send(data)
                                
                        target_socket.close()
                    except Exception as e:
                        print(f"SOCKS5转发错误: {e}")
                        
        except Exception as e:
            print(f"SOCKS5处理错误: {e}")
        finally:
            client_socket.close()
    
    def run_socks5_server():
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind(('127.0.0.1', 1080))
        server.listen(5)
        print("模拟SOCKS5服务器启动在端口1080")
        
        while True:
            try:
                client, addr = server.accept()
                thread = threading.Thread(target=handle_socks5_client, args=(client,), daemon=True)
                thread.start()
            except:
                break
        server.close()
    
    return threading.Thread(target=run_socks5_server, daemon=True)

def create_test_web_server():
    """创建一个测试Web服务器"""
    def run_web_server():
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind(('127.0.0.1', 8888))
        server.listen(5)
        print("测试Web服务器启动在端口8888")
        
        while True:
            try:
                client, addr = server.accept()
                # 读取请求
                data = client.recv(4096)
                print(f"Web服务器收到请求: {data.decode()[:100]}")
                
                # 发送响应
                response = (
                    "HTTP/1.1 200 OK\r\n"
                    "Content-Type: text/plain\r\n"
                    "Content-Length: 20\r\n"
                    "\r\n"
                    "Hello from test web!"
                )
                client.send(response.encode())
                client.close()
            except:
                break
        server.close()
    
    return threading.Thread(target=run_web_server, daemon=True)

def test_http_proxy_simple():
    """简单测试HTTP代理"""
    # 启动模拟服务器
    socks5_thread = create_mock_socks5_server()
    web_thread = create_test_web_server()
    
    socks5_thread.start()
    web_thread.start()
    time.sleep(1)
    
    # 启动HTTP代理
    import simple_http_proxy
    proxy = simple_http_proxy.SimpleHTTPProxy(8080, 1080)
    proxy_thread = threading.Thread(target=proxy.start, daemon=True)
    proxy_thread.start()
    time.sleep(1)
    
    # 测试HTTP请求
    try:
        client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        client.connect(('127.0.0.1', 8080))
        
        # 发送HTTP请求
        request = (
            "GET http://127.0.0.1:8888/test HTTP/1.1\r\n"
            "Host: 127.0.0.1:8888\r\n"
            "Connection: close\r\n"
            "\r\n"
        )
        client.send(request.encode())
        
        # 接收响应
        response = b''
        while True:
            data = client.recv(4096)
            if not data:
                break
            response += data
        
        client.close()
        
        print(f"收到响应: {response.decode()}")
        
        if b"Hello from test web!" in response:
            print("✅ HTTP代理测试成功!")
            return True
        else:
            print("❌ HTTP代理响应内容错误")
            return False
            
    except Exception as e:
        print(f"❌ HTTP代理测试失败: {e}")
        return False
    finally:
        proxy.stop()

if __name__ == "__main__":
    print("开始简单HTTP代理测试...")
    if test_http_proxy_simple():
        print("🎉 测试通过!")
    else:
        print("❌ 测试失败!")
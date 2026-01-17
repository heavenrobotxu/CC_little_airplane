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
                        import select
                        while True:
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

def create_test_https_server():
    """创建一个测试HTTPS服务器（模拟）"""
    def run_https_server():
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind(('127.0.0.1', 8443))
        server.listen(5)
        print("测试HTTPS服务器启动在端口8443")
        
        while True:
            try:
                client, addr = server.accept()
                print(f"HTTPS服务器接收到连接: {addr}")
                
                # 模拟SSL握手响应
                data = client.recv(4096)
                print(f"HTTPS服务器收到数据: {len(data)} bytes")
                
                # 发送一个简单的响应
                response = b"HTTP/1.1 200 OK\r\nContent-Length: 12\r\n\r\nHTTPS works!"
                client.send(response)
                time.sleep(0.1)
                client.close()
            except Exception as e:
                print(f"HTTPS服务器错误: {e}")
                break
        server.close()
    
    return threading.Thread(target=run_https_server, daemon=True)

def test_https_proxy():
    """测试HTTPS代理（CONNECT方法）"""
    # 启动模拟服务器
    socks5_thread = create_mock_socks5_server()
    https_thread = create_test_https_server()
    
    socks5_thread.start()
    https_thread.start()
    time.sleep(1)
    
    # 启动HTTP代理
    import simple_http_proxy
    proxy = simple_http_proxy.SimpleHTTPProxy(8080, 1080)
    proxy_thread = threading.Thread(target=proxy.start, daemon=True)
    proxy_thread.start()
    time.sleep(1)
    
    # 测试HTTPS CONNECT请求
    try:
        client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        client.connect(('127.0.0.1', 8080))
        
        # 发送CONNECT请求
        connect_request = "CONNECT 127.0.0.1:8443 HTTP/1.1\r\nHost: 127.0.0.1:8443\r\n\r\n"
        client.send(connect_request.encode())
        
        # 接收CONNECT响应
        response = client.recv(4096)
        print(f"CONNECT响应: {response.decode()}")
        
        if b"200 Connection Established" in response:
            print("✅ CONNECT隧道建立成功")
            
            # 发送HTTP请求通过隧道
            http_request = "GET / HTTP/1.1\r\nHost: 127.0.0.1:8443\r\n\r\n"
            client.send(http_request.encode())
            
            # 接收响应
            response = client.recv(4096)
            print(f"隧道响应: {response.decode()}")
            
            if b"HTTPS works!" in response:
                print("✅ HTTPS代理测试成功!")
                return True
            else:
                print("❌ HTTPS响应内容错误")
                return False
        else:
            print("❌ CONNECT隧道建立失败")
            return False
            
    except Exception as e:
        print(f"❌ HTTPS代理测试失败: {e}")
        return False
    finally:
        try:
            client.close()
        except:
            pass
        proxy.stop()

if __name__ == "__main__":
    print("开始HTTPS代理测试...")
    if test_https_proxy():
        print("🎉 测试通过!")
    else:
        print("❌ 测试失败!")
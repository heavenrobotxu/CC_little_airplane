#!/usr/bin/env python3
import socket
import threading
import time
import ssl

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

def create_mock_git_server():
    """创建一个模拟的Git HTTPS服务器"""
    def handle_git_client(client_socket):
        try:
            print(f"Git服务器接收到连接")
            
            # 模拟TLS握手
            # 读取Client Hello
            data = client_socket.recv(4096)
            print(f"Git服务器收到TLS Client Hello: {len(data)} bytes")
            
            if len(data) > 0:
                # 发送Server Hello (简化的模拟)
                server_hello = (
                    b'\x16\x03\x03\x00\x4a' +  # TLS Handshake, version 3.3, length 74
                    b'\x02\x00\x00\x46' +      # Server Hello, length 70
                    b'\x03\x03' +               # Version 3.3
                    b'\x00' * 32 +              # Random (32 bytes)
                    b'\x00' +                   # Session ID length
                    b'\x00\x2f' +               # Cipher suite (TLS_RSA_WITH_AES_128_CBC_SHA)
                    b'\x00' +                   # Compression method
                    b'\x00\x0e' +               # Extensions length
                    b'\x00\x00\x00\x08\x00\x06\x00\x00\x03git\x00'  # Extension
                )
                client_socket.send(server_hello)
                print("Git服务器发送Server Hello")
                
                # 读取客户端后续数据
                time.sleep(0.1)
                data = client_socket.recv(4096)
                print(f"Git服务器收到后续数据: {len(data)} bytes")
                
                # 发送简单的HTTP响应（模拟TLS握手完成后的Git响应）
                response = (
                    b"HTTP/1.1 200 OK\r\n" +
                    b"Content-Type: application/x-git-upload-pack-advertisement\r\n" +
                    b"Content-Length: 50\r\n" +
                    b"\r\n" +
                    b"001e# service=git-upload-pack\n" +
                    b"0000" +
                    b"Mock Git Repository Response"
                )
                client_socket.send(response)
                print("Git服务器发送响应")
                
        except Exception as e:
            print(f"Git服务器错误: {e}")
        finally:
            client_socket.close()
    
    def run_git_server():
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind(('127.0.0.1', 9443))
        server.listen(5)
        print("模拟Git服务器启动在端口9443")
        
        while True:
            try:
                client, addr = server.accept()
                thread = threading.Thread(target=handle_git_client, args=(client,), daemon=True)
                thread.start()
            except:
                break
        server.close()
    
    return threading.Thread(target=run_git_server, daemon=True)

def test_git_like_https():
    """测试类似git的HTTPS连接"""
    # 启动模拟服务器
    socks5_thread = create_mock_socks5_server()
    git_thread = create_mock_git_server()
    
    socks5_thread.start()
    git_thread.start()
    time.sleep(1)
    
    # 启动HTTP代理
    import simple_http_proxy
    proxy = simple_http_proxy.SimpleHTTPProxy(8080, 1080)
    proxy_thread = threading.Thread(target=proxy.start, daemon=True)
    proxy_thread.start()
    time.sleep(1)
    
    success_count = 0
    total_tests = 3
    
    # 进行多次连接测试模拟git的行为
    for i in range(total_tests):
        try:
            print(f"\n=== 测试连接 {i+1}/{total_tests} ===")
            
            client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            client.settimeout(10)
            client.connect(('127.0.0.1', 8080))
            
            # 发送CONNECT请求
            connect_request = "CONNECT 127.0.0.1:9443 HTTP/1.1\r\nHost: 127.0.0.1:9443\r\n\r\n"
            client.send(connect_request.encode())
            
            # 接收CONNECT响应
            response = client.recv(4096)
            print(f"CONNECT响应: {response.decode()[:100]}")
            
            if b"200 Connection Established" in response:
                print("✅ CONNECT隧道建立成功")
                
                # 模拟TLS Client Hello
                client_hello = (
                    b'\x16\x03\x01\x00\xc4' +  # TLS Handshake, TLS 1.0, length 196
                    b'\x01\x00\x00\xc0' +      # Client Hello, length 192
                    b'\x03\x03' +               # Version TLS 1.2
                    b'\x00' * 32 +              # Random (32 bytes)
                    b'\x00' +                   # Session ID length
                    b'\x00\x02\x00\x2f' +       # Cipher suites length and suite
                    b'\x01\x00' +               # Compression methods
                    b'\x00\x69' +               # Extensions length
                    b'\x00\x00\x00\x0e\x00\x0c\x00\x00\x09localhost' +  # Server name extension
                    b'\x00' * 80                # Padding
                )
                client.send(client_hello)
                print("发送TLS Client Hello")
                
                # 接收Server Hello
                server_response = client.recv(4096)
                print(f"收到服务器响应: {len(server_response)} bytes")
                
                if len(server_response) > 0:
                    print("✅ TLS握手数据交换成功")
                    
                    # 发送后续TLS数据
                    client_key_exchange = b'\x16\x03\x03\x00\x46' + b'\x10' + b'\x00' * 69
                    client.send(client_key_exchange)
                    
                    # 接收最终响应
                    final_response = client.recv(4096)
                    print(f"收到最终响应: {len(final_response)} bytes")
                    
                    if b"Mock Git Repository" in final_response:
                        print("✅ Git模拟响应接收成功")
                        success_count += 1
                    else:
                        print("❌ Git响应内容错误")
                else:
                    print("❌ 未收到服务器响应")
            else:
                print("❌ CONNECT隧道建立失败")
                
        except Exception as e:
            print(f"❌ 连接测试失败: {e}")
        finally:
            try:
                client.close()
            except:
                pass
            time.sleep(0.5)  # 短暂间隔
    
    proxy.stop()
    
    print(f"\n=== 测试结果 ===")
    print(f"成功: {success_count}/{total_tests}")
    return success_count == total_tests

if __name__ == "__main__":
    print("开始Git风格的HTTPS代理测试...")
    if test_git_like_https():
        print("🎉 所有测试通过!")
    else:
        print("⚠️  部分测试失败")
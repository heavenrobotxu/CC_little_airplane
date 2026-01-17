#!/usr/bin/env python3
import socket
import threading
import time
import sys
import subprocess
import os

def test_socks5_proxy():
    """测试SOCKS5代理功能"""
    print("测试SOCKS5代理功能...")
    
    # 启动ss-local进程作为SOCKS5代理
    try:
        ss_cmd = [
            'ss-local',
            '-s', '127.0.0.1',  # 使用本地地址进行测试
            '-p', '1234',       # 假的服务器端口
            '-l', '1080',       # 本地SOCKS5端口
            '-k', 'testpassword',
            '-m', 'aes-256-gcm'
        ]
        
        # 使用nohup运行ss-local以避免输出干扰
        with open('/dev/null', 'w') as devnull:
            ss_process = subprocess.Popen(ss_cmd, stdout=devnull, stderr=devnull)
        
        time.sleep(2)  # 等待ss-local启动
        
        # 检查ss-local是否还在运行
        if ss_process.poll() is not None:
            print("❌ ss-local启动失败或立即退出")
            return False
        
        # 尝试连接SOCKS5代理
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(5)
            sock.connect(('127.0.0.1', 1080))
            sock.close()
            print("✅ SOCKS5代理端口可连接")
            result = True
        except Exception as e:
            print(f"❌ SOCKS5代理连接失败: {e}")
            result = False
        
        # 清理
        ss_process.terminate()
        ss_process.wait()
        return result
        
    except FileNotFoundError:
        print("❌ ss-local命令不存在，请安装shadowsocks-libev")
        return False
    except Exception as e:
        print(f"❌ SOCKS5测试失败: {e}")
        return False

def test_http_proxy():
    """测试HTTP代理功能"""
    print("测试HTTP代理功能...")
    
    try:
        # 创建一个简单的HTTP服务器作为目标
        from http.server import HTTPServer, BaseHTTPRequestHandler
        
        class TestHandler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header('Content-type', 'text/plain')
                self.end_headers()
                self.wfile.write(b'Hello from test server')
            
            def log_message(self, format, *args):
                pass  # 不输出日志
        
        # 启动测试HTTP服务器
        test_server = HTTPServer(('127.0.0.1', 8888), TestHandler)
        server_thread = threading.Thread(target=test_server.serve_forever, daemon=True)
        server_thread.start()
        
        time.sleep(1)
        
        # 启动HTTP代理
        import simple_http_proxy
        proxy = simple_http_proxy.SimpleHTTPProxy(8080, 1080)  # HTTP代理端口8080，转发到SOCKS5端口1080
        
        proxy_thread = threading.Thread(target=proxy.start, daemon=True)
        proxy_thread.start()
        
        time.sleep(2)
        
        # 测试HTTP代理连接
        try:
            import urllib.request
            
            # 配置代理
            proxy_handler = urllib.request.ProxyHandler({
                'http': 'http://127.0.0.1:8080',
                'https': 'http://127.0.0.1:8080'
            })
            opener = urllib.request.build_opener(proxy_handler)
            
            # 测试HTTP请求
            req = urllib.request.Request('http://127.0.0.1:8888')
            response = opener.open(req, timeout=10)
            content = response.read().decode()
            
            if 'Hello from test server' in content:
                print("✅ HTTP代理功能正常")
                result = True
            else:
                print("❌ HTTP代理返回内容错误")
                result = False
                
        except Exception as e:
            print(f"❌ HTTP代理测试失败: {e}")
            result = False
        
        # 清理
        proxy.stop()
        test_server.shutdown()
        return result
        
    except Exception as e:
        print(f"❌ HTTP代理测试异常: {e}")
        return False

def main():
    print("开始代理功能测试...")
    print("=" * 50)
    
    # 测试SOCKS5
    socks5_ok = test_socks5_proxy()
    print()
    
    # 测试HTTP代理
    http_ok = test_http_proxy()
    print()
    
    print("=" * 50)
    print("测试结果:")
    print(f"SOCKS5代理: {'✅ 正常' if socks5_ok else '❌ 失败'}")
    print(f"HTTP代理: {'✅ 正常' if http_ok else '❌ 失败'}")
    
    if socks5_ok and http_ok:
        print("🎉 所有测试通过!")
        return 0
    else:
        print("⚠️  部分测试失败")
        return 1

if __name__ == "__main__":
    sys.exit(main())
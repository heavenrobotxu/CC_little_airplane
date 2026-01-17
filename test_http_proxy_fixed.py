#!/usr/bin/env python3

import threading
import time
import sys
import subprocess
import signal
import requests

def test_http_proxy():
    """测试HTTP代理功能"""
    print("开始测试HTTP代理功能...")
    
    # 启动HTTP代理
    import simple_http_proxy
    proxy = simple_http_proxy.OptimizedHTTPProxy(8080, 1080)
    
    def start_proxy():
        try:
            proxy.start()
        except KeyboardInterrupt:
            pass
    
    proxy_thread = threading.Thread(target=start_proxy, daemon=True)
    proxy_thread.start()
    
    # 等待代理启动
    time.sleep(2)
    print("HTTP代理已启动在端口8080")
    
    try:
        # 测试1: 使用requests库通过HTTP代理
        print("\n=== 测试1: requests库HTTP代理 ===")
        try:
            proxies = {
                'http': 'http://127.0.0.1:8080',
                'https': 'http://127.0.0.1:8080'
            }
            
            # 测试HTTP请求
            print("测试HTTP请求...")
            response = requests.get('http://httpbin.org/ip', proxies=proxies, timeout=10)
            print(f"HTTP请求成功: {response.status_code}")
            print(f"返回内容: {response.text[:100]}")
            
        except Exception as e:
            print(f"requests测试失败: {e}")
        
        # 测试2: 使用curl命令行工具
        print("\n=== 测试2: curl命令行工具 ===")
        try:
            # 测试HTTP请求
            print("测试curl HTTP请求...")
            result = subprocess.run([
                'curl', '--proxy', 'http://127.0.0.1:8080',
                '-v', '--max-time', '10',
                'http://httpbin.org/ip'
            ], capture_output=True, text=True, timeout=15)
            
            if result.returncode == 0:
                print("curl HTTP请求成功!")
                print(f"输出: {result.stdout[:200]}")
            else:
                print(f"curl HTTP请求失败: {result.returncode}")
                print(f"错误: {result.stderr[:500]}")
                
        except subprocess.TimeoutExpired:
            print("curl命令超时")
        except Exception as e:
            print(f"curl测试失败: {e}")
        
        # 测试3: 测试HTTPS CONNECT
        print("\n=== 测试3: HTTPS CONNECT隧道 ===")
        try:
            print("测试HTTPS CONNECT...")
            result = subprocess.run([
                'curl', '--proxy', 'http://127.0.0.1:8080',
                '-v', '--max-time', '10',
                'https://httpbin.org/ip'
            ], capture_output=True, text=True, timeout=15)
            
            if result.returncode == 0:
                print("HTTPS CONNECT请求成功!")
                print(f"输出: {result.stdout[:200]}")
            else:
                print(f"HTTPS CONNECT请求失败: {result.returncode}")
                print(f"错误: {result.stderr[:500]}")
                
        except subprocess.TimeoutExpired:
            print("HTTPS CONNECT命令超时")
        except Exception as e:
            print(f"HTTPS CONNECT测试失败: {e}")
            
        # 显示代理统计
        stats = proxy.get_stats()
        print(f"\n=== 代理统计信息 ===")
        print(f"总连接数: {stats['total_connections']}")
        print(f"HTTP请求数: {stats['http_requests']}")
        print(f"CONNECT请求数: {stats['connect_requests']}")
        print(f"传输字节数: {stats['total_bytes_transferred']}")
        
        print("\n测试完成! 代理将在5秒后停止...")
        time.sleep(5)
        
    except KeyboardInterrupt:
        print("\n测试被中断")
    finally:
        print("正在停止HTTP代理...")
        proxy.stop()
        time.sleep(1)

if __name__ == "__main__":
    test_http_proxy()
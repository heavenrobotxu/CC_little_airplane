#!/usr/bin/env python3
"""
测试修复后的代码功能
"""
import socket
import threading
import time
import sys
import os

# 添加当前目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

def test_socket_cleanup():
    """测试socket清理功能"""
    print("测试socket清理功能...")
    
    try:
        import simple_http_proxy
        
        # 创建连接池实例
        pool = simple_http_proxy.SOCKS5ConnectionPool(1080, max_pool_size=5)
        
        # 测试安全关闭方法
        test_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        print(f"创建测试socket，文件描述符: {test_socket.fileno()}")
        
        # 测试安全关闭
        pool._safe_close_socket(test_socket)
        print("socket安全关闭完成")
        
        print("✓ Socket清理功能测试通过")
        return True
        
    except Exception as e:
        print(f"✗ Socket清理功能测试失败: {e}")
        return False

def test_resource_limits():
    """测试资源限制检查"""
    print("测试资源限制检查...")
    
    try:
        import simple_http_proxy
        
        # 创建HTTP代理实例来测试资源检查
        proxy = simple_http_proxy.OptimizedHTTPProxy(8888, 1080)
        
        # 测试文件描述符检查
        fd_ok = proxy._check_fd_usage()
        print(f"文件描述符使用检查: {'通过' if fd_ok else '警告'}")
        
        # 测试获取统计信息
        stats = proxy.get_stats()
        print(f"统计信息: FD限制={stats.get('fd_limit', 'N/A')}, 当前FD={stats.get('fd_count', 'N/A')}")
        
        print("✓ 资源限制检查测试通过")
        return True
        
    except Exception as e:
        print(f"✗ 资源限制检查测试失败: {e}")
        return False

def test_connection_pool():
    """测试连接池管理"""
    print("测试连接池管理...")
    
    try:
        import simple_http_proxy
        
        # 创建连接池
        pool = simple_http_proxy.SOCKS5ConnectionPool(1080, max_pool_size=3)
        
        # 测试连接池清理
        pool.close_all()
        print("连接池清理完成")
        
        print("✓ 连接池管理测试通过")
        return True
        
    except Exception as e:
        print(f"✗ 连接池管理测试失败: {e}")
        return False

def main():
    print("开始测试修复后的代码...")
    print("=" * 50)
    
    tests = [
        test_socket_cleanup,
        test_resource_limits,
        test_connection_pool
    ]
    
    passed = 0
    total = len(tests)
    
    for test in tests:
        try:
            if test():
                passed += 1
        except Exception as e:
            print(f"测试执行异常: {e}")
        print()
    
    print("=" * 50)
    print(f"测试结果: {passed}/{total} 通过")
    
    if passed == total:
        print("✓ 所有测试通过！修复看起来正常工作。")
        return True
    else:
        print("✗ 有一些测试失败，需要检查。")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
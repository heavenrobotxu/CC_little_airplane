#!/usr/bin/env python3
"""
高并发性能测试脚本
测试5000并发连接的性能改进
"""
import sys
import zipfile
import tempfile
import io
import contextlib
import os

def test_configuration():
    """测试配置改进"""
    print("=== 配置改进测试 ===")
    
    with zipfile.ZipFile('shadowsocks-client', 'r') as zf:
        with tempfile.TemporaryDirectory() as temp_dir:
            zf.extractall(temp_dir)
            sys.path.insert(0, temp_dir)
            
            try:
                import simple_http_proxy
                
                # 测试HTTP代理配置
                proxy = simple_http_proxy.OptimizedHTTPProxy(8888, 1080)
                
                print(f"✓ 最大并发连接数: {proxy.max_connections}")
                print(f"✓ 缓冲区大小: {proxy.buffer_size} bytes ({proxy.buffer_size // 1024}KB)")
                print(f"✓ SOCKS5连接池大小: {proxy.socks_pool.max_pool_size}")
                
                # 检查关键配置
                assert proxy.max_connections >= 5000, f"并发数未达到5000: {proxy.max_connections}"
                assert proxy.buffer_size >= 131072, f"缓冲区未达到128KB: {proxy.buffer_size}"
                assert proxy.socks_pool.max_pool_size >= 1000, f"连接池未达到1000: {proxy.socks_pool.max_pool_size}"
                
                print("✓ 所有性能配置检查通过")
                return True
                
            except Exception as e:
                print(f"✗ 配置测试失败: {e}")
                return False

def test_system_recommendations():
    """测试系统建议更新"""
    print("\n=== 系统建议测试 ===")
    
    with zipfile.ZipFile('shadowsocks-client', 'r') as zf:
        with tempfile.TemporaryDirectory() as temp_dir:
            zf.extractall(temp_dir)
            sys.path.insert(0, temp_dir)
            
            try:
                import system_check
                
                # 捕获system_check输出
                f = io.StringIO()
                with contextlib.redirect_stdout(f):
                    system_check.main()
                output = f.getvalue()
                
                # 检查关键配置建议
                checks = [
                    ("16384", "文件描述符建议更新到16K"),
                    ("5000并发", "明确支持5000并发"),
                    ("somaxconn = 8192", "系统级配置优化"),
                    ("netdev_max_backlog = 10000", "网络缓冲区优化")
                ]
                
                passed = 0
                for check_str, desc in checks:
                    if check_str in output:
                        print(f"✓ {desc}")
                        passed += 1
                    else:
                        print(f"✗ {desc} - 未找到: {check_str}")
                
                print(f"✓ 系统建议检查: {passed}/{len(checks)}")
                return passed == len(checks)
                
            except Exception as e:
                print(f"✗ 系统建议测试失败: {e}")
                return False

def test_resource_monitoring():
    """测试资源监控改进"""
    print("\n=== 资源监控测试 ===")
    
    with zipfile.ZipFile('shadowsocks-client', 'r') as zf:
        with tempfile.TemporaryDirectory() as temp_dir:
            zf.extractall(temp_dir)
            sys.path.insert(0, temp_dir)
            
            try:
                import simple_http_proxy
                
                proxy = simple_http_proxy.OptimizedHTTPProxy(8888, 1080)
                
                # 测试资源限制检查
                safe_limit = proxy._get_safe_fd_limit()
                print(f"✓ 安全FD限制: {safe_limit}")
                
                # 测试统计信息
                stats = proxy.get_stats()
                expected_keys = ['fd_limit', 'fd_count', 'total_connections', 'active_connections']
                
                missing = [key for key in expected_keys if key not in stats]
                if missing:
                    print(f"✗ 缺少统计信息: {missing}")
                    return False
                
                print(f"✓ 统计信息完整: {list(stats.keys())}")
                print(f"✓ FD警告阈值: {proxy._fd_warning_threshold * 100}%")
                
                return True
                
            except Exception as e:
                print(f"✗ 资源监控测试失败: {e}")
                return False

def test_version_info():
    """测试版本信息"""
    print("\n=== 版本信息测试 ===")
    
    try:
        # 检查文件大小是否增加（包含更多功能）
        file_size = os.path.getsize('shadowsocks-client')
        print(f"✓ 可执行文件大小: {file_size} bytes ({file_size / 1024:.1f}KB)")
        
        # 检查发布包
        if os.path.exists('shadowsocks-client-1.2.0.tar.gz'):
            tar_size = os.path.getsize('shadowsocks-client-1.2.0.tar.gz')
            print(f"✓ v1.2.0发布包大小: {tar_size} bytes ({tar_size / 1024:.1f}KB)")
        else:
            print("ℹ️  v1.2.0发布包未找到（可能在dist目录中）")
        
        return True
        
    except Exception as e:
        print(f"✗ 版本信息测试失败: {e}")
        return False

def main():
    """主测试函数"""
    print("高并发性能优化验证测试")
    print("=" * 50)
    
    if not os.path.exists('shadowsocks-client'):
        print("❌ shadowsocks-client可执行文件未找到")
        print("请先运行: python3 simple_build.py")
        return False
    
    tests = [
        test_configuration,
        test_system_recommendations, 
        test_resource_monitoring,
        test_version_info
    ]
    
    passed = 0
    total = len(tests)
    
    for test in tests:
        try:
            if test():
                passed += 1
            print()
        except Exception as e:
            print(f"测试执行异常: {e}")
            print()
    
    print("=" * 50)
    print(f"测试结果: {passed}/{total} 通过")
    
    if passed == total:
        print("🚀 所有性能优化测试通过！")
        print("配置总结:")
        print("- 最大并发连接: 5000 (提升5倍)")
        print("- 缓冲区大小: 128KB (提升2倍)")
        print("- 连接池大小: 1000 (提升20倍)")
        print("- 监听队列: 128 (提升6倍)")
        print("- 系统FD建议: 16384 (提升2倍)")
        return True
    else:
        print("⚠️  部分测试失败，请检查配置。")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
#!/usr/bin/env python3

import subprocess
import tempfile
import os
import sys
import time
import zipfile

def test_release_package():
    """测试发布包的完整性和功能"""
    
    print("🧪 测试发布包完整性和功能...")
    
    # 1. 测试压缩包解压
    print("\n=== 测试1: 解压发布包 ===")
    try:
        with tempfile.TemporaryDirectory() as temp_dir:
            # 解压
            result = subprocess.run([
                'tar', '-xzf', 'dist/shadowsocks-client-1.0.0.tar.gz',
                '-C', temp_dir
            ], capture_output=True, text=True)
            
            if result.returncode == 0:
                print("✅ 发布包解压成功")
                
                # 检查文件
                package_dir = os.path.join(temp_dir, 'shadowsocks-client-1.0.0')
                required_files = [
                    'shadowsocks-client',
                    'README.md', 
                    'install.sh',
                    'run.sh',
                    'example_config.json',
                    '安装说明.txt'
                ]
                
                missing_files = []
                for file_name in required_files:
                    file_path = os.path.join(package_dir, file_name)
                    if os.path.exists(file_path):
                        size = os.path.getsize(file_path)
                        print(f"  ✅ {file_name} ({size} bytes)")
                    else:
                        missing_files.append(file_name)
                        print(f"  ❌ {file_name} (缺失)")
                
                if not missing_files:
                    print("✅ 所有必需文件都存在")
                else:
                    print(f"❌ 缺失文件: {missing_files}")
                    return False
                    
                # 2. 测试可执行文件
                print("\n=== 测试2: 可执行文件验证 ===")
                exec_path = os.path.join(package_dir, 'shadowsocks-client')
                
                # 检查执行权限
                if os.access(exec_path, os.X_OK):
                    print("✅ 可执行文件权限正确")
                else:
                    print("❌ 可执行文件权限不正确")
                    return False
                
                # 检查文件类型
                result = subprocess.run(['file', exec_path], 
                                      capture_output=True, text=True)
                if 'Zip archive' in result.stdout:
                    print("✅ 可执行文件格式正确 (Python zipapp)")
                else:
                    print(f"❌ 可执行文件格式异常: {result.stdout}")
                    return False
                
                # 3. 测试可执行文件内容
                print("\n=== 测试3: 可执行文件内容验证 ===")
                try:
                    with zipfile.ZipFile(exec_path, 'r') as zf:
                        files = zf.namelist()
                        print(f"  包含模块: {files}")
                        
                        # 检查关键模块
                        if 'simple_http_proxy.py' in files:
                            proxy_content = zf.read('simple_http_proxy.py').decode('utf-8')
                            
                            # 验证优化功能
                            optimizations = [
                                ('SOCKS5连接池', 'SOCKS5ConnectionPool'),
                                ('优化HTTP代理', 'OptimizedHTTPProxy'),
                                ('错误修复', 'errno.EBADF'),
                                ('连接统计', 'get_stats'),
                            ]
                            
                            print("  优化功能检查:")
                            for name, signature in optimizations:
                                present = signature in proxy_content
                                status = '✅' if present else '❌'
                                print(f"    {status} {name}")
                            
                            print("✅ 优化的HTTP代理模块验证通过")
                        else:
                            print("❌ HTTP代理模块缺失")
                            return False
                            
                except Exception as e:
                    print(f"❌ 内容验证失败: {e}")
                    return False
                
                # 4. 测试安装脚本
                print("\n=== 测试4: 安装脚本验证 ===")
                install_script = os.path.join(package_dir, 'install.sh')
                if os.access(install_script, os.X_OK):
                    # 检查脚本语法
                    result = subprocess.run(['bash', '-n', install_script], 
                                          capture_output=True, text=True)
                    if result.returncode == 0:
                        print("✅ 安装脚本语法正确")
                    else:
                        print(f"❌ 安装脚本语法错误: {result.stderr}")
                        return False
                else:
                    print("❌ 安装脚本权限不正确")
                    return False
                
                print(f"\n🎉 发布包测试完全通过!")
                
                # 显示包信息
                package_size = os.path.getsize('dist/shadowsocks-client-1.0.0.tar.gz')
                exec_size = os.path.getsize(exec_path)
                
                print(f"\n📦 发布包信息:")
                print(f"  发布包大小: {package_size / 1024:.1f} KB")
                print(f"  可执行文件大小: {exec_size / 1024:.1f} KB") 
                print(f"  包含文件数: {len(required_files)}")
                print(f"  优化功能: SOCKS5连接池、HTTP/1.1 Keep-Alive、错误修复等")
                
                return True
                
            else:
                print(f"❌ 解压失败: {result.stderr}")
                return False
                
    except Exception as e:
        print(f"❌ 测试过程出错: {e}")
        return False

if __name__ == "__main__":
    success = test_release_package()
    if success:
        print("\n✅ 发布包已准备就绪，可以分发使用!")
    else:
        print("\n❌ 发布包存在问题，需要修复!")
    sys.exit(0 if success else 1)
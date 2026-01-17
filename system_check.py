#!/usr/bin/env python3
"""
系统资源检查和配置工具
用于检查和优化Shadowsocks客户端运行环境
"""
import os
import subprocess
import resource
import sys

def check_file_descriptor_limits():
    """检查文件描述符限制"""
    try:
        soft_limit, hard_limit = resource.getrlimit(resource.RLIMIT_NOFILE)
        print(f"当前文件描述符限制:")
        print(f"  软限制 (soft): {soft_limit}")
        print(f"  硬限制 (hard): {hard_limit}")
        
        # 获取当前使用量
        try:
            pid = os.getpid()
            fd_count = len(os.listdir(f'/proc/{pid}/fd'))
            print(f"  当前使用: {fd_count}")
            print(f"  使用率: {fd_count/soft_limit:.1%}")
        except:
            print("  无法获取当前使用量")
        
        # 建议 - 支持5000并发需要更高的限制
        recommended_soft = 16384  # 提高到16K支持5000并发
        if soft_limit < recommended_soft:
            print(f"\n建议将软限制提高到至少 {recommended_soft} 以支持5000并发连接")
            return False
        else:
            print("\n文件描述符限制看起来足够支持高并发")
            return True
            
    except Exception as e:
        print(f"检查文件描述符限制失败: {e}")
        return False

def check_system_limits():
    """检查系统限制"""
    print("=== 系统资源限制检查 ===")
    
    # 检查ulimit
    try:
        result = subprocess.run(['ulimit', '-n'], shell=True, capture_output=True, text=True)
        if result.returncode == 0:
            ulimit_n = result.stdout.strip()
            print(f"shell ulimit -n: {ulimit_n}")
        else:
            print("无法获取 ulimit -n")
    except:
        print("无法执行 ulimit 命令")
    
    # 检查系统级限制
    try:
        with open('/proc/sys/fs/file-max', 'r') as f:
            file_max = f.read().strip()
            print(f"系统最大文件数: {file_max}")
    except:
        print("无法读取系统最大文件数")
    
    # 检查网络相关设置
    try:
        with open('/proc/sys/net/core/somaxconn', 'r') as f:
            somaxconn = f.read().strip()
            print(f"最大socket连接队列: {somaxconn}")
    except:
        print("无法读取socket连接队列限制")

def suggest_optimizations():
    """提供优化建议"""
    print("\n=== 优化建议 ===")
    
    soft_limit, hard_limit = resource.getrlimit(resource.RLIMIT_NOFILE)
    
    if soft_limit < 16384:
        print("1. 提高文件描述符限制以支持5000并发:")
        print("   临时方式 (重启后失效):")
        print("   sudo sh -c 'echo \"* soft nofile 16384\" >> /etc/security/limits.conf'")
        print("   sudo sh -c 'echo \"* hard nofile 32768\" >> /etc/security/limits.conf'")
        print("   然后重新登录或重启")
        print()
        print("   或者在当前会话中运行:")
        print("   ulimit -n 16384")
        print()
    
    print("2. 系统优化配置以支持5000并发:")
    print("   # 编辑 /etc/sysctl.conf 添加以下内容:")
    print("   net.core.somaxconn = 8192")
    print("   net.core.netdev_max_backlog = 10000")
    print("   net.ipv4.tcp_max_syn_backlog = 8192")
    print("   net.ipv4.tcp_fin_timeout = 30")
    print("   net.ipv4.tcp_keepalive_time = 120")
    print()
    print("   # 然后运行: sudo sysctl -p")
    print()
    
    print("3. 运行时监控:")
    print("   # 监控文件描述符使用:")
    print("   watch 'lsof -p $(pgrep -f shadowsocks) | wc -l'")
    print("   # 或者:")
    print("   watch 'ls /proc/$(pgrep -f python3)/fd | wc -l'")

def auto_adjust_limits():
    """尝试自动调整限制"""
    print("\n=== 尝试自动调整 ===")
    
    try:
        soft_limit, hard_limit = resource.getrlimit(resource.RLIMIT_NOFILE)
        
        # 尝试提高软限制到硬限制
        recommended_soft = min(8192, hard_limit)
        
        if soft_limit < recommended_soft:
            try:
                resource.setrlimit(resource.RLIMIT_NOFILE, (recommended_soft, hard_limit))
                print(f"成功将软限制从 {soft_limit} 提高到 {recommended_soft}")
                return True
            except (ValueError, OSError) as e:
                print(f"无法自动调整限制: {e}")
                print("需要手动配置或使用sudo权限")
                return False
        else:
            print("当前限制已经足够")
            return True
            
    except Exception as e:
        print(f"调整限制时出错: {e}")
        return False

def main():
    print("Shadowsocks 客户端系统检查工具")
    print("=" * 40)
    
    # 检查文件描述符限制
    fd_ok = check_file_descriptor_limits()
    print()
    
    # 检查系统限制
    check_system_limits()
    print()
    
    # 如果需要，尝试自动调整
    if not fd_ok:
        auto_adjust_limits()
        print()
    
    # 提供优化建议
    suggest_optimizations()
    
    print("\n注意: 某些更改需要管理员权限，并且可能需要重新登录或重启系统才能生效。")

if __name__ == "__main__":
    main()
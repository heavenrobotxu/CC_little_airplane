# Shadowsocks Client v1.0.0 Release Notes

## 🚀 新功能
- **图形用户界面**: 基于 tkinter 的用户友好界面
- **双协议支持**: 支持 SOCKS5 和 HTTP 代理协议
- **配置管理**: 支持配置文件的保存、加载、导入和导出
- **状态监控**: 实时显示连接状态和日志信息
- **自动端口切换**: 协议切换时自动调整默认端口

## 🔧 技术特性
- **零依赖**: 仅使用 Python 标准库，无需额外安装包
- **单文件执行**: 打包成单个可执行文件，便于分发
- **跨进程通信**: HTTP 代理通过线程模式实现，性能更优
- **编码安全**: 完整的 UTF-8 编码支持，避免中文乱码
- **连接稳定**: 使用 select 模型和优化的 socket 配置

## 🛠️ 修复问题
- ✅ **修复编码问题**: 解决 HTTP 协议模式下的中文日志乱码
- ✅ **修复 HTTPS 连接**: 解决 SSL_ERROR_SYSCALL 错误
- ✅ **修复路径问题**: 解决打包后 "Not a directory" 错误
- ✅ **改进数据转发**: 使用 select 模型替代有问题的线程模式
- ✅ **优化 socket 配置**: 添加 TCP_NODELAY 和 SO_KEEPALIVE 选项
- ✅ **增强错误处理**: 详细的 SOCKS5 错误诊断和域名解析支持

## 📦 发布包内容
```
shadowsocks-client-1.0.0/
├── shadowsocks-client      # 主程序可执行文件 (9.8KB)
├── install.sh              # 系统安装脚本
├── run.sh                  # 简单启动脚本
├── README.md               # 详细说明文档
├── example_config.json     # 配置文件示例
└── 安装说明.txt            # 中文安装指南
```

## 🖥️ 系统要求
- **操作系统**: Ubuntu 18.04+ (或其他现代 Linux 发行版)
- **Python**: 3.6+ (通常系统自带)
- **依赖**: shadowsocks-libev (可通过 apt 安装)
- **桌面环境**: 支持 X11 的图形环境

## 🚀 快速开始
```bash
# 下载并解压
tar -xzf shadowsocks-client-1.0.0.tar.gz
cd shadowsocks-client-1.0.0

# 方法一：系统安装（推荐）
sudo ./install.sh

# 方法二：直接运行
./shadowsocks-client
```

## 📖 使用说明
1. 启动程序后配置 Shadowsocks 服务器信息
2. 选择代理协议（SOCKS5 或 HTTP）
3. 点击"连接"按钮建立代理
4. 配置系统或应用程序使用本地代理端口

## 🐛 已知问题
- 需要系统安装 shadowsocks-libev 包
- GUI 界面需要 X11 图形环境支持
- 暂不支持 Wayland 显示协议

## 🔄 升级说明
这是首个正式版本，包含所有核心功能和稳定性修复。

## 📞 技术支持
- 查看 README.md 获取详细使用说明
- 遇到问题请检查日志输出
- 确保 shadowsocks-libev 已正确安装

---
**发布日期**: 2025-08-03  
**包大小**: 14KB  
**文件哈希**: `ff94392cc652c4510be71be08991c63e57ea26d202963ee1b54f222b79ca7d62`  
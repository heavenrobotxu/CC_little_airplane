# 🚀 Shadowsocks Client v1.0.0

一个功能完整的 Shadowsocks 客户端，支持图形界面和双协议代理。

## ✨ 主要特性

🖥️ **图形用户界面** - 基于 tkinter 的直观操作界面  
🔄 **双协议支持** - 支持 SOCKS5 和 HTTP 代理模式  
📝 **配置管理** - 便捷的配置保存、加载和导入导出  
📊 **实时监控** - 连接状态和日志实时显示  
⚡ **高性能** - 优化的网络连接和数据转发  

## 🛠️ 重要修复

此版本包含多项关键修复，确保稳定性和兼容性：

- ✅ **编码问题修复** - 完全解决中文日志乱码问题
- ✅ **HTTPS 连接修复** - 修复 SSL_ERROR_SYSCALL 错误
- ✅ **路径问题修复** - 解决打包后的目录访问问题
- ✅ **连接稳定性** - 使用 select 模型优化数据转发
- ✅ **Socket 优化** - TCP_NODELAY 和 SO_KEEPALIVE 配置

## 📦 下载

| 文件 | 大小 | 说明 |
|------|------|------|
| [shadowsocks-client-1.0.0.tar.gz](https://github.com/yourusername/shadowsocks-client/releases/download/v1.0.0/shadowsocks-client-1.0.0.tar.gz) | 14KB | 完整发布包 |

**SHA256**: `ff94392cc652c4510be71be08991c63e57ea26d202963ee1b54f222b79ca7d62`

## 🖥️ 系统要求

- **OS**: Ubuntu 18.04+ 或其他现代 Linux 发行版
- **Python**: 3.6+ (系统自带)
- **依赖**: shadowsocks-libev
- **图形**: X11 桌面环境

## 🚀 安装使用

### 快速安装
```bash
# 下载并解压
wget https://github.com/yourusername/shadowsocks-client/releases/download/v1.0.0/shadowsocks-client-1.0.0.tar.gz
tar -xzf shadowsocks-client-1.0.0.tar.gz
cd shadowsocks-client-1.0.0

# 安装依赖
sudo apt-get install shadowsocks-libev

# 系统安装（推荐）
sudo ./install.sh

# 或直接运行
./shadowsocks-client
```

### 使用步骤
1. 配置 Shadowsocks 服务器信息
2. 选择代理协议（SOCKS5/HTTP）
3. 点击连接建立代理
4. 配置应用使用本地代理端口

## 📖 配置示例

```json
{
  "server": "your-server.com",
  "server_port": 8388,
  "password": "your-password",
  "method": "aes-256-gcm",
  "local_address": "127.0.0.1",
  "local_port": 1080,
  "protocol": "socks5"
}
```

## 🐛 故障排除

**常见问题：**
- 确保已安装 shadowsocks-libev: `sudo apt-get install shadowsocks-libev`
- 检查服务器配置是否正确
- 验证本地端口是否被占用
- 查看程序日志了解具体错误

**获取帮助：**
- 查看包内的 README.md 文件
- 检查 安装说明.txt 文件
- 提交 Issue 描述问题

## 🔄 更新日志

这是首个稳定版本，包含：
- 完整的图形用户界面
- 稳定的代理功能
- 全面的错误修复
- 优化的性能表现

---

**注意**: 本软件仅供学习和合法用途使用，请遵守当地法律法规。
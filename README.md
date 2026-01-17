# Shadowsocks Client GUI

一个基于 Python tkinter 的 Shadowsocks 客户端图形界面工具，适用于 Ubuntu 系统。

## 功能特性

- 图形化用户界面，易于使用
- **支持 SOCKS5 和 HTTP 两种代理协议**
- 支持从 JSON 配置文件加载服务器配置
- 支持通过 GUI 界面手动输入配置
- 配置文件导入/导出功能
- 实时连接状态显示和日志输出
- 支持多种加密方式
- 配置参数验证
- 协议切换时自动调整默认端口

## 系统要求

- Ubuntu 18.04 或更高版本
- Python 3.6 或更高版本（通常预装）
- shadowsocks-libev

## 安装依赖

```bash
# 安装 shadowsocks-libev
sudo apt-get update
sudo apt-get install shadowsocks-libev

# 确认安装成功
ss-local --help
```

## 使用方法

### 启动应用

```bash
python3 main.py
```

### 配置服务器

#### 方法一：通过 GUI 界面配置
1. 在界面中填写服务器信息：
   - 服务器地址
   - 服务器端口
   - 密码
   - 加密方式
   - 本地端口（SOCKS5 默认 1080，HTTP 默认 8080）
   - 本地地址（默认 127.0.0.1）
   - **代理协议（SOCKS5 或 HTTP）**

2. 点击"保存配置"保存到本地文件

#### 方法二：使用 JSON 配置文件
创建配置文件 `ss_config.json`：

```json
{
  "server": "your-server-ip",
  "server_port": 8388,
  "password": "your-password",
  "method": "aes-256-gcm",
  "local_address": "127.0.0.1",
  "local_port": 1080,
  "protocol": "socks5"
}
```

然后点击"加载配置"按钮加载配置文件。

### 连接和断开

1. 配置完成后，点击"连接"按钮启动代理
2. 连接成功后，根据选择的协议配置系统代理：
   - **SOCKS5**: `127.0.0.1:1080`（或你设置的端口）
   - **HTTP**: `127.0.0.1:8080`（或你设置的端口）
3. 点击"断开连接"停止代理

### 协议选择说明

- **SOCKS5**: 更通用的代理协议，支持所有类型的网络流量
- **HTTP**: 主要用于 HTTP/HTTPS 网页浏览，某些应用可能需要 HTTP 代理

### 支持的加密方式

- aes-256-gcm（推荐）
- aes-256-cfb
- aes-128-gcm
- aes-128-cfb
- chacha20-ietf-poly1305
- chacha20-ietf
- rc4-md5

## 配置文件格式

```json
{
  "server": "服务器IP地址",
  "server_port": 服务器端口号,
  "password": "服务器密码",
  "method": "加密方式",
  "local_address": "本地绑定地址",
  "local_port": 本地端口号,
  "protocol": "代理协议(socks5|http)"
}
```

## 故障排除

### 常见问题

1. **提示找不到 ss-local 命令**
   ```bash
   sudo apt-get install shadowsocks-libev
   ```

2. **连接失败**
   - 检查服务器地址、端口、密码是否正确
   - 检查网络连接
   - 查看日志输出中的错误信息

3. **本地端口被占用**
   - 更改本地端口号
   - 或者停止占用该端口的其他程序

4. **HTTP 代理连接问题**
   - HTTP 模式使用两个端口：用户指定端口(HTTP) + 用户端口+1000(SOCKS5后端)
   - 确保两个端口都没有被占用
   - 查看日志中的详细错误信息

### 系统代理设置

连接成功后，需要配置系统代理：

**Ubuntu 系统代理设置：**

*SOCKS5 代理：*
1. 打开 Settings → Network → Network Proxy
2. 选择 Manual
3. SOCKS Host: 127.0.0.1
4. Port: 1080（或你设置的本地端口）

*HTTP 代理：*
1. 打开 Settings → Network → Network Proxy
2. 选择 Manual
3. HTTP Proxy: 127.0.0.1
4. Port: 8080（或你设置的本地端口）
5. HTTPS Proxy: 127.0.0.1
6. Port: 8080（或你设置的本地端口）

**浏览器代理设置（以 Firefox 为例）：**

*SOCKS5 代理：*
1. Preferences → Network Settings
2. Manual proxy configuration
3. SOCKS Host: 127.0.0.1, Port: 1080
4. 选择 SOCKS v5

*HTTP 代理：*
1. Preferences → Network Settings
2. Manual proxy configuration
3. HTTP Proxy: 127.0.0.1, Port: 8080
4. SSL Proxy: 127.0.0.1, Port: 8080

## 安全说明

- 请确保从可信来源获取服务器配置
- 建议使用强加密方式如 aes-256-gcm
- 不要在不安全的网络环境中传输配置文件
- 定期更新密码

## 许可证

本项目仅供学习和合法使用，请遵守当地法律法规。
#!/bin/bash

# Shadowsocks Client 安装脚本

INSTALL_DIR="/usr/local/bin"
EXECUTABLE_NAME="shadowsocks-client"
DESKTOP_FILE="shadowsocks-client.desktop"

echo "Shadowsocks Client 安装程序"
echo "=========================="

# 检查是否以 root 权限运行
if [ "$EUID" -ne 0 ]; then
    echo "请使用 sudo 运行此脚本："
    echo "sudo $0"
    exit 1
fi

# 检查可执行文件是否存在
if [ ! -f "$EXECUTABLE_NAME" ]; then
    echo "错误: 找不到可执行文件 $EXECUTABLE_NAME"
    echo "请先运行构建脚本: python3 simple_build.py"
    exit 1
fi

# 安装系统依赖
echo "正在安装系统依赖..."
apt-get update
apt-get install -y shadowsocks-libev python3 python3-tk

# 复制可执行文件
echo "正在安装 $EXECUTABLE_NAME 到 $INSTALL_DIR..."
cp "$EXECUTABLE_NAME" "$INSTALL_DIR/"
chmod +x "$INSTALL_DIR/$EXECUTABLE_NAME"

# 创建桌面文件
echo "正在创建桌面快捷方式..."
cat > "/usr/share/applications/$DESKTOP_FILE" << EOF
[Desktop Entry]
Version=1.0
Type=Application
Name=Shadowsocks Client
Comment=Shadowsocks 客户端 - 支持 SOCKS5 和 HTTP 代理
Exec=$INSTALL_DIR/$EXECUTABLE_NAME
Icon=network-vpn
Terminal=false
Categories=Network;Security;
Keywords=shadowsocks;proxy;vpn;socks5;http;
StartupNotify=true
EOF

# 更新桌面数据库
if command -v update-desktop-database &> /dev/null; then
    update-desktop-database /usr/share/applications/
fi

echo ""
echo "✅ 安装完成！"
echo ""
echo "启动方法："
echo "1. 命令行: shadowsocks-client"
echo "2. 图形界面: 在应用菜单中查找 'Shadowsocks Client'"
echo ""
echo "卸载方法："
echo "sudo rm $INSTALL_DIR/$EXECUTABLE_NAME"
echo "sudo rm /usr/share/applications/$DESKTOP_FILE"
echo ""
echo "注意: 请确保已正确配置 Shadowsocks 服务器信息"
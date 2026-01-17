#!/bin/bash

# Shadowsocks Client 一键部署脚本
# 用于快速在新系统上部署和安装

set -e

VERSION="1.0.0"
PACKAGE_NAME="shadowsocks-client-${VERSION}"
INSTALL_DIR="/opt/shadowsocks-client"
BIN_LINK="/usr/local/bin/shadowsocks-client"

echo "🚀 Shadowsocks Client 一键部署脚本"
echo "====================================="
echo "版本: $VERSION"
echo ""

# 检查权限
if [[ $EUID -ne 0 ]]; then
    echo "❌ 此脚本需要 root 权限运行"
    echo "   请使用: sudo $0"
    exit 1
fi

# 检查系统类型
if ! command -v apt-get &> /dev/null; then
    echo "❌ 此脚本仅支持基于 APT 的系统 (Ubuntu/Debian)"
    exit 1
fi

echo "📋 更新系统包列表..."
apt-get update

echo "🔧 安装系统依赖..."
apt-get install -y python3 python3-tk shadowsocks-libev curl wget

echo "✅ 依赖安装完成"
echo ""

# 检查是否在项目目录中
if [ -f "dist/${PACKAGE_NAME}.tar.gz" ]; then
    echo "📦 使用本地发布包..."
    PACKAGE_PATH="dist/${PACKAGE_NAME}.tar.gz"
    
elif [ -f "${PACKAGE_NAME}.tar.gz" ]; then
    echo "📦 使用当前目录的发布包..."
    PACKAGE_PATH="${PACKAGE_NAME}.tar.gz"
    
else
    echo "❌ 未找到发布包文件: ${PACKAGE_NAME}.tar.gz"
    echo ""
    echo "请先运行打包脚本："
    echo "  ./package.sh"
    echo ""
    echo "或者将发布包放在当前目录"
    exit 1
fi

echo "🏗️  准备安装目录..."
rm -rf "$INSTALL_DIR"
mkdir -p "$INSTALL_DIR"

echo "📦 解压发布包..."
tar -xzf "$PACKAGE_PATH" -C /tmp/

echo "📋 安装程序文件..."
cp -r "/tmp/${PACKAGE_NAME}/"* "$INSTALL_DIR/"
chmod +x "$INSTALL_DIR/shadowsocks-client"
chmod +x "$INSTALL_DIR/run.sh"

echo "🔗 创建系统链接..."
rm -f "$BIN_LINK"
ln -s "$INSTALL_DIR/shadowsocks-client" "$BIN_LINK"

echo "🖥️  创建桌面快捷方式..."
DESKTOP_FILE="/usr/share/applications/shadowsocks-client.desktop"
cat > "$DESKTOP_FILE" << EOF
[Desktop Entry]
Name=Shadowsocks Client
Comment=Shadowsocks代理客户端
Exec=$BIN_LINK
Icon=network-vpn
Terminal=false
Type=Application
Categories=Network;
Keywords=proxy;shadowsocks;vpn;
EOF

echo "📁 创建用户配置目录..."
USER_HOME=$(eval echo ~${SUDO_USER})
CONFIG_DIR="$USER_HOME/.config/shadowsocks-client"
mkdir -p "$CONFIG_DIR"
chown -R ${SUDO_USER}:${SUDO_USER} "$CONFIG_DIR" 2>/dev/null || true

echo "🧹 清理临时文件..."
rm -rf "/tmp/${PACKAGE_NAME}"

echo ""
echo "✅ 安装完成！"
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "📍 安装位置: $INSTALL_DIR"
echo "🔗 系统命令: shadowsocks-client"
echo "🖥️  桌面应用: 应用程序菜单中搜索 'Shadowsocks Client'"
echo "⚙️  配置目录: $CONFIG_DIR"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "启动方式："
echo "1. 命令行: shadowsocks-client"
echo "2. 或者: $INSTALL_DIR/shadowsocks-client"
echo "3. 桌面应用程序菜单"
echo ""
echo "使用提示："
echo "1. 在GUI界面中配置 Shadowsocks 服务器信息"
echo "2. 选择代理协议 (SOCKS5/HTTP)"
echo "3. 点击'连接'按钮启动代理"
echo "4. 配置系统代理指向对应端口"
echo ""
echo "卸载方法："
echo "  sudo rm -rf $INSTALL_DIR"
echo "  sudo rm -f $BIN_LINK"
echo "  sudo rm -f $DESKTOP_FILE"
echo ""
echo "🎉 部署完成，现在可以启动程序了！"
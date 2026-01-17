#!/bin/bash

# Shadowsocks Client 一键执行脚本
# 自动检测、安装依赖并运行程序

set -e

echo "🚀 Shadowsocks Client 一键启动脚本"
echo "=================================="

# 检查是否为 root 用户
if [[ $EUID -eq 0 ]]; then
    echo "⚠️  请不要使用 root 用户运行此脚本"
    echo "   建议使用普通用户，必要时会自动请求 sudo 权限"
    exit 1
fi

# 检查系统类型
if ! command -v apt-get &> /dev/null; then
    echo "❌ 此脚本仅支持基于 APT 的系统 (Ubuntu/Debian)"
    exit 1
fi

# 检查依赖项
echo "📋 检查系统依赖..."

# 检查 Python 3
if ! command -v python3 &> /dev/null; then
    echo "🔧 安装 Python 3..."
    sudo apt-get update
    sudo apt-get install -y python3
fi

# 检查 Python 3 tkinter
if ! python3 -c "import tkinter" 2>/dev/null; then
    echo "🔧 安装 Python 3 tkinter..."
    sudo apt-get install -y python3-tk
fi

# 检查 shadowsocks-libev
if ! command -v ss-local &> /dev/null; then
    echo "🔧 安装 shadowsocks-libev..."
    sudo apt-get update
    sudo apt-get install -y shadowsocks-libev
fi

echo "✅ 所有依赖项检查完成"
echo ""

# 检查当前目录结构
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" &> /dev/null && pwd )"
cd "$SCRIPT_DIR"

# 查找最新版本的发布包
LATEST_PACKAGE=$(ls -t dist/shadowsocks-client-*.tar.gz 2>/dev/null | head -1)

# 如果存在压缩包，优先解压使用
if [ -n "$LATEST_PACKAGE" ]; then
    PACKAGE_NAME=$(basename "$LATEST_PACKAGE" .tar.gz)
    echo "📦 发现发布包 $PACKAGE_NAME，正在解压..."
    cd dist
    tar -xzf "$(basename "$LATEST_PACKAGE")"
    cd "$PACKAGE_NAME"
    
    echo "🎯 从发布包启动程序..."
    if [ -f "./shadowsocks-client" ]; then
        chmod +x ./shadowsocks-client
        echo "✅ 启动 Shadowsocks Client GUI..."
        ./shadowsocks-client
    else
        echo "❌ 发布包中未找到可执行文件"
        exit 1
    fi

# 如果存在已构建的可执行文件
elif [ -f "shadowsocks-client" ]; then
    echo "🎯 使用已存在的可执行文件..."
    chmod +x ./shadowsocks-client
    echo "✅ 启动 Shadowsocks Client GUI..."
    ./shadowsocks-client

# 如果存在源码，先构建再运行
elif [ -f "main.py" ] && [ -f "simple_build.py" ]; then
    echo "🔨 从源码构建程序..."
    python3 simple_build.py
    
    if [ -f "shadowsocks-client" ]; then
        chmod +x ./shadowsocks-client
        echo "✅ 启动 Shadowsocks Client GUI..."
        ./shadowsocks-client
    else
        echo "❌ 构建失败，尝试直接运行源码..."
        python3 main.py
    fi

# 直接运行源码
elif [ -f "main.py" ]; then
    echo "🐍 直接运行 Python 源码..."
    echo "✅ 启动 Shadowsocks Client GUI..."
    python3 main.py

else
    echo "❌ 未找到可执行的程序文件"
    echo ""
    echo "请确保以下文件之一存在："
    echo "- dist/shadowsocks-client-1.0.0.tar.gz (发布包)"
    echo "- shadowsocks-client (可执行文件)"
    echo "- main.py (源码文件)"
    echo ""
    echo "如果需要重新打包，请运行："
    echo "  ./package.sh"
    exit 1
fi

echo ""
echo "🎉 程序启动完成！"
echo ""
echo "使用提示："
echo "1. 在GUI界面中配置你的 Shadowsocks 服务器信息"
echo "2. 选择代理协议 (SOCKS5 推荐端口 1080，HTTP 推荐端口 8080)"
echo "3. 点击'连接'按钮启动代理"
echo "4. 配置系统代理指向对应的本地端口"
echo ""
echo "如需帮助，请查看 README.md 文件"
#!/bin/bash

# Shadowsocks Client 构建脚本

echo "正在构建 Shadowsocks Client 二进制文件..."

# 检查是否安装了 Python3
if ! command -v python3 &> /dev/null; then
    echo "错误: 未找到 python3，请先安装 Python 3"
    exit 1
fi

# 检查 pip 命令
PIP_CMD=""
if command -v pip3 &> /dev/null; then
    PIP_CMD="pip3"
elif command -v pip &> /dev/null; then
    PIP_CMD="pip"
else
    echo "错误: 未找到 pip 或 pip3，请先安装 pip"
    echo "可以运行: sudo apt-get install python3-pip"
    exit 1
fi

echo "使用 $PIP_CMD 进行包管理"

# 创建虚拟环境
echo "创建虚拟环境..."
python3 -m venv build_env

# 激活虚拟环境
source build_env/bin/activate

# 升级 pip
echo "升级 pip..."
$PIP_CMD install --upgrade pip

# 安装构建依赖
echo "安装构建依赖..."
$PIP_CMD install -r build_requirements.txt

# 使用 PyInstaller 构建
echo "使用 PyInstaller 构建二进制文件..."
pyinstaller shadowsocks_client.spec

# 检查构建结果
if [ -f "dist/shadowsocks-client" ]; then
    echo "✅ 构建成功！"
    echo "二进制文件位置: dist/shadowsocks-client"
    echo "文件大小: $(du -h dist/shadowsocks-client | cut -f1)"
    
    # 设置执行权限
    chmod +x dist/shadowsocks-client
    
    echo ""
    echo "使用方法:"
    echo "  ./dist/shadowsocks-client"
    echo ""
    echo "或者安装到系统:"
    echo "  sudo cp dist/shadowsocks-client /usr/local/bin/"
    echo "  sudo chmod +x /usr/local/bin/shadowsocks-client"
    
else
    echo "❌ 构建失败！"
    echo "请检查上面的错误信息"
    exit 1
fi

# 停用虚拟环境
deactivate

echo "构建完成！"
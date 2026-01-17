#!/bin/bash

# 完整的打包脚本

VERSION="1.3.0"
PACKAGE_NAME="shadowsocks-client-${VERSION}"

echo "正在创建 Shadowsocks Client 发布包..."

# 创建构建目录
mkdir -p "dist/$PACKAGE_NAME"

# 构建可执行文件
echo "构建可执行文件..."
python3 simple_build.py

if [ ! -f "shadowsocks-client" ]; then
    echo "❌ 构建失败！"
    exit 1
fi

# 复制文件到发布目录
echo "准备发布文件..."
cp shadowsocks-client "dist/$PACKAGE_NAME/"
cp install.sh "dist/$PACKAGE_NAME/"
cp README.md "dist/$PACKAGE_NAME/"
cp example_config.json "dist/$PACKAGE_NAME/"
cp system_check.py "dist/$PACKAGE_NAME/"

# 创建启动脚本
cat > "dist/$PACKAGE_NAME/run.sh" << 'EOF'
#!/bin/bash
# 简单启动脚本
DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" &> /dev/null && pwd )"
cd "$DIR"
./shadowsocks-client
EOF

chmod +x "dist/$PACKAGE_NAME/run.sh"

# 创建 README 文件
cat > "dist/$PACKAGE_NAME/安装说明.txt" << EOF
Shadowsocks Client v1.3.0 安装说明
==========================

新版本特性:
- 支持5000并发连接
- 128KB缓冲区提高吞吐量
- 修复长时间运行时的"Too many open files"错误
- 添加系统资源监控和自动优化
- 改进的连接管理和内存清理
- 新增系统检查工具和高并发配置建议

系统要求:
- Ubuntu 18.04 或更高版本
- Python 3.6 或更高版本

安装步骤:

方法一: 系统安装（推荐）
1. sudo ./install.sh

方法二: 直接运行
1. ./shadowsocks-client
   或者
   ./run.sh

手动安装依赖（如果需要）:
sudo apt-get install shadowsocks-libev python3 python3-tk

使用说明:
1. 启动程序后，在界面中配置 Shadowsocks 服务器信息
2. 选择代理协议（SOCKS5 或 HTTP）
3. 点击"连接"按钮
4. 配置系统代理指向本地端口
5. 使用"系统检查"按钮检查系统配置
6. 如需命令行系统检查：python3 system_check.py

技术支持:
如遇问题请查看 README.md 文件
EOF

# 创建压缩包
echo "创建压缩包..."
cd dist
tar -czf "${PACKAGE_NAME}.tar.gz" "$PACKAGE_NAME"
cd ..

echo ""
echo "✅ 打包完成！"
echo ""
echo "生成的文件:"
echo "- dist/${PACKAGE_NAME}.tar.gz (完整发布包)"
echo "- shadowsocks-client (可执行文件)"
echo ""
echo "发布包内容:"
echo "- shadowsocks-client (主程序)"
echo "- install.sh (系统安装脚本)"  
echo "- run.sh (简单启动脚本)"
echo "- README.md (详细说明)"
echo "- example_config.json (配置示例)"
echo "- system_check.py (系统检查工具)"
echo "- 安装说明.txt (中文安装指南)"
echo ""
echo "使用方法:"
echo "1. 解压: tar -xzf dist/${PACKAGE_NAME}.tar.gz"
echo "2. 进入目录: cd ${PACKAGE_NAME}"
echo "3. 安装: sudo ./install.sh"
echo "   或直接运行: ./shadowsocks-client"
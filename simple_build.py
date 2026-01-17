#!/usr/bin/env python3
"""
简单的构建脚本，将所有Python文件打包成一个可执行的脚本
不依赖 PyInstaller，使用 Python 自身的 zipapp 模块
"""

import os
import sys
import zipapp
import shutil
import tempfile
from pathlib import Path

def create_executable():
    """创建可执行的Python应用包"""
    
    print("正在创建 Shadowsocks Client 可执行文件...")
    
    # 创建临时目录
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_path = Path(temp_dir)
        app_dir = temp_path / "shadowsocks_client"
        app_dir.mkdir()
        
        # 复制必要的文件
        files_to_copy = [
            "main.py",
            "simple_http_proxy.py",
            "system_check.py",
            "example_config.json"
        ]
        
        for file_name in files_to_copy:
            if os.path.exists(file_name):
                shutil.copy2(file_name, app_dir)
                print(f"复制 {file_name}")
            else:
                print(f"警告: 文件 {file_name} 不存在")
        
        # 创建 __main__.py 作为入口点
        main_content = '''#!/usr/bin/env python3
import sys
import os

# 添加当前目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 导入并运行主程序
if __name__ == "__main__":
    from main import ShadowsocksClient
    app = ShadowsocksClient()
    app.run()
'''
        
        with open(app_dir / "__main__.py", "w", encoding="utf-8") as f:
            f.write(main_content)
        
        # 使用 zipapp 创建可执行文件
        output_file = "shadowsocks-client"
        
        try:
            zipapp.create_archive(
                app_dir,
                output_file,
                interpreter="/usr/bin/env python3",
                compressed=True
            )
            
            # 设置执行权限
            os.chmod(output_file, 0o755)
            
            print(f"✅ 构建成功！")
            print(f"可执行文件: {output_file}")
            print(f"文件大小: {os.path.getsize(output_file) / 1024:.1f} KB")
            print()
            print("使用方法:")
            print(f"  ./{output_file}")
            print()
            print("或者安装到系统:")
            print(f"  sudo cp {output_file} /usr/local/bin/")
            print(f"  sudo chmod +x /usr/local/bin/{output_file}")
            
            return True
            
        except Exception as e:
            print(f"❌ 构建失败: {e}")
            return False

if __name__ == "__main__":
    success = create_executable()
    sys.exit(0 if success else 1)
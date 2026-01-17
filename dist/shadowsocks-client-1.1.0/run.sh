#!/bin/bash
# 简单启动脚本
DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" &> /dev/null && pwd )"
cd "$DIR"
./shadowsocks-client

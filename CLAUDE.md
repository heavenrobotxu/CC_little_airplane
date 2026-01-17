# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a Python-based Shadowsocks client with a graphical user interface built using tkinter. The application provides a user-friendly way to configure and manage Shadowsocks connections on Ubuntu systems, supporting both SOCKS5 and HTTP proxy protocols.

## Key Files

### Source Code
- `main.py`: Main application with GUI interface
- `simple_http_proxy.py`: HTTP proxy server for HTTP protocol support
- `example_config.json`: Example configuration file template
- `ss_config.json`: Default configuration file (auto-generated)
- `requirements.txt`: Dependencies (minimal - uses built-in libraries)
- `README.md`: Comprehensive usage documentation

### Build System
- `simple_build.py`: Creates executable using Python zipapp
- `build.sh`: PyInstaller build script (alternative method)
- `shadowsocks_client.spec`: PyInstaller specification file
- `install.sh`: System installation script
- `package.sh`: Complete packaging script

### Generated Files
- `shadowsocks-client`: Executable binary file (7.3 KB)
- `dist/shadowsocks-client-1.0.0.tar.gz`: Complete release package

## Running the Application

### Method 1: From Source Code
```bash
# Install system dependency
sudo apt-get install shadowsocks-libev

# Run the application
python3 main.py
```

### Method 2: Using Binary Executable
```bash
# Build the binary (one-time setup)
python3 simple_build.py

# Run the binary
./shadowsocks-client

# Or install system-wide
sudo ./install.sh
```

### Method 3: Complete Package
```bash
# Create release package
./package.sh

# This creates dist/shadowsocks-client-1.0.0.tar.gz
```

## Architecture

- **GUI Framework**: tkinter (built-in Python library)
- **Configuration**: JSON-based configuration files with protocol selection
- **Process Management**: subprocess module for managing ss-local and HTTP proxy
- **Threading**: Background monitoring of shadowsocks process
- **Dual Protocol Support**: 
  - SOCKS5: Direct ss-local connection
  - HTTP: ss-local + HTTP proxy bridge (http_proxy.py)

## Development Notes

- Uses only Python standard library (no pip dependencies)
- Optional PySocks for enhanced HTTP proxy CONNECT method support
- Requires shadowsocks-libev system package
- GUI is responsive with proper threading for long-running operations
- Configuration validation ensures proper parameter ranges
- Supports import/export of configuration files
- Protocol switching automatically adjusts default ports (1080 for SOCKS5, 8080 for HTTP)
- HTTP mode runs two processes: ss-local for SOCKS5 backend + http_proxy.py for HTTP frontend
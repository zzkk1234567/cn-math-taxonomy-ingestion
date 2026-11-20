@echo off
chcp 65001 >nul
title 初中数学自适应三轨动态测评系统
cd /d "%~dp0"

echo ==================================================================
echo   初中数学自适应三轨认知诊断与动态测评系统
echo   正在检测环境并启动 Web 核心服务...
echo ==================================================================

REM 优先查找虚拟环境中的 python，若无则使用系统 python
if exist "%~dp0.venv\Scripts\python.exe" (
    set "PY_BIN=%~dp0.venv\Scripts\python.exe"
) else if exist "%~dp0..\.venv\Scripts\python.exe" (
    set "PY_BIN=%~dp0..\.venv\Scripts\python.exe"
) else (
    set "PY_BIN=python"
)

"%PY_BIN%" run_server.py --open

if %ERRORLEVEL% neq 0 (
    echo.
    echo [启动失败] 请检查 Python 环境与依赖是否安装正确。
    echo 推荐执行: pip install fastapi uvicorn networkx pydantic
    pause
)

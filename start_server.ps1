# Windows PowerShell 稳妥启动脚本
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path

# 1. 寻找 Python 解释器
$PythonExe = "python"
if (Test-Path "$ScriptDir\.venv\Scripts\python.exe") {
    $PythonExe = "$ScriptDir\.venv\Scripts\python.exe"
} elseif (Test-Path "$ScriptDir\cn-math-taxonomy\.venv\Scripts\python.exe") {
    $PythonExe = "$ScriptDir\cn-math-taxonomy\.venv\Scripts\python.exe"
} elseif (Test-Path "$ScriptDir\..\.venv\Scripts\python.exe") {
    $PythonExe = "$ScriptDir\..\.venv\Scripts\python.exe"
}

# 2. 寻找 api_server.py
$ServerPy = $null
$Candidates = @(
    "$ScriptDir\engine\api_server.py",
    "$ScriptDir\cn-math-taxonomy\engine\api_server.py",
    "$ScriptDir\..\cn-math-taxonomy\engine\api_server.py"
)
foreach ($c in $Candidates) {
    if (Test-Path $c) {
        $ServerPy = (Resolve-Path $c).Path
        break
    }
}

if (-not $ServerPy) {
    Write-Error "未能定位 api_server.py，请检查项目目录结构！"
    exit 1
}

Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host " 正在通过 $PythonExe 启动初中数学自适应三轨动态测评服务..." -ForegroundColor Green
Write-Host " 目标脚本: $ServerPy" -ForegroundColor DarkGray
Write-Host "==========================================================" -ForegroundColor Cyan

& $PythonExe $ServerPy $args

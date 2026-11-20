# -*- coding: utf-8 -*-
"""
run_server.py
初中数学自适应三轨动态测评 Web API 服务一键智能启动器。
支持自动环境探测、Python虚拟环境识别、依赖检测、端口占用自愈、自动打开浏览器与命令行参数透传。
"""

import os
import sys
import time
import socket
import threading
import subprocess
import webbrowser
import urllib.request
import json


def is_port_in_use(host: str, port: int) -> bool:
    """检查指定主机的端口是否正在被监听"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1.0)
        try:
            s.connect((host, port))
            return True
        except (socket.timeout, ConnectionRefusedError, OSError):
            return False


def is_our_service_running(host: str, port: int) -> bool:
    """检查该端口运行的是否正是自适应测评服务"""
    health_url = f"http://{host}:{port}/api/health"
    try:
        req = urllib.request.Request(health_url, headers={"User-Agent": "HealthChecker/1.0"})
        with urllib.request.urlopen(req, timeout=1.5) as response:
            if response.status == 200:
                data = json.loads(response.read().decode("utf-8"))
                return data.get("status") in ("healthy", "ok")
    except Exception:
        return False
    return False


def open_browser_when_ready(target_url: str, host: str, port: int, timeout_sec: int = 15):
    """后台异步轮询，当服务就绪后自动拉起默认浏览器打开入口链接"""
    start_t = time.time()
    while time.time() - start_t < timeout_sec:
        if is_our_service_running(host, port):
            try:
                webbrowser.open(target_url)
            except Exception:
                pass
            return
        time.sleep(0.5)


def main():
    script_dir = os.path.dirname(os.path.abspath(__file__))

    # 1. 自动定位 api_server.py 脚本路径
    candidates = [
        os.path.join(script_dir, "cn-math-taxonomy", "engine", "api_server.py"),
        os.path.join(script_dir, "engine", "api_server.py"),
        os.path.join(script_dir, "api_server.py"),
    ]

    target_script = None
    for cand in candidates:
        if os.path.isfile(cand):
            target_script = cand
            break

    if not target_script:
        print(f"[错误] 未能找到 api_server.py 文件！已尝试检查路径: {candidates}")
        sys.exit(1)

    # 2. 检查当前 Python 是否安装了 fastapi 与 uvicorn
    needs_venv = False
    try:
        import fastapi
        import uvicorn
        import networkx
    except ImportError:
        needs_venv = True

    # 3. 若当前环境缺少依赖，智能寻找并调度可用虚拟环境
    python_bin = sys.executable
    if needs_venv:
        venv_candidates = [
            os.path.join(script_dir, ".venv", "Scripts", "python.exe"),
            os.path.join(os.path.dirname(script_dir), ".venv", "Scripts", "python.exe"),
            os.path.join(script_dir, "cn-math-taxonomy", ".venv", "Scripts", "python.exe"),
            r"C:\Python314\python.exe",
        ]
        found = False
        for venv_py in venv_candidates:
            if os.path.isfile(venv_py) and venv_py.lower() != sys.executable.lower():
                test_code = "import fastapi, uvicorn, networkx"
                res = subprocess.run([venv_py, "-c", test_code], capture_output=True)
                if res.returncode == 0:
                    python_bin = venv_py
                    found = True
                    break
        if not found:
            print("[警告] 检测到当前 Python 缺少必要库，若启动失败请执行: pip install fastapi uvicorn networkx pydantic")

    # 4. 解析端口与参数
    passed_args = sys.argv[1:]
    host = "127.0.0.1"
    port = 8088
    auto_open = ("--open" in passed_args) or (os.environ.get("AUTO_OPEN_BROWSER") == "1")

    # 过滤掉自定义的 --open 参数，避免传给 api_server 报 unrecognized arguments
    passed_args = [a for a in passed_args if a != "--open"]

    for i, a in enumerate(passed_args):
        if a == "--host" and i + 1 < len(passed_args):
            host = passed_args[i + 1]
        elif a.startswith("--host="):
            host = a.split("=", 1)[1]
        elif a == "--port" and i + 1 < len(passed_args):
            try:
                port = int(passed_args[i + 1])
            except ValueError:
                pass
        elif a.startswith("--port="):
            try:
                port = int(a.split("=", 1)[1])
            except ValueError:
                pass

    # 安全检查：拦截外部公网 0.0.0.0 绑定尝试
    has_insecure = (host in ("0.0.0.0", "::"))
    if has_insecure and "--allow-insecure-network" not in passed_args:
        print("[安全拦截 P0] 引导器检测到尝试监听 0.0.0.0 / :: 全局公网地址！")
        print("[安全警示] 系统处于 Alpha 原型测试阶段，根据《个人信息保护法》，严禁未授权公网暴露。")
        print("[安全修正] 监听地址已强制收敛为本地安全回环地址: 127.0.0.1")
        host = "127.0.0.1"
        sanitized_args = []
        skip_next = False
        for i, a in enumerate(passed_args):
            if skip_next:
                skip_next = False
                continue
            if a == "--host" and i + 1 < len(passed_args) and passed_args[i + 1] in ("0.0.0.0", "::"):
                sanitized_args.extend(["--host", "127.0.0.1"])
                skip_next = True
            elif a.startswith("--host="):
                sanitized_args.append("--host=127.0.0.1")
            else:
                sanitized_args.append(a)
        passed_args = sanitized_args

    target_url = f"http://{host}:{port}/diagnose/adaptive.html"

    # 5. 端口状态探测与自愈检测
    if is_port_in_use(host, port):
        if is_our_service_running(host, port):
            print("=" * 66)
            print(f" [√] 自适应测评服务已在后台健康运行中: {target_url}")
            print(f" [√] 服务健康状态: 正常 (HTTP 200 OK)")
            print("=" * 66)
            if auto_open:
                print(" [*] 正在唤起默认浏览器打开页面...")
                try:
                    webbrowser.open(target_url)
                except Exception as e:
                    print(f" [!] 浏览器拉起失败，请手动访问上述链接: {e}")
            return
        else:
            print(f"[警告] 端口 {port} 已被其他应用程序占用，直接启动可能会抛出冲突异常！")
            print(f"[建议] 您可以通过指定新端口启动，例如: python run_server.py --port 8089")

    # 6. 若需要自动打开浏览器，启动前台/后台就绪检测监听
    if auto_open:
        threading.Thread(
            target=open_browser_when_ready,
            args=(target_url, host, port),
            daemon=True
        ).start()

    print("=" * 66)
    print(" [*] 正在启动初中数学自适应三轨动态测评 Web API 服务...")
    print(f" [*] 本地访问入口: {target_url}")
    print("=" * 66)

    # 7. 执行 api_server.py 并透传命令行参数
    cmd = [python_bin, target_script] + passed_args
    try:
        sys.exit(subprocess.call(cmd))
    except KeyboardInterrupt:
        print("\n[退出] 测评服务已平稳停止。")


if __name__ == "__main__":
    main()

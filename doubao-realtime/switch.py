#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
翻译实例开关 —— 火山同传双向启停

用法:
    py -3 switch.py start     # 双开(说译 zh→en + 听译 en→zh)
    py -3 switch.py speak     # 只开说译
    py -3 switch.py listen    # 只开听译
    py -3 switch.py stop      # 全停(含残留 mpv/ffmpeg)
    py -3 switch.py status    # 查看运行状态
"""
import argparse
import os
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = os.path.dirname(os.path.abspath(__file__))
LOGS = os.path.join(BASE, "logs")

INSTANCES = {
    "speak": {  # 说译:你说话 → 英文进游戏
        "script": "client.py",
        "args": ["--mic", "--mic-device",
                 "Mic in at rear panel (Pink) (Realtek High Definition Audio)",
                 "--mode", "s2s", "--src", "zh", "--tgt", "en", "--speaker", "",
                 "--playback-device", "wasapi/{a26cc4e6-946b-43b1-9b74-f2ca99400394}"],
    },
    "listen": {  # 听译:老外说话 → 中文到耳机
        "script": "client.py",
        "args": ["--mic", "--mic-device", "CABLE-B Output (VB-Audio Cable B)",
                 "--mode", "s2s", "--src", "en", "--tgt", "zh", "--speaker", "",
                 "--playback-device", "wasapi/{72ac5fdb-d88a-4900-852e-076070f020ab}"],
    },
}


def _ps(cmd):
    """跑 PowerShell 返回 stdout 文本"""
    r = subprocess.run(["powershell", "-NoProfile", "-Command", cmd],
                       capture_output=True, text=True, timeout=60)
    return r.stdout


def find_python(name):
    """按实例名找 python 进程 PID 列表"""
    mic = INSTANCES[name]["args"][INSTANCES[name]["args"].index("--mic-device") + 1]
    # 用 .Contains 字面匹配(设备名含括号,-match 正则会炸)
    out = _ps(
        "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | "
        f"Where-Object {{ $_.CommandLine.Contains('client.py') -and $_.CommandLine.Contains('{mic}') }} | "
        "Select-Object -ExpandProperty ProcessId"
    )
    return [int(x) for x in out.split() if x.strip().isdigit()]


def helper_kw(name):
    """每个实例的助手进程特征串(mpv 播放设备 / ffmpeg 采集设备)"""
    if name == "speak":
        return "a26cc4e6", "Pink"        # CABLE-A Input 播放 / Pink 麦克风采集
    if name == "listen":
        return "72ac5fdb", "CABLE-B"     # Realtek 播放 / CABLE-B 采集
    return "demuxer=rawaudio", "dshow"   # 全量兜底


def find_helpers(name=None):
    """找翻译实例的 mpv(播合成语音)/ffmpeg(采麦克风);name=None 时全找"""
    mpv_kw, ff_kw = helper_kw(name)
    out = _ps(
        "Get-CimInstance Win32_Process -Filter \"Name='mpv.exe' or Name='ffmpeg.exe'\" | "
        "Where-Object { ($_.Name -eq 'mpv.exe' -and $_.CommandLine.Contains('" + mpv_kw + "')) "
        "-or ($_.Name -eq 'ffmpeg.exe' -and $_.CommandLine.Contains('" + ff_kw + "')) } | "
        "Select-Object -ExpandProperty ProcessId"
    )
    return [int(x) for x in out.split() if x.strip().isdigit()]


def kill_pids(pids, label):
    if not pids:
        return
    _ps(f"Stop-Process -Id {','.join(map(str, pids))} -Force -ErrorAction SilentlyContinue")
    print(f"[stop] 已停止 {label}: {', '.join(map(str, pids))}")


def start_one(name):
    pids = find_python(name)
    if pids:
        print(f"[start] {name} 已在运行 (PID {','.join(map(str, pids))}),跳过")
        return
    os.makedirs(LOGS, exist_ok=True)
    inst = INSTANCES[name]
    log = open(os.path.join(LOGS, f"{name}.log"), "ab")
    flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    p = subprocess.Popen(
        [sys.executable, "-u", inst["script"]] + inst["args"],
        cwd=BASE, stdout=log, stderr=subprocess.STDOUT, creationflags=flags,
    )
    print(f"[start] {name} 已启动 (PID {p.pid}),日志: logs/{name}.log")
    log.close()


def cmd_start(args):
    which = [args.which] if args.which else ["speak", "listen"]
    for n in which:
        start_one(n)
    time.sleep(4)
    cmd_status(args)


def cmd_stop(args):
    which = [args.which] if args.which else ["speak", "listen"]
    for n in which:
        kill_pids(find_python(n), f"{n} (python)")
        kill_pids(find_helpers(n), f"{n} 的 mpv/ffmpeg")
    # 全停时兜底清理任何残留助手
    if not args.which:
        kill_pids(find_helpers(None), "残留 mpv/ffmpeg")
    time.sleep(1)
    cmd_status(args)


def cmd_status(args):
    running = []
    for n in ["speak", "listen"]:
        pids = find_python(n)
        state = f"✅ 运行中 (PID {','.join(map(str, pids))})" if pids else "⭕ 未运行"
        print(f"{n:6s} {state}")
        running += pids
    helpers = find_helpers(None)
    # 只有 python 实例全停时,mpv/ffmpeg 才算残留
    if helpers and not running:
        print(f"残留   ⚠️  孤儿 mpv/ffmpeg: {','.join(map(str, helpers))}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="翻译实例开关")
    ap.add_argument("cmd", choices=["start", "stop", "status", "speak", "listen"])
    ap.add_argument("which", nargs="?", choices=["speak", "listen"],
                    help="指定单个实例(默认两个)")
    args = ap.parse_args()
    if args.cmd in ("speak", "listen"):
        args.which = args.cmd
        args.cmd = "start"
    {"start": cmd_start, "stop": cmd_stop, "status": cmd_status}[args.cmd](args)

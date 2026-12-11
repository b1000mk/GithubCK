#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
豆包同传小面板：两个按钮（听译/说译）+ 日志窗口（含逐句延迟）

用法: py -3 gui.py
依赖: 仅标准库 tkinter + 本目录 client.py（websockets/protobuf 已装）
"""
import asyncio
import queue
import sys
import threading
import types
import tkinter as tk
from tkinter import scrolledtext

import client as cli

REALTEK_SPK = "wasapi/{72ac5fdb-d88a-4900-852e-076070f020ab}"
CABLE_A_IN = "wasapi/{a26cc4e6-946b-43b1-9b74-f2ca99400394}"
REAL_MIC = "Mic in at rear panel (Pink) (Realtek High Definition Audio)"
CABLE_B_OUT = "CABLE-B Output (VB-Audio Cable B)"
MALE = "zh_male_jingqiangkanye_emo_mars_bigtts"
FEMALE = "zh_female_vv_uranus_bigtts"


class RedirectText:
    """把 print 输出转发到 UI 日志窗口"""
    def __init__(self, ui):
        self.ui = ui
    def write(self, s):
        if s and s.strip():
            self.ui.log_queue.put(s)
    def flush(self):
        pass


class App:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("豆包同传小面板")
        self.root.geometry("760x480")

        self.loop = asyncio.new_event_loop()
        threading.Thread(target=self.loop.run_forever, daemon=True).start()
        self.log_queue = queue.Queue()
        self.tasks = {}          # mode -> asyncio task
        self.running = {}        # mode -> bool

        # 按钮区
        bar = tk.Frame(self.root)
        bar.pack(fill="x", padx=8, pady=6)
        self.btn_listen = tk.Button(bar, text="🎧 听译 (英文→中文)", width=22, height=2,
                                    font=("Microsoft YaHei", 11, "bold"),
                                    command=self.toggle_listen)
        self.btn_listen.pack(side="left", padx=4)
        self.btn_speak = tk.Button(bar, text="🎤 说译 (中文→英文)", width=22, height=2,
                                   font=("Microsoft YaHei", 11, "bold"),
                                   command=self.toggle_speak)
        self.btn_speak.pack(side="left", padx=4)
        self.var_voice = tk.StringVar(value=MALE)
        tk.OptionMenu(bar, self.var_voice, MALE, FEMALE).pack(side="left", padx=10)
        tk.Label(bar, text="音色").pack(side="left")

        self.status = tk.Label(self.root, text="待机 —— 点击按钮开始", anchor="w",
                               font=("Microsoft YaHei", 10))
        self.status.pack(fill="x", padx=10)

        # 日志窗口
        self.log = scrolledtext.ScrolledText(self.root, state="disabled",
                                             font=("Consolas", 10))
        self.log.pack(fill="both", expand=True, padx=8, pady=6)

        sys.stdout = RedirectText(self)
        self.root.after(100, self._drain_log)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    # ---------- 日志 ----------
    def _drain_log(self):
        try:
            while True:
                line = self.log_queue.get_nowait()
                self.log.configure(state="normal")
                self.log.insert("end", line.rstrip() + "\n")
                self.log.see("end")
                self.log.configure(state="disabled")
        except queue.Empty:
            pass
        self.root.after(100, self._drain_log)

    # ---------- 会话管理 ----------
    def _cfg(self, src, tgt, mode):
        cfg = cli.load_config("config.json")
        cfg.update({"source_language": src, "target_language": tgt, "mode": mode})
        cfg["speaker_id"] = self.var_voice.get()
        cfg["speech_rate"] = 0
        return cfg

    def _args(self, mic_device, playback_device, out_pcm):
        return types.SimpleNamespace(
            out_pcm=out_pcm, playback_device=playback_device,
            mic=True, input=None, ffmpeg=None, mic_device=mic_device)

    def _start(self, mode, cfg, args):
        if self.tasks.get(mode):
            return
        self.running[mode] = True
        fut = asyncio.run_coroutine_threadsafe(cli.run_session(cfg, args), self.loop)
        self.tasks[mode] = fut
        self._update_status()

    def _stop(self, mode):
        fut = self.tasks.pop(mode, None)
        if fut:
            fut.cancel()
        self.running[mode] = False
        print(f"[面板] {mode} 已停止")
        self._update_status()

    def _update_status(self):
        parts = []
        if self.running.get("listen"):
            parts.append("🎧 听译运行中")
        if self.running.get("speak"):
            parts.append("🎤 说译运行中")
        self.status.configure(text="  |  ".join(parts) if parts else "待机 —— 点击按钮开始")

    def toggle_listen(self):
        if self.running.get("listen"):
            self.btn_listen.configure(bg="SystemButtonFace", text="🎧 听译 (英文→中文)")
            self._stop("listen")
        else:
            self.btn_listen.configure(bg="#c8f7c5", text="■ 停止听译")
            print("[面板] 启动听译：CABLE-B 捕获 → 中文字幕 + 中文语音播报")
            self._start("listen",
                        self._cfg("en", "zh", "s2s"),
                        self._args(CABLE_B_OUT, REALTEK_SPK, "listen_out.pcm"))

    def toggle_speak(self):
        if self.running.get("speak"):
            self.btn_speak.configure(bg="SystemButtonFace", text="🎤 说译 (中文→英文)")
            self._stop("speak")
        else:
            self.btn_speak.configure(bg="#f7d9c5", text="■ 停止说译")
            print("[面板] 启动说译：麦克风 → 英文语音注入 CABLE-A")
            self._start("speak",
                        self._cfg("zh", "en", "s2s"),
                        self._args(REAL_MIC, CABLE_A_IN, "speak_out.pcm"))

    def on_close(self):
        for mode in list(self.tasks):
            self._stop(mode)
        self.loop.call_soon_threadsafe(self.loop.stop)
        self.root.destroy()


if __name__ == "__main__":
    App().root.mainloop()

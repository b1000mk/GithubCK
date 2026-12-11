#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
通义 DashScope 实时语音翻译客户端（qwen3.8-livetranslate-flash-realtime）

端点: wss://dashscope.aliyuncs.com/api-ws/v1/realtime?model=qwen3.8-livetranslate-flash-realtime
鉴权: Authorization: Bearer <sk-...>（不需要 resource id）
协议: JSON 事件流（会话自动建立，音频 base64 上传）

用法:
    听译: py -3 -u dashscope_client.py --mic --mic-device "CABLE-B Output (VB-Audio Cable B)" --tgt zh
    说译: py -3 -u dashscope_client.py --mic --mic-device "Mic in at rear panel ..." --tgt en
"""
import argparse
import asyncio
import base64
import json
import os
import sys
import time
import wave
from pathlib import Path

import websockets

WS_URL = "wss://dashscope.aliyuncs.com/api-ws/v1/realtime?model=qwen3.8-livetranslate-flash-realtime"
CHUNK_BYTES = 640
OUT_RATE = 24000  # 服务端输出音频采样率


def load_key(config_path):
    p = Path(config_path)
    if not p.exists():
        sys.exit(f"缺少配置文件 {p}")
    cfg = json.loads(p.read_text(encoding="utf-8"))
    key = cfg.get("dashscope_api_key", "")
    if not key or key.startswith("你的"):
        sys.exit("config.json 中 dashscope_api_key 未填写")
    return key


def find_ffmpeg():
    import shutil
    # 便携版优先:脚本目录下 bin/ffmpeg.exe
    local = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bin", "ffmpeg.exe")
    if os.path.exists(local):
        return local
    if shutil.which("ffmpeg"):
        return "ffmpeg"
    for p in (r"E:\Program Files\Youyi\ffmpeg.exe",
              r"E:\SteamLibrary\steamapps\common\Youyi\ffmpeg.exe"):
        if os.path.exists(p):
            return p
    sys.exit("找不到 ffmpeg")


def find_mpv():
    import shutil
    # 便携版优先:脚本目录下 bin/ffmpeg.exe
    local = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bin", "mpv.exe")
    if os.path.exists(local):
        return local
    if shutil.which("mpv"):
        return "mpv"
    for p in (r"E:\Program Files\Youyi\mpv.exe",
              r"E:\SteamLibrary\steamapps\common\Youyi\mpv.exe"):
        if os.path.exists(p):
            return p
    return None


async def feed_mic(ws, ffmpeg_path, mic_device):
    """麦克风/线缆采集 → base64 音频事件"""
    cmd = [
        ffmpeg_path, "-loglevel", "error", "-f", "dshow",
        "-i", f"audio={mic_device}",
        "-ar", "16000", "-ac", "1", "-f", "s16le", "pipe:1",
    ]
    proc = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.PIPE,
                                               stderr=asyncio.subprocess.PIPE)
    async def _watch():
        while True:
            line = await proc.stderr.readline()
            if not line:
                break
            print(f"[ffmpeg] {line.decode(errors='replace').strip()}")
    task = asyncio.create_task(_watch())
    try:
        while True:
            chunk = await proc.stdout.read(CHUNK_BYTES)
            if not chunk:
                code = await proc.wait()
                print(f"[采集] ffmpeg 输出结束，退出码 {code}")
                break
            await ws.send(json.dumps({
                "type": "input_audio_buffer.append",
                "audio": base64.b64encode(chunk).decode("ascii"),
            }))
    finally:
        task.cancel()
        try:
            proc.kill()
        except Exception:
            pass
        try:
            await proc.wait()
        except Exception:
            pass


async def feed_wav(ws, wav_path):
    with wave.open(wav_path, "rb") as w:
        if w.getframerate() != 16000 or w.getsampwidth() != 2:
            sys.exit("WAV 必须是 16kHz / 16bit")
        while True:
            chunk = w.readframes(CHUNK_BYTES // 2)
            if not chunk:
                break
            await ws.send(json.dumps({
                "type": "input_audio_buffer.append",
                "audio": base64.b64encode(chunk).decode("ascii"),
            }))
            await asyncio.sleep(0.02)


async def run_session(args, api_key):
    """一次完整会话；连接中断抛异常由 main 重连"""
    async with websockets.connect(
        WS_URL,
        additional_headers={"Authorization": "Bearer " + api_key},
        open_timeout=10, max_size=100_000_000,
    ) as ws:
        # 等 session.created（自动建立）
        ev = json.loads(await asyncio.wait_for(ws.recv(), timeout=10))
        if ev.get("type") != "session.created":
            print(f"[协议] 意外首事件: {ev.get('type')}")
        print("[协议] 会话已建立 (session.created)")
        # 设置翻译方向（language = 目标语言，源语言自动识别）
        upd = {"type": "session.update",
               "session": {"translation": {"language": args.tgt}}}
        if args.voice:
            # voice 必须放在 session.audio.output.voice（放 translation 里会被服务端忽略）
            upd["session"]["audio"] = {"output": {"voice": args.voice}}
        await ws.send(json.dumps(upd))
        try:
            ev = json.loads(await asyncio.wait_for(ws.recv(), timeout=5))
            print(f"[协议] {ev.get('type')}")
        except asyncio.TimeoutError:
            pass

        playback = None
        if args.playback_device:
            mpv = find_mpv()
            if mpv:
                playback = await asyncio.create_subprocess_exec(
                    mpv, "--no-terminal", "--no-video", "--cache=no",
                    "--really-quiet", "--audio-buffer=0.06",
                    "--demuxer=rawaudio", "--demuxer-rawaudio-format=s16le",
                    "--demuxer-rawaudio-rate=24000",
                    "--demuxer-rawaudio-channels=1",
                    "--audio-device=" + args.playback_device, "-",
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.DEVNULL,
                    stderr=asyncio.subprocess.DEVNULL)
                print(f"[播放] 合成语音将实时播放到: {args.playback_device}")

        receiver = asyncio.create_task(receive_loop(ws, args, playback))
        if args.mic:
            feeder = asyncio.create_task(feed_mic(ws, args.ffmpeg or find_ffmpeg(), args.mic_device))
        elif args.input:
            feeder = asyncio.create_task(feed_wav(ws, args.input))
        else:
            sys.exit("请指定 --mic 或 --input")

        if args.mic:
            done, pending = await asyncio.wait({receiver, feeder},
                                               return_when=asyncio.FIRST_COMPLETED)
            for t in pending:
                t.cancel()
            exc = None
            for t in done:
                e = t.exception()
                if e:
                    exc = e
            if exc:
                raise exc
            raise ConnectionResetError("会话意外结束，触发重连")
        else:
            await feeder
            try:
                await asyncio.wait_for(receiver, timeout=20)
            except asyncio.TimeoutError:
                print("[提示] 等待收尾超时")

        if playback:
            try:
                playback.stdin.close()
            except Exception:
                pass
            try:
                await asyncio.wait_for(playback.wait(), timeout=5)
            except Exception:
                playback.kill()


async def receive_loop(ws, args, playback):
    with open(args.out_pcm, "wb") as out_pcm:
        async for raw in ws:
            ev = json.loads(raw)
            t = ev.get("type", "")
            if t == "conversation.item.input_audio_transcription.delta":
                print(f"[原文] {ev.get('delta', '')}", end="", flush=True)
            elif t == "response.audio_transcript.delta":
                print(f"[译文] {ev.get('delta', '')}", end="", flush=True)
            elif t == "response.audio_transcript.done":
                print(f"\n[译文完成] {ev.get('transcript', '')}")
            elif t == "response.audio.delta":
                try:
                    data = base64.b64decode(ev.get("delta", ""))
                except Exception:
                    data = b""
                out_pcm.write(data)
                if playback and playback.stdin and playback.returncode is None:
                    playback.stdin.write(data)
                    try:
                        await asyncio.wait_for(playback.stdin.drain(), timeout=0.5)
                    except Exception:
                        pass
            elif t == "response.done":
                print("\n[协议] response.done")
            elif t == "error":
                print(f"\n[服务器错误] {json.dumps(ev, ensure_ascii=False)[:300]}")
            elif t == "session.updated":
                pass
            # 其他事件静默


async def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description="通义实时语音翻译客户端")
    ap.add_argument("--config", default="config.json")
    ap.add_argument("--mic", action="store_true")
    ap.add_argument("--mic-device", default="Mic in at rear panel (Pink) (Realtek High Definition Audio)")
    ap.add_argument("--input", help="16kHz WAV 文件（测试用）")
    ap.add_argument("--ffmpeg", default=None)
    ap.add_argument("--tgt", default="zh", help="目标语言（zh/en，源语言自动识别）")
    ap.add_argument("--voice", default=None, help="合成音色（默认 Tina；可试 Cherry/Serena/Ethan/Chelsie 等）")
    ap.add_argument("--playback-device", default=None, help="合成语音播放设备（mpv wasapi 名）")
    ap.add_argument("--out-pcm", default="ds_out.pcm")
    args = ap.parse_args()

    api_key = load_key(args.config)
    print(f"[连接] {WS_URL}")

    attempt = 0
    while True:
        attempt += 1
        if attempt > 1:
            wait = min(2 ** (attempt - 1), 15)
            print(f"[重连] {wait} 秒后第 {attempt} 次尝试...")
            await asyncio.sleep(wait)
        try:
            await run_session(args, api_key)
        except (websockets.exceptions.ConnectionClosed, ConnectionResetError, OSError) as e:
            if attempt >= 5:
                print(f"[重连] 已达 5 次重试上限，退出（{type(e).__name__}）")
                break
            print(f"[重连] 连接中断（{type(e).__name__}），准备重连...")
            continue
        except websockets.exceptions.InvalidStatus as e:
            body = ""
            try:
                b = getattr(e.response, "body", b"")
                body = b.decode("utf-8", errors="replace")[:300] if isinstance(b, (bytes, bytearray)) else ""
            except Exception:
                pass
            print(f"[失败] HTTP {getattr(e.response, 'status_code', '?')} {body}")
            break
        except websockets.exceptions.WebSocketException as e:
            print(f"[失败] WebSocket 错误: {e}")
            break
        break


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass

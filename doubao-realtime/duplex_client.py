#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
豆包实时语音交互 v3 —— 自研客户端（JSON 事件协议）

端点: wss://openspeech.bytedance.com/api/v3/duplex/realtime/dialogue
鉴权: X-Api-Key（不需要 Resource ID）
协议: 文本 JSON 帧（WebSocket text frame = 事件对象）

用法:
    python duplex_client.py --audio sample.wav                # 语音对话
    python duplex_client.py --audio sample.wav --translate    # 同声传译模式
"""
import argparse
import asyncio
import base64
import json
import sys
import uuid
import wave
from pathlib import Path

import websockets

WS_URL = "wss://openspeech.bytedance.com/api/v3/duplex/realtime/dialogue"

TRANSLATOR_INSTRUCTIONS = (
    "你是一个同声传译工具，不是聊天助手。规则："
    "1) 用户说中文时，只输出这句话的英文翻译；用户说英文时，只输出中文翻译；"
    "2) 绝不回答用户的问题，绝不解释，绝不寒暄，绝不加引号；"
    "3) 输出内容就是译文本身，不要任何多余的字。"
    "示例：用户说「你是谁」，你只输出「Who are you?」。"
)
DEFAULT_INSTRUCTIONS = "You are a creative assistant that helps with design tasks."


def load_key(config_path):
    p = Path(config_path)
    if not p.exists():
        sys.exit(f"缺少配置文件 {p}，请先创建 config.json")
    cfg = json.loads(p.read_text(encoding="utf-8"))
    key = cfg.get("app_key", "")
    if not key or "你的" in key:
        sys.exit("config.json 中 app_key 未填写")
    return key


async def main():
    ap = argparse.ArgumentParser(description="豆包实时语音交互 v3 客户端")
    ap.add_argument("--audio", help="16kHz 单声道 WAV（与 --text 二选一）")
    ap.add_argument("--text", help="直接注入文字（跳过语音识别，测试翻译指令）")
    ap.add_argument("--config", default="config.json")
    ap.add_argument("--translate", action="store_true", help="同声传译模式")
    ap.add_argument("--out-pcm", default="reply_audio.pcm", help="AI 回复语音输出（24kHz）")
    ap.add_argument("--model", default="1.2.6.1")
    ap.add_argument("--speaker", default="zh_female_xiaohe_jupiter_bigtts")
    args = ap.parse_args()

    api_key = load_key(args.config)
    instructions = TRANSLATOR_INSTRUCTIONS if args.translate else DEFAULT_INSTRUCTIONS
    print(f"[连接] {WS_URL}")
    print(f"[模式] {'同声传译' if args.translate else '语音对话'} (model={args.model})")

    try:
        async with websockets.connect(
            WS_URL, additional_headers={"X-Api-Key": api_key},
            ping_interval=None, open_timeout=10, max_size=100_000_000,
        ) as ws:
            print("[连接] WebSocket 握手成功")
            try:
                logid = ws.response.headers.get("X-Tt-Logid")
                if logid:
                    print(f"[服务器] logid={logid}")
            except Exception:
                pass

            # 1. 建立会话
            session_id = str(uuid.uuid4())
            session = {
                "id": session_id,
                "model": args.model,
                "instructions": instructions,
                "audio": {
                    "input": {"format": {"type": "pcm", "rate": 16000}},
                    "output": {"format": {"type": "pcm_s16le", "rate": 24000},
                               "voice": args.speaker},
                },
            }
            await ws.send(json.dumps({
                "type": "session.create", "event_id": "event_1",
                "session": session,
                # 与官方 demo 对齐：extension 缺失时服务端可能忽略 session 配置
                "extension": {
                    "asr": {"extra": {}},
                    "tts": {"extra": {}},
                    "dialog": {
                        "extra": {
                            "audit_response": "抱歉，这个问题我无法回答。",
                            "enable_loudness_norm": True,
                            "enable_music": False,
                        },
                    },
                },
            }, ensure_ascii=False, separators=(",", ":")))

            # 2. 等待 session.created
            while True:
                ev = json.loads(await ws.recv())
                t = ev.get("type")
                if t == "session.created":
                    print(f"[协议] 会话已建立 dialog_id={ev.get('session', {}).get('id', '')}")
                    break
                if t == "error":
                    print(f"[失败] {json.dumps(ev, ensure_ascii=False)[:300]}")
                    return
                print(f"[跳过] {t}")

            # 3. 发送输入：音频文件（含静音尾巴）或直接文字注入
            FILE_CHUNK = 640
            if args.text:
                speech_id = str(uuid.uuid4())
                await ws.send(json.dumps({
                    "type": "speech_text_buffer.append", "event_id": "event_2a",
                    "speech_id": speech_id, "text": args.text,
                }, ensure_ascii=False))
                await ws.send(json.dumps({
                    "type": "speech_text_buffer.commit", "event_id": "event_2b",
                    "speech_id": speech_id, "text": args.text,
                }, ensure_ascii=False))
                print(f"[文字] 已注入: {args.text}")
                silence_feeder = None
            elif args.audio:
                async def feed_silence():
                    try:
                        while True:
                            await ws.send(json.dumps({
                                "type": "input_audio_buffer.append",
                                "audio": base64.b64encode(b"\x00" * FILE_CHUNK).decode("ascii"),
                            }))
                            await asyncio.sleep(0.02)
                    except Exception:
                        pass

                with wave.open(args.audio, "rb") as w:
                    if w.getframerate() != 16000 or w.getsampwidth() != 2:
                        sys.exit("WAV 必须是 16kHz / 16bit")
                    while True:
                        chunk = w.readframes(FILE_CHUNK // 2)
                        if not chunk:
                            break
                        await ws.send(json.dumps({
                            "type": "input_audio_buffer.append",
                            "audio": base64.b64encode(chunk).decode("ascii"),
                        }))
                        await asyncio.sleep(0.02)
                print("[音频] 已发送，后台持续喂静音直到回复完成")
                silence_feeder = asyncio.create_task(feed_silence())
            else:
                sys.exit("请指定 --audio 或 --text")

            # 4. 接收结果（response.done 或 error 结束）
            with open(args.out_pcm, "wb") as out_pcm:
                first_delta = True
                while True:
                    ev = json.loads(await ws.recv())
                    t = ev.get("type", "")
                    if t == "conversation.item.input_audio_transcription.delta":
                        print(f"{ev.get('delta', '')}", end="", flush=True)
                    elif t == "conversation.item.input_audio_transcription.completed":
                        print(f"\n[识别完成] {ev.get('transcript', '')}")
                    elif t == "response.output_text.delta":
                        if first_delta:
                            print("[译文] ", end="")
                            first_delta = False
                        print(f"{ev.get('delta', '')}", end="", flush=True)
                    elif t == "response.output_text.done":
                        print(f"\n[译文完成] {ev.get('text', '')}")
                    elif t == "response.output_audio.delta":
                        out_pcm.write(base64.b64decode(ev.get("delta", "")))
                    elif t == "response.done":
                        usage = ev.get("usage", {})
                        print(f"[协议] response.done (用量: {json.dumps(usage, ensure_ascii=False)})")
                        break
                    elif t == "error":
                        print(f"[服务器错误] {json.dumps(ev, ensure_ascii=False)[:300]}")
                        break
            if silence_feeder:
                silence_feeder.cancel()
            print(f"[输出] AI 回复语音已存: {args.out_pcm}")

            # 5. 关闭会话
            await ws.send(json.dumps({"type": "session.close", "event_id": "event_3"}))
            print("[协议] 会话已关闭")
    except websockets.exceptions.InvalidStatus as e:
        resp = getattr(e, "response", None)
        body = ""
        try:
            b = getattr(resp, "body", b"")
            body = b.decode("utf-8", errors="replace")[:300] if isinstance(b, (bytes, bytearray)) else ""
        except Exception:
            pass
        print(f"[失败] HTTP {getattr(resp, 'status_code', '?')} {body}")
    except websockets.exceptions.WebSocketException as e:
        print(f"[失败] WebSocket 错误: {e}")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
豆包 AST v4 实时语音翻译 —— 最小自研客户端（学习项目）

协议: wss://openspeech.bytedance.com/api/v4/ast/v2/translate
鉴权: X-Api-Key（新控制台）或 X-Api-App-Id + X-Api-Access-Key（旧控制台）
      + X-Api-Resource-Id + X-Api-Connect-Id
数据: protobuf 二进制帧（WebSocket binary frame = TranslateRequest/TranslateResponse）

用法:
    python client.py --input test.wav --src zh --tgt en
    python client.py --mic --mic-device "麦克风 (Realtek High Definition Audio)" --src zh --tgt en
"""
import argparse
import asyncio
import json
import os
import sys
import uuid
import wave
from pathlib import Path

import websockets
from google.protobuf import descriptor_pb2
from google.protobuf import descriptor_pool
from google.protobuf import message_factory

WS_URL = "wss://openspeech.bytedance.com/api/v4/ast/v2/translate"

# 常量
F_STRING = 9
F_BYTES = 12
F_INT32 = 5
F_BOOL = 8
F_ENUM = 14
F_MESSAGE = 11
L_OPTIONAL = 1

CHUNK_BYTES = 640  # 20ms @ 16kHz 16bit 单声道（官方建议 80ms/包，20ms 更跟手）


def build_schema():
    """用动态描述符构造协议消息（无需 protoc，纯标准库）"""
    fd = descriptor_pb2.FileDescriptorProto()
    fd.name = "ast.proto"
    fd.package = "ast"
    fd.syntax = "proto3"

    # ---- 枚举 Type ----
    en = fd.enum_type.add()
    en.name = "Type"
    for nm, num in [
        ("None", 0), ("StartConnection", 1), ("FinishConnection", 2),
        ("ConnectionStarted", 50), ("ConnectionFailed", 51), ("ConnectionFinished", 52),
        ("StartSession", 100), ("CancelSession", 101), ("FinishSession", 102),
        ("SessionStarted", 150), ("SessionCanceled", 151), ("SessionFinished", 152),
        ("SessionFailed", 153), ("UsageResponse", 154), ("TaskRequest", 200),
        ("UpdateConfig", 201), ("ImageRequest", 202), ("AudioMuted", 250),
        ("SayHello", 300), ("TTSResponse", 352), ("TTSEnded", 359),
        ("ASRResponse", 451), ("ASREnded", 459),
        ("SourceSubtitleResponse", 651), ("TranslationSubtitleResponse", 654),
        ("TranslationSubtitleEnd", 655),
    ]:
        v = en.value.add()
        v.name, v.number = nm, num

    # ---- 消息定义 ----
    def add_msg(name):
        m = fd.message_type.add()
        m.name = name
        return m

    def add_field(m, name, number, ftype, label=L_OPTIONAL, type_name=None):
        f = m.field.add()
        f.name, f.number, f.label = name, number, label
        if type_name:
            f.type, f.type_name = F_MESSAGE, type_name
        else:
            f.type = ftype
        return f

    m = add_msg("RequestMeta")
    for nm, num in [("Endpoint", 1), ("AppKey", 2), ("AppID", 3),
                    ("ResourceID", 4), ("ConnectionID", 5), ("SessionID", 6)]:
        add_field(m, nm, num, F_STRING)
    add_field(m, "Sequence", 7, F_INT32)

    m = add_msg("ResponseMeta")
    add_field(m, "SessionID", 1, F_STRING)
    add_field(m, "Sequence", 2, F_INT32)
    add_field(m, "StatusCode", 3, F_INT32)
    add_field(m, "Message", 4, F_STRING)

    m = add_msg("User")
    add_field(m, "uid", 1, F_STRING)
    add_field(m, "did", 2, F_STRING)
    add_field(m, "platform", 3, F_STRING)
    add_field(m, "sdk_version", 4, F_STRING)
    add_field(m, "app_version", 5, F_STRING)

    m = add_msg("Audio")
    add_field(m, "format", 4, F_STRING)
    add_field(m, "codec", 5, F_STRING)
    add_field(m, "rate", 7, F_INT32)
    add_field(m, "bits", 8, F_INT32)
    add_field(m, "channel", 9, F_INT32)
    add_field(m, "binary_data", 14, F_BYTES)

    m = add_msg("ReqParams")
    add_field(m, "mode", 1, F_STRING)
    add_field(m, "source_language", 2, F_STRING)
    add_field(m, "target_language", 3, F_STRING)
    add_field(m, "speaker_id", 4, F_STRING)
    add_field(m, "speech_rate", 5, F_INT32)

    m = add_msg("TranslateRequest")
    add_field(m, "request_meta", 1, F_MESSAGE, type_name=".ast.RequestMeta")
    add_field(m, "event", 2, F_ENUM)
    m.field[-1].type_name = ".ast.Type"
    add_field(m, "user", 3, F_MESSAGE, type_name=".ast.User")
    add_field(m, "source_audio", 4, F_MESSAGE, type_name=".ast.Audio")
    add_field(m, "target_audio", 5, F_MESSAGE, type_name=".ast.Audio")
    add_field(m, "request", 6, F_MESSAGE, type_name=".ast.ReqParams")

    m = add_msg("TranslateResponse")
    add_field(m, "response_meta", 1, F_MESSAGE, type_name=".ast.ResponseMeta")
    add_field(m, "event", 2, F_ENUM)
    m.field[-1].type_name = ".ast.Type"
    add_field(m, "data", 3, F_BYTES)
    add_field(m, "text", 4, F_STRING)
    add_field(m, "spk_chg", 7, F_BOOL)

    pool = descriptor_pool.DescriptorPool()
    pool.Add(fd)
    return (
        message_factory.GetMessageClass(pool.FindMessageTypeByName("ast.TranslateRequest")),
        message_factory.GetMessageClass(pool.FindMessageTypeByName("ast.TranslateResponse")),
        pool.FindEnumTypeByName("ast.Type").values_by_name,
    )


TranslateRequest, TranslateResponse, _EVENT_DESCRIPTORS = build_schema()
EVENTS = {k: v.number for k, v in _EVENT_DESCRIPTORS.items()}  # protobuf 7.x: 转成 int


def load_config(path):
    p = Path(path)
    if not p.exists():
        sys.exit(f"缺少配置文件 {p}，请复制 config.example.json 为 config.json 并填入自己的凭证")
    cfg = json.loads(p.read_text(encoding="utf-8"))
    for key in ("app_key", "resource_id"):
        if not cfg.get(key) or "你的" in str(cfg.get(key)):
            sys.exit(f"config.json 中 {key} 未填写，请参考 README.md 注册火山引擎并获取凭证")
    return cfg


def build_auth_headers(cfg):
    headers = {
        "X-Api-Resource-Id": cfg["resource_id"],
        "X-Api-Connect-Id": str(uuid.uuid4()),
    }
    if cfg.get("access_key"):
        headers["X-Api-App-Id"] = cfg["app_key"]
        headers["X-Api-Access-Key"] = cfg["access_key"]
    else:
        headers["X-Api-Key"] = cfg["app_key"]
    return headers


def make_request(event, session_id, seq, cfg, audio_bytes=b""):
    req = TranslateRequest()
    req.request_meta.SessionID = session_id
    req.request_meta.Sequence = seq
    req.event = EVENTS[event]
    req.user.uid = "my-client"
    req.user.did = "my-client"
    req.user.platform = "python-demo"
    req.user.sdk_version = "1.0"
    if event == "StartSession":
        req.source_audio.format = "wav"
        req.source_audio.codec = "raw"
        req.source_audio.rate = 16000
        req.source_audio.bits = 16
        req.source_audio.channel = 1
        req.request.mode = cfg.get("mode", "s2t")
        req.request.source_language = cfg["source_language"]
        req.request.target_language = cfg["target_language"]
        # 指定公版音色可跳过"复刻输入音色"环节，TTS 更快更稳
        if cfg.get("speaker_id"):
            req.request.speaker_id = cfg["speaker_id"]
        if cfg.get("mode") == "s2s":
            # s2s: 声明期望返回的合成语音格式
            req.target_audio.format = "pcm"
            req.target_audio.rate = 16000
            req.target_audio.bits = 16
            req.target_audio.channel = 1
    elif audio_bytes:
        req.source_audio.binary_data = audio_bytes
    return req


async def handle_response(ws, out_pcm, playback=None):
    """接收服务端事件直到会话结束"""
    async for raw in ws:
        resp = TranslateResponse()
        resp.ParseFromString(raw)
        ev = resp.event
        if ev == EVENTS["SessionStarted"]:
            print("[协议] 会话已建立 (SessionStarted)")
        elif ev == EVENTS["SessionFailed"]:
            print(f"[协议] 会话失败 (SessionFailed): {resp.response_meta.Message}")
        elif ev == EVENTS["ASRResponse"]:
            print(f"[识别] {resp.text}")
        elif ev == EVENTS["TranslationSubtitleResponse"]:
            print(f"[译文] {resp.text}")
        elif ev == EVENTS["SourceSubtitleResponse"]:
            print(f"[原文] {resp.text}")
        elif ev == EVENTS["TTSResponse"] and resp.data:
            out_pcm.write(resp.data)
            if playback and playback.stdin:
                playback.stdin.write(resp.data)
                await playback.stdin.drain()
        elif ev == EVENTS["UsageResponse"]:
            print(f"[用量] {resp.response_meta.Message}")
        elif ev == EVENTS["SessionFinished"]:
            print("[协议] 会话已结束 (SessionFinished)")
            return
        elif resp.text:
            print(f"[事件{ev}] {resp.text}")


async def feed_wav(ws, session_id, cfg, wav_path, seq):
    if not os.path.exists(wav_path):
        print(f"[错误] 音频文件不存在: {wav_path}")
        return
    try:
        w = wave.open(str(wav_path), "rb")
    except wave.Error as e:
        print(f"[错误] 无法读取 WAV: {e}")
        return
    with w:
        if w.getframerate() != 16000 or w.getsampwidth() != 2 or w.getnchannels() != 1:
            print("[错误] WAV 必须是 16kHz / 16bit / 单声道 (ffmpeg -i in.mp3 -ar 16000 -ac 1 -sample_fmt s16 out.wav)")
            return
        while True:
            chunk = w.readframes(CHUNK_BYTES // 2)
            if not chunk:
                break
            await ws.send(make_request("TaskRequest", session_id, seq[0], cfg, chunk).SerializeToString())
            seq[0] += 1
            await asyncio.sleep(0.02)  # 模拟实时语速


async def feed_mic(ws, session_id, cfg, ffmpeg_path, mic_device, seq):
    cmd = [
        ffmpeg_path, "-loglevel", "error", "-f", "dshow",
        "-i", f"audio={mic_device}",
        "-ar", "16000", "-ac", "1", "-f", "s16le", "pipe:1",
    ]
    proc = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.PIPE)
    while True:
        chunk = await proc.stdout.read(CHUNK_BYTES)
        if not chunk:
            break
        await ws.send(make_request("TaskRequest", session_id, seq[0], cfg, chunk).SerializeToString())
        seq[0] += 1


def find_ffmpeg():
    import shutil
    if shutil.which("ffmpeg"):
        return "ffmpeg"
    for p in (r"E:\Program Files\Youyi\ffmpeg.exe",
              r"E:\SteamLibrary\steamapps\common\Youyi\ffmpeg.exe"):
        if os.path.exists(p):
            return p
    sys.exit("找不到 ffmpeg（-mic 模式需要），请用 --ffmpeg 指定路径")


def find_mpv():
    import shutil
    if shutil.which("mpv"):
        return "mpv"
    for p in (r"E:\Program Files\Youyi\mpv.exe",
              r"E:\SteamLibrary\steamapps\common\Youyi\mpv.exe"):
        if os.path.exists(p):
            return p
    return None


async def main():
    ap = argparse.ArgumentParser(description="豆包 AST v4 实时翻译最小客户端")
    ap.add_argument("--config", default="config.json")
    ap.add_argument("--input", help="16kHz 单声道 WAV 文件")
    ap.add_argument("--mic", action="store_true", help="从麦克风实时采集")
    ap.add_argument("--mic-device", default="麦克风 (Realtek High Definition Audio)")
    ap.add_argument("--ffmpeg", default=None)
    ap.add_argument("--src", default="zh")
    ap.add_argument("--tgt", default="en")
    ap.add_argument("--mode", default="s2t", choices=["s2t", "s2s"])
    ap.add_argument("--out-pcm", default="translated_audio.pcm", help="s2s 模式下合成语音输出")
    ap.add_argument("--playback-device", default="wasapi/{a26cc4e6-946b-43b1-9b74-f2ca99400394}",
                    help="s2s 合成语音实时播放目标（mpv 设备名；默认 CABLE-A Input 注入游戏）")
    ap.add_argument("--speaker", default="zh_male_jingqiangkanye_emo_mars_bigtts",
                    help="s2s 公版音色（留空则复刻说话人音色，延迟更高）")
    args = ap.parse_args()

    cfg = load_config(args.config)
    cfg.update({"source_language": args.src, "target_language": args.tgt, "mode": args.mode})
    if args.mode == "s2s":
        cfg["speaker_id"] = args.speaker

    attempt = 0
    while True:
        attempt += 1
        if attempt > 1:
            wait = min(2 ** attempt, 15)
            print(f"[重连] {wait} 秒后第 {attempt} 次尝试...")
            await asyncio.sleep(wait)
        try:
            await run_session(cfg, args)
        except (websockets.exceptions.ConnectionClosed, ConnectionResetError, OSError) as e:
            if attempt >= 5:
                print(f"[重连] 已达 5 次重试上限，退出（{type(e).__name__}）")
                break
            print(f"[重连] 连接中断（{type(e).__name__}），准备重连...")
            continue
        except websockets.exceptions.WebSocketException as e:
            print(f"[失败] WebSocket 错误: {e}")
        break


async def run_session(cfg, args):
    print(f"[连接] {WS_URL}")
    print(f"[鉴权] {list(build_auth_headers(cfg).keys())}")
    try:
        async with websockets.connect(
            WS_URL, additional_headers=build_auth_headers(cfg),
            max_size=100_000_000, open_timeout=10,
        ) as ws:
            print("[连接] WebSocket 握手成功")
            session_id = str(uuid.uuid4())
            seq = [1]
            await ws.send(make_request("StartSession", session_id, seq[0], cfg).SerializeToString())
            seq[0] += 1

            # 按官方文档：必须等 SessionStarted 才能发音频
            while True:
                raw = await asyncio.wait_for(ws.recv(), timeout=15)
                resp = TranslateResponse()
                resp.ParseFromString(raw)
                if resp.event == EVENTS["SessionStarted"]:
                    print("[协议] 会话已建立 (SessionStarted)")
                    break
                if resp.event == EVENTS["SessionFailed"]:
                    print(f"[协议] 会话失败 (SessionFailed): code={resp.response_meta.StatusCode} {resp.response_meta.Message}")
                    return
                print(f"[协议] 建联前事件: {resp.event}")

            with open(args.out_pcm, "wb") as out_pcm:
                playback = None
                if cfg.get("mode") == "s2s":
                    mpv = find_mpv()
                    if mpv:
                        playback = await asyncio.create_subprocess_exec(
                            mpv, "--no-terminal", "--no-video", "--cache=no",
                            "--really-quiet", "--audio-buffer=0.03",
                            "--demuxer=rawaudio",
                            "--demuxer-rawaudio-format=s16le",
                            "--demuxer-rawaudio-rate=16000",
                            "--demuxer-rawaudio-channels=1",
                            "--audio-device=" + args.playback_device, "-",
                            stdin=asyncio.subprocess.PIPE,
                            stdout=asyncio.subprocess.DEVNULL,
                            stderr=asyncio.subprocess.DEVNULL)
                        print(f"[播放] 合成语音将实时播放到: {args.playback_device}")
                    else:
                        print("[提示] 未找到 mpv，合成语音仅保存文件")
                receiver = asyncio.create_task(handle_response(ws, out_pcm, playback))
                if args.mic:
                    ff = args.ffmpeg or find_ffmpeg()
                    feeder = asyncio.create_task(feed_mic(ws, session_id, cfg, ff, args.mic_device, seq))
                elif args.input:
                    feeder = asyncio.create_task(feed_wav(ws, session_id, cfg, args.input, seq))
                else:
                    sys.exit("请指定 --input 或 --mic")
                try:
                    await feeder
                finally:
                    if playback:
                        try:
                            playback.stdin.close()
                        except Exception:
                            pass
                        try:
                            await asyncio.wait_for(playback.wait(), timeout=5)
                        except Exception:
                            playback.kill()
                await ws.send(make_request("FinishSession", session_id, seq[0], cfg).SerializeToString())
                try:
                    await asyncio.wait_for(receiver, timeout=10)
                except asyncio.TimeoutError:
                    print("[提示] 等待服务端收尾超时")
    except websockets.exceptions.InvalidStatus as e:
        resp = getattr(e, "response", None)
        print(f"[失败] WebSocket 升级被拒绝 (HTTP {getattr(resp, 'status_code', '?')})")
        body = None
        for attr in ("body",):
            try:
                b = getattr(resp, attr, None)
                if b:
                    body = b.decode("utf-8", errors="replace") if isinstance(b, (bytes, bytearray)) else str(b)
                    break
            except Exception:
                pass
        if body:
            print(f"[服务器消息] {body[:500]}")
        print("      鉴权失败时：新控制台用 X-Api-Key；旧控制台用 X-Api-App-Id + X-Api-Access-Key")
        print("      请确认 config.json 的 app_key / access_key / resource_id 是否正确")
    except TimeoutError:
        print("[失败] 连接超时，请检查网络")
    # 注意：ConnectionClosed/ConnectionResetError 不在此捕获，
    # 向上抛给 main() 的自动重连循环处理


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass

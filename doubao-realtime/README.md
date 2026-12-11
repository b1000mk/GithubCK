# 豆包 AST v4 实时语音翻译 —— 自研学习客户端

基于火山引擎公开 API 协议实现的**最小实时语音翻译客户端**（学习项目）。
不依赖任何第三方 SDK 代码，仅用标准库 `websockets` + `protobuf`，协议消息由运行时动态构造。

## 技术要点

```
麦克风/WAV (PCM 16kHz 16bit 单声道)
   │  每 100ms 一块 (3200 字节)
   ▼
WebSocket 二进制帧 (protobuf TranslateRequest, event=TaskRequest)
   │
   ▼
wss://openspeech.bytedance.com/api/v4/ast/v2/translate   ← TLS 加密的 WebSocket
   │
   ▼
字幕事件 (TranslationSubtitleResponse, 含译文文本) / 合成语音 (TTSResponse, s2s 模式)
```

- **握手**：HTTP `Upgrade: websocket` → `101 Switching Protocols`，之后同一条 TCP 连接收发二进制帧
- **鉴权**：`X-Api-Key`（新控制台）或 `X-Api-App-Id` + `X-Api-Access-Key`（旧控制台）+ `X-Api-Resource-Id` + 随机 `X-Api-Connect-Id`
- **会话流**：`StartSession`(100) → 收到 `SessionStarted`(150) → 连续 `TaskRequest`(200) → `FinishSession`(102)
- **协议定义**：见 `ast.proto`

## 前置条件

```powershell
pip install websockets protobuf
```

## 获取凭证（用自己的账号）

1. 注册并实名认证火山引擎账号：https://console.volcengine.com
2. 开通「语音技术」中的 **机器翻译-实时语音翻译（AST）**，获取 **Resource ID**
3. 在「访问控制/API 密钥」创建应用，获得 **AppID + Access Token**（旧控制台）或 **API Key**（新控制台）
4. 复制 `config.example.json` 为 `config.json` 并填入凭证

> 新用户通常有免费试用额度，具体以控制台为准。`config.json` 已被 .gitignore 排除，**不要提交到公开仓库**。

## 用法

```powershell
# 文件模式（准备 16kHz 单声道 WAV）
ffmpeg -i 你的音频.mp3 -ar 16000 -ac 1 -sample_fmt s16 test.wav
python client.py --input test.wav --src zh --tgt en

# 麦克风实时模式
python client.py --mic --src zh --tgt en

# 语音到合成语音（s2s，需配置 speaker_id）
python client.py --input test.wav --mode s2s --out-pcm out.pcm
```

## 学习路线建议

1. 先跑一次带错误凭证的运行 → 观察握手被 401 拒绝（体会鉴权在 WebSocket 升级阶段就发生）
2. 填入真凭证 → 观察完整会话事件流
3. 抓包（pktmon/Wireshark）对比 TLS ClientHello 里的 SNI 域名和 `Upgrade` 头
4. 改 `ast.proto` 字段（热词、术语表）观察效果变化

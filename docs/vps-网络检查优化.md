# VPS 网络检查与优化草案

> 对象：日本 VPS（177.3.92.219，Debian 12，3X-UI + Reality/Trojan + BBRv3）
> 日期：2026-11-13
> ⚠️ 本文含服务器 IP/端口，若仓库公开请自行脱敏。

## 第一阶段：现状检查（只读为主，不改任何配置）

| # | 项目 | 方法 | 依据 |
|---|------|------|------|
| 1 | 前置准备 | 退出 Clash（tasklist 查 mihomo/clash-verge），确认密钥 `~/.ssh/vps-jp` 可用 | TUN 劫持教训 |
| 2 | 服务器健康 | uptime、内核版本、x-ui/fail2ban/cron 状态、磁盘/内存、800GB 流量用了多少 | 已跑 1 个多月 |
| 3 | 端口监听 | `ss -tlnp` 核对 22/80/443/2096/43487/44367/44368 | 安全组曾挡端口 |
| 4 | 证书续期复查 | `openssl x509 -dates -noout /root/cert/ip/fullchain.pem` | 10-12 首次自动续期后从未复查 |
| 5 | 配置漂移检查 | DB vs config.json：spiderX、Reality 私钥哈希、Trojan 密码哈希 | 两次漂移事故教训 |
| 6 | 端到端连通 | 本机 xray CLI + socks5h → generate_204，Reality 44367 + Trojan 44368 双节点各测 | 基线 0.29s / 0.36s |
| 7 | 线路质量 | ping 延迟/丢包（本地→服务器）；回程路由（服务器→本地运营商，mtr） | 回程对国内体验影响大 |
| 8 | 带宽实测 | 测速站对照实验法（同节点、同时段、多次取中位数） | 测速站数据易误导 |
| 9 | 安全复查 | fail2ban 状态、auth.log 异常登录、SSH 密码登录是否仍禁用 | 加固后未复查 |

## 第二阶段：优化（每项先测基线 → 改 → 复测对比）

1. **BBRv3 参数核查** — 确认 congestion_control=bbr + fq 仍在；ECN 建议关（国内线路易丢包放大重传）；可开 tcp_fastopen=3
2. **网卡 offload** — `ethtool -k` 检查，LRO 建议关，GRO/GSO/TSO 保留
3. **MTU/PMTU 探测** — 排除实际线路 MTU 低于 1500 导致的分片黑洞
4. **sysctl 缓冲** — rmem/wmem 适度上调（1G 内存机器要克制）
5. **组件更新** — 3X-UI / Xray / bbrv3 内核（更新前先备份 config.json 和 SQLite db）
6. **客户端侧** — v2rayN 的 Xray 内核版本；手机 NekoBox 老内核（sing-box 1.4.2）是历史痛点

## 内置避坑清单

- 面板保存任何入站 → 立即核对 config.json 参数（漂移史：spiderX、私钥、Trojan 密码都漂过）
- 动安全组前先确认 22 端口放行规则在，防 SSH 锁门
- 每次验节点前先确认 Clash 已退干净

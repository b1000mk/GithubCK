# 个人网站 my-homepage 设计文档

- 日期：2026-09-05
- 状态：设计已确认，待实施
- 相关技能：design-taste-frontend、minimalist-ui（taste-skill 已全局安装）

## 1. 目标

给 b1000mk 做一个**个人主页**（单页静态网站），风格为**苹果式极简**，部署在 Cloudflare Pages，通过 GitHub 仓库 + Git 集成实现自动更新。

## 2. 已确认的需求

| 项 | 决定 |
|---|---|
| 用途 | 个人主页（一页式） |
| 风格 | 苹果式极简（生成代码时遵循 taste-skill 的 design-taste-frontend + minimalist-ui 规范） |
| 名字 | b1000mk |
| 头像 | 字母「B」灰底白字圆形头像（纯 CSS 生成，不需要图片） |
| 一句话介绍 | 「路漫漫其修远」 |
| 项目展示 | 2 张卡片：cfnew 面板、GithubCK 仓库 |
| 联系方式 | 仅 GitHub（github.com/b1000mk） |
| 页脚 | © 2026 b1000mk · Powered by Cloudflare Pages |
| 托管 | Cloudflare Pages（Git 集成，自动部署） |
| 域名 | 先用 Pages 自动分配的 xxx.pages.dev；以后可选绑 pomiao.de5.net |

## 3. 页面结构（自上而下）

1. **头部**：圆形字母 B 头像 → 大标题 b1000mk → 一句话介绍「路漫漫其修远」
2. **我的项目**：两张圆角白卡片（点击跳转）
   - cfnew 面板 → 链接 GitHub 仓库 b1000mk/my-cfnew
   - GithubCK → 链接 github.com/b1000mk/GithubCK
3. **找到我**：GitHub 图标链接
4. **页脚**：© 2026 b1000mk · Powered by Cloudflare Pages

> 隐私说明：cfnew 面板网址含 UUID（相当于访问密钥），公开放在个人主页有风险，故卡片链接到 GitHub 仓库而非面板本身。

## 4. 视觉规范（苹果风）

- 背景色：`#f5f5f7`（苹果官网灰白）
- 标题色：`#1d1d1f`，大字号、粗体
- 卡片：白底、圆角 18px、轻微阴影
- 字体：系统默认字体栈（Windows 微软雅黑 / 苹果设备 SF）
- 动效：页面淡入、卡片悬停微微上浮（克制，不花哨）
- 响应式：手机 / 平板 / 电脑自适应
- 遵循已安装技能 design-taste-frontend 与 minimalist-ui 的规范，避免「AI 烂大街」元素（渐变堆积、超大阴影、模板感布局等）

## 5. 技术方案与文件结构

纯静态 HTML + CSS，无构建工具、无 JavaScript 框架。

```
e:\homepage\              ← 新文件夹，独立 git 仓库（不与 e:\GithubCK 嵌套）
├── index.html            ← 页面内容
├── style.css             ← 样式
└── README.md             ← 仓库说明
```

## 6. 部署流程（与 cfnew 迁移同套路）

1. 生成上述 3 个文件到 `e:\homepage\`
2. GitHub 新建空仓库 `b1000mk/my-homepage`（不勾选初始化 README）
3. 本地 `git init` → add → commit → push（AI 指导用户执行）
4. Cloudflare Pages → 连接到 Git → 选 my-homepage → 构建命令留空、输出目录留空 → 部署
5. 得到 `https://my-homepage-xxxx.pages.dev`（xxxx 为 Pages 自动生成的随机串）测试访问
6. 可选：绑自定义域名（pomiao.de5.net 等），流程照 cfnew 迁移

## 7. 维护方式

- 改内容：用户提出 → AI 改文件 → git push → Pages 1 分钟内自动更新
- 有 git 历史记录，改错可回退

## 8. 明确不做（YAGNI）

- 深色模式（以后想要再加）
- 博客 / 多页面
- 评论、访问统计
- 照片头像（用字母头像代替）
- JavaScript 框架（React 等）

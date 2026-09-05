# my-homepage 个人网站实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为 b1000mk 建一个苹果式极简个人主页（单页静态网站），部署到 Cloudflare Pages 并绑定 GitHub 自动更新。

**Architecture:** 纯静态 HTML + CSS，无构建工具、无 JS 框架。本地独立 git 仓库 `e:\homepage\`，推送到 GitHub 仓库 `b1000mk/my-homepage`，Cloudflare Pages 通过 Git 集成自动部署 main 分支。

**Tech Stack:** HTML5 + CSS3（系统字体栈、CSS Grid、CSS 动画）。设计规范遵循已全局安装的 taste-skill 技能（`design-taste-frontend` 与 `minimalist-ui`，写样式前先用 Skill 工具加载）。

**依据设计文档：** `docs/superpowers/specs/2026-09-05-personal-website-design.md`

---

### Task 1: 创建目录与仓库骨架

**Files:**
- Create: `e:\homepage\README.md`

- [ ] **Step 1: 创建目录并初始化 git 仓库**

```cmd
mkdir e:\homepage
cd /d e:\homepage
git init
git branch -M main
```

Expected: `Initialized empty Git repository in E:/homepage/.git/`

- [ ] **Step 2: 写 README.md**

`e:\homepage\README.md` 完整内容：

```markdown
# my-homepage

b1000mk 的个人主页 —— 苹果式极简风格，纯静态 HTML/CSS。

## 部署

托管于 Cloudflare Pages（Git 集成），推送到 main 分支后自动部署。

## 目录

- `index.html` — 页面内容
- `style.css` — 样式
```

- [ ] **Step 3: 首次提交**

```cmd
cd /d e:\homepage
git add README.md
git commit -m "docs: 添加仓库说明"
```

Expected: `1 file changed` 提交成功。

---

### Task 2: index.html 页面结构

**Files:**
- Create: `e:\homepage\index.html`

写代码前先用 Skill 工具加载 `minimalist-ui`（极简风格规范），并遵守 `design-taste-frontend` 的禁令（页面内零 em-dash、无自绘 SVG 图标、无版本号标签、无装饰性滚动提示等）。

- [ ] **Step 1: 写 index.html**

`e:\homepage\index.html` 完整内容：

```html
<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>b1000mk · 个人主页</title>
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <main class="page">

    <header class="hero">
      <div class="avatar" aria-hidden="true">B</div>
      <h1 class="name">b1000mk</h1>
      <p class="tagline">路漫漫其修远</p>
    </header>

    <section class="projects">
      <h2 class="section-title">我的项目</h2>
      <div class="card-grid">
        <a class="card" href="https://github.com/b1000mk/my-cfnew" target="_blank" rel="noopener">
          <h3 class="card-title">cfnew 面板</h3>
          <p class="card-desc">Cloudflare Workers / Pages 订阅转换面板，自动更新部署</p>
        </a>
        <a class="card" href="https://github.com/b1000mk/GithubCK" target="_blank" rel="noopener">
          <h3 class="card-title">GithubCK</h3>
          <p class="card-desc">我的第一个 GitHub 仓库，Git 学习笔记与小工具</p>
        </a>
      </div>
    </section>

    <section class="contact">
      <h2 class="section-title">找到我</h2>
      <a class="contact-link" href="https://github.com/b1000mk" target="_blank" rel="noopener">
        GitHub · github.com/b1000mk
      </a>
    </section>

    <footer class="footer">
      © 2026 b1000mk · Powered by Cloudflare Pages
    </footer>

  </main>
</body>
</html>
```

- [ ] **Step 2: 浏览器验证结构**

Run: 双击 `e:\homepage\index.html`（或 `start e:\homepage\index.html`）
Expected: 页面能打开，依次显示「B 头像 / b1000mk / 路漫漫其修远 / 我的项目两张卡片 / 找到我 / 页脚」。此时无样式（样式在 Task 3），文字堆叠属正常。

- [ ] **Step 3: 提交**

```cmd
cd /d e:\homepage
git add index.html
git commit -m "feat: 添加页面结构"
```

---

### Task 3: style.css 苹果式极简样式

**Files:**
- Create: `e:\homepage\style.css`

- [ ] **Step 1: 写 style.css**

`e:\homepage\style.css` 完整内容：

```css
/* my-homepage 苹果式极简样式 */
:root {
  --bg: #f5f5f7;
  --ink: #1d1d1f;
  --ink-soft: #6e6e73;
  --card: #ffffff;
  --accent: #0071e3;
}

* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

body {
  background: var(--bg);
  color: var(--ink);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Microsoft YaHei", "PingFang SC", sans-serif;
  line-height: 1.6;
  -webkit-font-smoothing: antialiased;
}

.page {
  max-width: 720px;
  margin: 0 auto;
  padding: 0 24px;
}

/* 头部 */
.hero {
  text-align: center;
  padding: 120px 0 64px;
  animation: fadeUp 0.8s ease both;
}

.avatar {
  width: 96px;
  height: 96px;
  margin: 0 auto 32px;
  border-radius: 50%;
  background: var(--ink);
  color: #ffffff;
  font-size: 44px;
  font-weight: 600;
  display: flex;
  align-items: center;
  justify-content: center;
}

.name {
  font-size: 48px;
  font-weight: 700;
  letter-spacing: -0.02em;
}

.tagline {
  margin-top: 12px;
  font-size: 20px;
  color: var(--ink-soft);
}

/* 区块标题 */
.section-title {
  font-size: 24px;
  font-weight: 700;
  margin: 48px 0 20px;
  text-align: center;
}

/* 项目卡片 */
.card-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 20px;
}

.card {
  background: var(--card);
  border-radius: 18px;
  padding: 28px 24px;
  text-decoration: none;
  color: inherit;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04);
  transition: transform 0.25s ease, box-shadow 0.25s ease;
}

.card:hover {
  transform: translateY(-4px);
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.08);
}

.card-title {
  font-size: 20px;
  font-weight: 600;
  margin-bottom: 8px;
}

.card-desc {
  font-size: 15px;
  color: var(--ink-soft);
}

/* 联系方式 */
.contact {
  text-align: center;
}

.contact-link {
  color: var(--accent);
  text-decoration: none;
  font-size: 17px;
}

.contact-link:hover {
  text-decoration: underline;
}

/* 页脚 */
.footer {
  margin-top: 96px;
  padding: 32px 0 40px;
  text-align: center;
  font-size: 13px;
  color: var(--ink-soft);
}

/* 动效 */
@keyframes fadeUp {
  from { opacity: 0; transform: translateY(16px); }
  to   { opacity: 1; transform: translateY(0); }
}

/* 手机适配 */
@media (max-width: 600px) {
  .hero { padding: 72px 0 40px; }
  .name { font-size: 36px; }
  .tagline { font-size: 17px; }
}
```

- [ ] **Step 2: 浏览器验证样式**

Run: 刷新 `index.html`
Expected: 灰白背景 `#f5f5f7`、圆形黑底白字 B 头像居中、大标题粗体、两张白底圆角卡片并排、卡片悬停微微上浮、页面打开有淡入动画。

- [ ] **Step 3: 手机适配验证**

Run: 浏览器按 F12 打开开发者工具 → 点左上角「设备工具栏」图标（Ctrl+Shift+M）→ 选 iPhone 尺寸
Expected: 卡片自动变单列堆叠，标题字号变小，无横向滚动条。

- [ ] **Step 4: 对照 taste-skill 禁令自检**

检查页面可见文本与结构：无 em-dash（—）、无版本号标签、无「Scroll to explore」类滚动提示、无装饰性小圆点、无手绘 SVG 图标、无渐变、无重阴影。
Expected: 全部通过（本计划代码已按此规范编写，逐项确认即可）。

- [ ] **Step 5: 提交**

```cmd
cd /d e:\homepage
git add style.css
git commit -m "feat: 添加苹果式极简样式"
```

---

### Task 4: 推送到 GitHub 仓库 my-homepage

**用户操作（网页）：**
- [ ] **Step 1: 在 GitHub 创建空仓库**

打开 https://github.com/new → Repository name 填 `my-homepage` → Public → **不勾选** Add a README file → Create repository。

Expected: 跳到空仓库页，显示「Quick setup」和两行推送命令。

- [ ] **Step 2: 关联远程并推送**

```cmd
cd /d e:\homepage
git remote add origin https://github.com/b1000mk/my-homepage.git
git push -u origin main
```

Expected: 出现登录提示则用 GitHub 账号登录；最后显示 `Branch 'main' set up to track 'origin/main'`。

- [ ] **Step 3: 验证仓库内容**

Run: 刷新 GitHub 仓库页
Expected: 能看到 README.md、index.html、style.css 三个文件，以及 3 次提交记录。

---

### Task 5: Cloudflare Pages 部署

**用户操作（网页，与 cfnew 迁移同套路）：**

- [ ] **Step 1: 创建 Pages 项目**

打开 https://dash.cloudflare.com → Workers & Pages → Create application → Pages → **Connect to Git** → 授权选 GitHub 账号 → 选仓库 `my-homepage` → Begin setup。

- [ ] **Step 2: 构建设置**

| 项 | 填法 |
|---|---|
| Project name | `my-homepage` |
| Production branch | `main` |
| Framework preset | `None` |
| Build command | **留空** |
| Build output directory | **留空**（纯静态，发布仓库根目录） |

→ Save and Deploy。

- [ ] **Step 3: 验证上线**

Expected: 部署完成显示 `https://my-homepage-xxxx.pages.dev`（xxxx 为随机串）→ 打开该网址，页面与本地预览一致，手机访问也正常。

- [ ] **Step 4: （可选，以后再做）绑自定义域名**

Custom domains → Set up a custom domain → 输入 pomiao.de5.net → 流程照 cfnew 迁移（DNS 自动建记录）。

---

## 完成标准

1. `https://my-homepage-xxxx.pages.dev` 正常显示苹果风个人主页
2. 手机/电脑自适应正常
3. 本地改文件 → push → Pages 1 分钟内自动更新（用改 README 验证一次）
4. 无 taste-skill 禁令元素

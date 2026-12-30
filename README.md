# Qioniao Skills · 雀鸟开源创意 Agent Skills 合集

> **原创作者**：陈磊 (Lei Chan) · 雀鸟电影公司（Qioniao Film Company）
> **小红书**：`@雀鸟` ｜ **GitHub**：[8nineplus-ai/qioniao-skills](https://github.com/8nineplus-ai/qioniao-skills) ｜ **协议**：MIT License

由贵州凯里 **雀鸟电影公司（Qioniao Film Company）** 实战沉淀并持续开源的创意视觉、动态长卷与电影级微缩动效 Agent Skills。每一个 Skill 都来自真实上线作品的完整生产管线，提供**可复现提示词骨架 ＋ 零黑箱开箱 Python 工具 ＋ 实测平台分发避坑手册**，同步上架小红书 **Red SkillHub** 与本 GitHub 公开仓库。

---

## 一键安装（支持 Claude Code / Codex / Cursor / Antigravity / Red Skill）

```bash
# 查看本仓库全部可安装 Skill
npx skills add 8nineplus-ai/qioniao-skills --list

# 安装单个 Skill（示例）
npx skills add 8nineplus-ai/qioniao-skills --skill infinite-living-scroll
npx skills add 8nineplus-ai/qioniao-skills --skill disco-diorama-25d
```

也可直接克隆本仓库，将 `skills/<skill-name>` 拷贝到你的 Agent Skills 目录，或直接打包上传至小红书 Red SkillHub。

---

## 已收录开源 Skills

| Skill ID | 中文名称 | 版本 | 核心能力与适用场景 | 入口文档 |
| :--- | :--- | :---: | :--- | :--- |
| **`infinite-living-scroll`** | **无限循环动态长卷工坊** | `v1.0.0` | 把家乡老街、古镇廊桥、夜市巷弄做成《动态清明上河图》式 360° 零跳变无限循环动态长卷：四层水平基线锁死 ＋ 25% 重叠接龙与双端收口无缝拼卷 ＋ 2×2 房间微剧场与绿幕角色循环动效 ＋ 严格匀速横移 ＋ 48kHz 随镜头由右向左流动的空间声景混音 | [SKILL.md](skills/infinite-living-scroll/SKILL.md) |
| **`disco-diorama-25d`** | **2.5D极乐迪斯科微缩动图工坊** | `v1.4.2` | 把真实街景、家乡地标或电影名场面做成《极乐迪斯科》电影级 45° 高俯角宽幅压黑油画 2.5D 微缩动态场景：小人比例 7%–11% 锁死 ＋ 1/4 黑柔电影光影 ＋ Clean Plate 局部无缝擦人 ＋ 2×2 原地闭合循环逐帧活人动效 ＋ 多平台合集/Live/≤5MB GIF 导出 | [SKILL.md](skills/disco-diorama-25d/SKILL.md) |

---

## 本地运行环境与自测

两个 Skill 的本地合成脚本均只需要最基础的 Python 视觉与音视频工具链：

```bash
pip install opencv-python numpy
# macOS 安装 ffmpeg
brew install ffmpeg

# 运行无限循环长卷引擎端到端自测（覆盖 stitch / grid / render / qa / audio / pack 全 6 步）
python3 -m unittest discover -s skills/infinite-living-scroll/tests -v
```

---

## 版本更新日志

- **`v1.0.0`（2026-12-30）**
  - 新增 **`infinite-living-scroll`（v1.0.0）**《无限循环动态长卷工坊》：完整开源 6 步生产闭环、提示词蓝图、`infinite_scroll_studio.py` 与端到端自动化测试。
  - 升级 **`disco-diorama-25d`（v1.4.2）**：统一补齐作者署名、官方 GitHub 源地址与 MIT License，与小红书 Red SkillHub 同步版本。

---

## 作者与版权

- **Copyright (c) 2026 陈磊 (Lei Chan) · 雀鸟电影公司 (Qioniao Film Company)**
- 本仓库所有公开 Skill 文档与工具脚本均采用 **[MIT License](LICENSE)** 开源。
- 欢迎用于个人创作、社群活动与商业项目；如做二次分发、合集收录或改版发布，请保留原作者署名（**陈磊 / 雀鸟电影公司 / `@雀鸟`**）与本仓库链接（`https://github.com/8nineplus-ai/qioniao-skills`）。

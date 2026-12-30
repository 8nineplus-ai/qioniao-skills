---
name: disco-diorama-25d
version: "1.4.2"
description: 把任意真实街景、家乡地标或电影名场面，严格按「正统高俯角 45° 宽幅微缩比例（小人仅占画面 7%–11%）+ 65%–80% 压黑孤岛与冷暖双色电影光影 + 柔和 1/4 黑柔胶片油画 + 局部干净底板与 2×2 原地闭合循环逐帧活人动效」做成《极乐迪斯科》电影级 2.5D 微缩动态场景，并一键导出 1080p 合集视频、3s Live 素材、≤5MB 公众号 GIF 与循环 WebP。
license: MIT
metadata:
  author: "陈磊 (Lei Chan) · 雀鸟电影公司 (Qioniao Film Company)"
  xiaohongshu: "@雀鸟"
  github: "https://github.com/8nineplus-ai/qioniao-skills"
  skill_path: "skills/disco-diorama-25d"
  version: "1.4.2"
  license: "MIT"
---

# 2.5D 极乐迪斯科微缩动图工坊（`disco-diorama-25d`）

> **原创作者**：陈磊 (Lei Chan) · 雀鸟电影公司（Qioniao Film Company）｜小红书：`@雀鸟`｜开源仓库：[8nineplus-ai/qioniao-skills](https://github.com/8nineplus-ai/qioniao-skills)｜开源协议：MIT（免费使用与二创，分发请保留原作者署名与 LICENSE）。

把任何**真实存在的地方、家乡老城或电影名场面**，重建成真正具备《极乐迪斯科》（*Disco Elysium*）与 90 年代文艺电影灵魂的**宽幅 45° 暗调厚涂油画 2.5D 微缩世界**——零视频算力烧钱，用**严格控比例、控压黑、控冷暖电影光、控原地闭合循环动作**的 6 步管线，直接产出能无限无缝循环播放的电影微缩动图。

---

## 六条不可妥协的视觉与循环铁律（防跑偏、防太锐、防穿帮）

1. **铁律一 · 正统高俯角 45° 宽幅微缩比例（拉远镜头！小人仅占画面 `7%–11%`）**
   - 严禁镜头拉得太近只拍一张桌子！必须拉远至《极乐迪斯科》原版地图尺度：**站立人物身高仅占 1080p 画面 `7%–11%`（约 `75–120px`）**，单幅画面同时容纳 **2–3 个互联的微缩生活区**（例如：剖开屋顶的多间老屋/摊位 ＋ 户外湿露台/长椅/雨阶 ＋ 周围暗瓦屋顶与小巷转角），让小人在宏大潮湿的暗夜世界里产生孤独与电影感。
   - 默认严守 45° 高俯角正交等轴测，**零天空、零地平线、零低角度仰拍远景高楼**。
2. **铁律二 · 必须「黑下去」＋ 冷暖双色/三色电影光影张力**
   - **压黑孤岛**：`65%–80%` 画面沉入墨黑夜色与暗瓦深影（`mean_lum 18–36`，`dark(<35) ≥ 62%`，`border_lum ≤ 16`，`bright(>150) ≤ 1.5%`）。
   - **拒绝单调黄棕发闷**：必须建立**电影级冷暖撞色光影**——用潮湿墨绿/青靛夜雨暗影（或老式 CRT 电视幽青光、一道褪色青蓝/玫红旧霓虹灯管）去撞击局部暖黄钨丝灯泡与暗红灯笼，把整张画的湿润反光、空气层次和文艺电影氛围拉满。
3. **铁律三 · 密集生活细节与烟火微叙事（细节够密才耐放大看）**
   - 每个微缩区必须塞满真实粗糙的在地细节：交错斜拉的裸灯泡灯串、滴水晾衣绳、蓝色塑料桶、红壳暖水瓶、褪色蓝白遮阳伞、歪斜旧木凳与啤酒瓶、斑驳潮湿砖墙与青苔、老旧电视/配电箱/旧招贴、湿黑如镜的水洼倒影，以及 `3–6` 个安静的小人物。
4. **铁律四 · 电影柔焦厚涂油画（坚决反“太锐”、反干硬 CG）**
   - 严禁高锐度数码砖缝/干硬描边；提示词锁死湿润松弛油画笔触，脚本默认启用 **`cinema_film` 1/4 黑柔（Black Pro-Mist）暖光晕染 ＋ 光学微柔焦 ＋ 潮湿青靛影调 ＋ 35mm 细腻颗粒**。
5. **铁律五 · 人物与物件只做「原地闭合循环动作」（严禁单向行走！）**
   - 无限循环动图（WebP / GIF）最忌讳**单向位移**（从 A 走到 B 要么瞬间瞬移回起点，要么倒放成倒着走路！）。
   - 所有前景/中景活人与活物必须设计成 **100% 首尾闭合的原地循环微动作（`F1 → F2 → F3 → F4 → F1`）**：
     - ✅ 撑伞站立抖落伞面雨水 / 微微抬头望向亮灯屋檐；
     - ✅ 摊主原地搅锅 → 捞起一筷 → 轻顿查看 → 回锅搅动；
     - ✅ 灯串下原地相拥左右慢摇共舞；
     - ✅ 抽烟吐烟、端碗低头喝汤、摇扇、猫狗原地甩水/摇尾、小鸟原地跳啄；
     - ✅ 物件循环：迪斯科镜球旋转、灯串/晾衣/红灯笼微风摆动、风扇摇头、锅气升腾、水洼微漾。
   - 只有在极远景或可无缝驶入黑雾/桥洞的微缩车船才允许单向缓慢穿过。
6. **铁律六 · 邻居级「干净底板 ＋ 2×2 逐帧手绘绿幕」活人合成管线**
   - 先画含完整小人与丰富细节的主图 → 截局部 ROI 生成 **Clean Plate（`cv2.phaseCorrelate` 亚像素对齐＋LAB 色彩匹配无缝擦人）** ＋ 以原人物为参考生成 **2×2 四帧原地闭合循环绿幕精灵表** → 经 `chroma_key_despill`（连通域去噪＋绿溢中和＋洋红底零绿边 QA）＋ 中位高度统一缩放 ＋ 脚底锚点配准 ＋ 4–5 fps 经典逐帧节奏＋多人物相位错开合成！

---

## 6 步生产闭环

```text
Step 1 真实实景/剧照考据（地理、多区空间拓扑、冷暖光源、在地小物件）
  ↓
Step 2 按 v1.4 宽幅微缩比例（小人 7%–11%）＋冷暖双色电影光影骨架生成主图
  ↓
Step 3 `grid` 叠像素网 + 暗调体检 + 确认人物比例与细节密度达标（不达标立即重绘）
  ↓
Step 4 为 2–3 个核心活人/活物截取 ROI → 生成「干净底板」＋「2×2 原地闭合循环绿幕表」
  ↓
Step 5 `animate` 一键合成（Clean Plate 相位融合 + 2×2 逐帧循环 + 防重影平流 + 蒸汽/光点/雨雪 + cinema_film 黑柔电影收口）
  ↓
Step 6 `qa` 三帧+洋红抠图体检 → `pack` / `compile` 一键输出 1080p 合集视频（小红书/抖音/视频号主力）+ 3s Live 素材（手机 App 实况图文）+ ≤5MB GIF（公众号）+ WebP（网页展示）
```

> **小红书发动态避坑提醒（实测铁律）**：**不要指望小红书电脑网页端传动态 `.webp` 在线上自动循环播放**（草稿预览会动，但正式发布后前台展示 URL 会被强制 `format/jpg` 转为静态图，且网页端图文硬拒 `.gif` / `.mp4` / Live）。小红书想稳定出动效，请二选一：① **最稳首选**：把多幕拼成 1080p 带配乐完整合集走**小红书「上传视频」**（网页/App 均可且支持直接挂载 Red Skill；若片头有黑屏淡入，务必手动传一张非黑帧 `4:3` 封面）；② **多图左右滑形态**：仅限在 iPhone / 支持机型的小红书 App 端，先把 `3s_live.mp4` 转为相册原生 Live 实况图再发布。
> 详细提示词骨架见 [references/prompt-blueprint.md](references/prompt-blueprint.md)；完整 JSON 配置见 [references/fx-config-example.json](references/fx-config-example.json)；平台发图规范见 [references/platform-export-guide.md](references/platform-export-guide.md)。

---

## 内置脚本 5 条开箱命令（`scripts/diorama_25d_packager.py`）

```bash
python3 scripts/diorama_25d_packager.py grid --image scene_01.png --step 50 --out scene_01_grid.jpg
python3 scripts/diorama_25d_packager.py animate --image scene_01.png --config scene_01_fx.json --audio rain.mp3 --out scene_01_1080p.mp4
python3 scripts/diorama_25d_packager.py qa --input scene_01_1080p.mp4 --out scene_01_qa.jpg
python3 scripts/diorama_25d_packager.py pack --input ./renders/ --out-dir ./release_pack/
python3 scripts/diorama_25d_packager.py compile --inputs s1.mp4 s2.mp4 --audio score_48k.wav --out master_1080p.mp4
```

---

## 作者与版权说明

- **原创作者**：陈磊 (Lei Chan) · 雀鸟电影公司（Qioniao Film Company）
- **小红书**：`@雀鸟`
- **GitHub 官方仓库**：https://github.com/8nineplus-ai/qioniao-skills
- **许可协议**：本 Skill 文档与配套脚本采用 **MIT License** 开源（见同目录 `LICENSE`）。欢迎自由使用、修改与商业项目复用，二次分发或打包请保留原作者署名与原始仓库链接。

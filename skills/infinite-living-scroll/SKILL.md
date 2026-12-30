---
name: infinite-living-scroll
version: "1.0.0"
description: 把任意家乡老街、古镇廊桥、夜市巷弄或架空世界，按「四层水平基线锁死 + 25% 重叠接龙与首尾闭环无缝拼卷 + 2×2 房间微剧场与绿幕角色循环动效 + 严格匀速 360° 零跳变横移 + 随镜头由右向左流动的空间声景混音」做成《动态清明上河图》式无限循环动态长卷，并一键输出 3:4/9:16/16:9 电影成片、双循环防卡顿版与 ≤5MB 局部特写 GIF。
license: MIT
metadata:
  author: "陈磊 (Lei Chan) · 雀鸟电影公司 (Qioniao Film Company)"
  xiaohongshu: "@雀鸟"
  github: "https://github.com/8nineplus-ai/qioniao-skills"
  skill_path: "skills/infinite-living-scroll"
  version: "1.0.0"
  license: "MIT"
---

# 无限循环动态长卷工坊（`infinite-living-scroll`）

> **原创作者**：陈磊 (Lei Chan) · 雀鸟电影公司（Qioniao Film Company）｜小红书：`@雀鸟`｜开源仓库：[8nineplus-ai/qioniao-skills](https://github.com/8nineplus-ai/qioniao-skills)｜开源协议：MIT（免费使用与二创，分发请保留原作者署名与 LICENSE）。

把任何**家乡老街、风雨廊桥、烟火夜市、江南古镇、校园长廊或奇幻街市**，做成一座**首尾无缝相接、永远转不完、每一间屋子和每一个角落都在自己呼吸**的《动态清明上河图》式无限循环电影长卷——零昂贵视频生成抽卡，全程用**可精确控接缝、控比例、控动作周期、控声像方位**的 6 步开源管线稳定出片。

---

## 六条不可妥协的长卷与闭环铁律（防断层、防跳帧、防“死画”）

1. **铁律一 · 四层绝对水平基线锁死（接龙不跑偏的核心）**
   - 所有分跨图必须严守同一套正交平视/微俯水平结构，把画面纵向锁死为四条贯穿全卷的水平带（具体比例可在配置微调，但全卷每一跨必须完全一致）：
     - **Band 1 远景天际带（约 `0%–24%`）**：远山暮色/城市灯火/云雾层；
     - **Band 2 建筑奇观剖面带（约 `24%–55%`）**：重檐楼阁、阁楼店铺、屋脊彩蛋的剖面空间；
     - **Band 3 水平主廊/主街带（约 `55%–76%`）**：贯穿全卷的绝对水平廊道、灯笼线与人流主舞台；
     - **Band 4 前景水岸/基座带（约 `76%–100%`）**：桥墩河面、倒影船只、青石阶或沿街近景。
   - **严禁**任何一跨擅自改成大仰拍、鱼眼透视或倾斜地平线，否则拼接必出断崖。
2. **铁律二 · `25%` 重叠接龙 ＋ 双端锁死收口跨（`x = W_total → x = 0` 零接缝）**
   - 生成第 `k+1` 跨时，把第 `k` 跨最右侧 `25%` 原样锁死在画布最左侧作为延展参考；
   - 最后一张**收口闭环跨（Closing Seam）**同时把「末跨右侧 `25%`」锁在左边、「首跨左侧 `20%–25%`」锁在右边，让图像模型只补画中间桥段；
   - 拼接脚本 `stitch` 对每道接缝执行 **亚像素 `cv2.phaseCorrelate` 配准 ＋ 三带平滑 LAB 影调对齐 ＋ 余弦羽化融合**，并在收口跨施加 **双端线性形变（`warp_double_sided`）＋ 双端渐进 LAB 匹配**，把首尾接缝误差压到肉眼不可见。
3. **铁律三 · 严格匀速圆周横移 ＋ 整数周期时间闭环（`Frame N == Frame 0`）**
   - 镜头横移严禁加缓入缓出（ease-in/out 会导致每次循环收尾顿挫）：必须采用绝对匀速圆周取景 `cam_x(i) = (i / N_frames) * W_total`（画布首尾环接）。
   - 全卷所有周期运动（4 帧房间微剧场、灯笼摆动、旋转水车、飘动云雾、河面微澜）在单圈时长 `T` 内必须走完**严格整数圈**，保证最后一帧与第 0 帧零跳变无缝循环。
4. **铁律四 · 「房间微剧场 ＋ 绿幕流动主角」告别僵硬静止画**
   - **局部 2×2 房间微剧场（Micro-Stage ROI）**：把每个热闹铺面、二楼茶摊、敲鼓戏台截成 ROI，生成 2×2 四帧原地闭合微动图，经 `phaseCorrelate` 亚像素对齐＋羽化遮罩贴回母卷，保证画面里**没有僵死的假人**；
   - **流动主角用「对跖点时间包裹」（Antipode Wrap）**：像奔跑小动物、穿桥洞乌篷船/龙舟、迎亲队列这类跨区移动角色，用 `2×2` 纯绿幕（`#00FF00`）手绘精灵表抠像去绿溢＋统一脚底锚点，并用 `tau = ((t - t_center + T/2) % T) - T/2` 驱动——让剧情恰好在镜头扫到中央时上演，而在 **180° 屏幕背面（远在视口外）**静默重置，绝不穿帮瞬移。
5. **铁律五 · 随镜头流动的 3D 空间声景（戴耳机“声音从右滑到左”）**
   - 配乐与环境音严禁干贴一首 BGM 了事：`audio` 子命令在 **48 kHz 32-bit float** 下，根据每个声源地标在母卷上的坐标 `x_world` 与当前视口中心 `cam_center(t)` 的圆周带符号距离，实时计算等功率声像（Pan）与距离衰减——地标从右侧进画时声音从右耳浮现，滑到画心最清晰，退到左侧时滑向右耳反侧淡出；
   - 混音母带开启**圆周前后填充（Circular Padding）**再过压缩限幅，确保 `t = 0` 与 `t = T` 的动态处理状态完全一致，单圈首尾拼接零“咔哒”声。
6. **铁律六 · 多端真动态分发与双循环完播策略**
   - 单圈 `18–36s` 适合博物馆级无缝循环体验；发布到小红书、抖音、快手、B 站与视频号时，建议用 `pack` 导出 **`2×` 双循环完整成片**（例如 `36s × 2 = 72s`），让观众第一遍看整体热闹、第二遍盯角落细节，天然拉高完播与复看率；
   - 小红书优先走**网页/App「上传视频」**配高清 `3:4` 封面（切勿指望网页端传动态 WebP 自动播）；微信公众号配图走 `pack` 自动压制的 **`≤ 5 MB` 局部特写无限循环 GIF**。

---

## 6 步生产闭环

```text
Step 1 世界观与分跨脚本（定四层水平基线比例 + 4–8 跨建筑/风物主题 + 跨卷小彩蛋动线）
  ↓
Step 2 按「25% 重叠接龙 + 首尾双锁收口跨」生成整套高清底跨图（详见 references/prompt-blueprint.md）
  ↓
Step 3 `stitch` 亚像素对齐 + 三带 LAB 调色 + 双端收口拼成 360° 无缝母卷 → `grid` 叠坐标网定位各房间/角色
  ↓
Step 4 按坐标截取 ROI 生成「2×2 房间微剧场」与「2×2 纯绿幕流动主角精灵表」
  ↓
Step 5 `render` 匀速圆周横移渲染（支持微剧场 + 绿幕精灵 + 灯笼/旋转轮/漂移云雾 + 自动首尾无缝 QA）
  ↓
Step 6 `audio` 空间声景随镜头平推混音与圆周母带 → `pack` 一键导出 3:4 / 9:16 / 16:9 双循环成片与 ≤5MB 特写 GIF
```

> 详细提示词骨架见 [references/prompt-blueprint.md](references/prompt-blueprint.md)；完整配置示例见 [references/scroll-config-example.json](references/scroll-config-example.json)；各平台发片规范见 [references/platform-export-guide.md](references/platform-export-guide.md)。

---

## 内置脚本 6 条开箱命令（`scripts/infinite_scroll_studio.py`）

依赖：`Python 3.10+`、`opencv-python`、`numpy`、`ffmpeg` / `ffprobe`。

```bash
# 1. 无缝拼接 N 张重叠分跨 + 收口闭环跨，生成 360° 无缝母卷与接缝自检图
python3 scripts/infinite_scroll_studio.py stitch --config scroll_config.json --out master_panorama.png

# 2. 在母卷上叠 100px 坐标网格，方便精准标注房间微剧场与流动角色坐标
python3 scripts/infinite_scroll_studio.py grid --image master_panorama.png --step 100 --out master_grid.jpg

# 3. 匀速圆周无限循环横移渲染（含微剧场、绿幕精灵、灯笼/旋转轮/云雾与多画幅裁切）
python3 scripts/infinite_scroll_studio.py render --config scroll_config.json --out scroll_loop_3x4.mp4

# 4. 首尾零跳变与圆周接缝自动化视觉 QA（拼出 Frame 0 / 中段 / Frame N-1 与接缝放大对比条）
python3 scripts/infinite_scroll_studio.py qa --video scroll_loop_3x4.mp4 --panorama master_panorama.png --out qa_strip.jpg

# 5. 48kHz 32-bit float 空间声景随镜头左移混音 + 圆周无咔哒母带 + 无损视频合流
python3 scripts/infinite_scroll_studio.py audio --config scroll_config.json --video scroll_loop_3x4.mp4 --out scroll_loop_3x4_sound.mp4

# 6. 一键打包多平台发布套组（2× 双循环 3:4 / 9:16 / 16:9 成片 + ≤5MB 局部特写无限循环 GIF + 封面静帧）
python3 scripts/infinite_scroll_studio.py pack --input scroll_loop_3x4_sound.mp4 --panorama master_panorama.png --out-dir ./publish_kit/
```

---

## 作者与版权说明

- **原创作者**：陈磊 (Lei Chan) · 雀鸟电影公司（Qioniao Film Company）
- **小红书**：`@雀鸟`
- **GitHub 官方仓库**：https://github.com/8nineplus-ai/qioniao-skills
- **许可协议**：本 Skill 文档与配套脚本采用 **MIT License** 开源（见同目录 `LICENSE`）。欢迎自由使用、修改与商业项目复用，二次分发或打包请保留原作者署名与原始仓库链接。

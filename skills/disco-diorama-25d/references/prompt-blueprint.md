# 2.5D 极乐迪斯科暗调厚涂油画 · v1.4.2 通用提示词蓝图与排障手册

> **作者**：陈磊 (Lei Chan) · 雀鸟电影公司（Qioniao Film Company）｜仓库：[8nineplus-ai/qioniao-skills](https://github.com/8nineplus-ai/qioniao-skills)

> **核心升级原则**：生图模型默认喜欢给“亮堂、低角度、带天空、无人空景”的游戏概念插画——只要提示词不把 **① 严格 45° 高俯角无天空**、**② 70% 画面压入墨黑虚空**、**③ 真实粗糙油画质感** 和 **④ 俯视微型小人与生活小物件** 全部写死，画面就会瞬间跑偏。以下模板已内置全部锁死指令，直接替换 `[方括号]` 即可。

---

## 一、全套通用风格前置锁（每条提示词开头必带）

```text
STRICTLY pulled-back wide high 45-degree orthographic isometric top-down-angled camera looking steep DOWN onto an entire multi-zone nocturnal architectural block (exact Disco Elysium isometric RPG world-map zoom: standing human figures are TINY miniature silhouettes occupying ONLY 7% to 11% of the total frame height — NEVER zoomed in tightly on a single small table! Parallel diagonal 30-degree isometric axes, ZERO horizon line, ZERO open sky, ZERO low-angle street perspective).
Heavy low-key nocturnal chiaroscuro atmosphere with rich dual/tri-color arthouse cinema lighting contrast: 65% to 75% of the entire 16:9 canvas sinks into deep pitch-black / midnight-ink void along all four borders, while 2 to 3 interconnected miniature zones glow with moody emerald-teal & cyan rain shadows clashing against localized warm tungsten bare-bulb pools, one faded cyan/magenta neon tube or flickering blue-green CRT TV glow, and wet crimson reflections on black-mirror puddles.
Rich architectural & everyday micro-detail density across multiple connected spaces (wet tiled rooftops, criss-crossing overhead warm string-light wires, dripping laundry, weathered wooden benches, tiny plastic buckets, red thermos flasks, green beer bottles, moss-streaked masonry, faded striped market umbrellas, old electrical boxes, dark puddles).
Cinematic soft-focus wet-on-wet oil painting inspired by 1990s arthouse cinema stills melted into Aleksander Rostov's Disco Elysium impasto: loose soft-edged painterly brushwork, humid misty cinema air, subtle 1/4 Black Pro-Mist warm halation bloom around lamps, gentle 35mm film grain.
Strictly NO razor-sharp digital crispness, NO dry HDR micro-contrast, NO monochrome brown mud, NO oversized foreground figures, NO bright daylight wash, NO 3D toy plasticity, NO game UI/HUD/text/gibberish signs.
```

---

## 二、五类高频场景提示词骨架（已锁死暗调 45° + 小人小物件）

### 1. 深夜剖面老屋 / 露台积水奇观房（标杆级暗调氛围）
```text
[粘贴上方通用风格前置锁]
A floating cutaway isometric architectural diorama of [具体老屋/店铺/天台场景], with the roof sliced away to reveal the dim cramped interior while surrounding roofs and outer walls disappear into pitch-black night void.
Localized light pools ONLY: [例如：屋内一串暗暖色小灯泡、微弱青色老式CRT电视荧屏、一盏悬在湿水泥门口的小迪斯科镜球反射出零星微光], reflected sharply in dark black-mirror rainwater puddles on the floor.
Miniature 45-degree overhead human figures (only 7-9% of frame height, quiet natural postures): [例如：露台边缘背手站着静望雨夜的男人、屋内木长椅上仰躺睡着的人、站在老电视旁伸手触碰墙面的小孩].
Humble lived-in micro-objects: [例如：蓝色塑料水桶、红壳老暖水瓶、铁丝上潮湿垂着的旧运动服、木桌上的茶杯旧碗、旧木柜与墙面剥落斑驳].
16:9 widescreen, pitch-black dark outer void on all edges.
```

### 2. 雨夜露天舞厅 / 老广场 / 街角夜市（极致压黑＋灯串光池）
```text
[粘贴上方通用风格前置锁]
A deep midnight isometric top-down diorama of [具体露天舞厅/老城广场/雨夜阶梯转角], where surrounding dark tiled rooftops and alley edges drop completely into heavy pitch-black darkness (75% of the frame in deep ink shadow).
Only the small central wet concrete courtyard / stepped landing glows softly from [例如：斜拉交错的暖黄小灯泡灯串、边缘一道青蓝与玫红细霓虹灯管、或几盏暗红旧灯笼], casting tight colored reflections across the wet dark pavement.
Miniature 45-degree overhead human figures (small scale, quiet cinematic silhouettes): [例如：小小舞台上独自拿麦唱歌的人、灯串下相拥慢舞的一对男女、独自穿过湿漉漉长椅走向暗处的风衣身影].
Humble lived-in micro-objects: [例如：几排潮湿深色木长椅、褪色蓝白条纹遮阳伞、小小铁皮售票亭、湿地面零星烟头与啤酒瓶、斜拉黑电线].
16:9 widescreen, dark ink-black outer borders, zero sky.
```

### 3. 山城/老街阶梯夜摊（防低角度看天空跑偏修正版）
```text
[粘贴上方通用风格前置锁]
A strictly overhead 45-degree isometric cutaway diorama of [具体老街阶梯/老火锅摊/夜宵巷], looking steep DOWN onto dark wet grey-blue tiled roofs and a diagonal rain-slicked bluestone staircase cutting through pitch-black cliffside night void — ZERO sky, ZERO horizon, ZERO towering background cityscape.
The surrounding dark wooden rooftops and outer rocky stairs dissolve completely into pitch-black charcoal void on all four edges. Only one small cutaway ground-floor [老火锅店/夜宵小摊] and 2-3 small dim crimson lanterns along the wet steps cast tight warm amber and crimson reflections onto the dark wet stone puddles.
Miniature 45-degree overhead human figures (small quiet scale): [例如：摊位旁低头搅动红汤火锅的老板、围着矮木桌坐着的2个食客背影、撑一把深色旧雨伞沿湿石阶缓缓走下的独行路人].
Humble lived-in micro-objects: [例如：翻滚冒着微弱热气的九宫格铁锅、低矮旧木凳、塑料桶、滴水的老木窗棂、湿阶梯旁一小丛暗绿杂草].
16:9 widescreen, deep pitch-black night borders.
```

### 4. 山水村落 / 沿江小镇全景沙盘（夜间/暮色暗调版）
```text
[粘贴上方通用风格前置锁]
An expansive high 45-degree isometric floating island diorama of [真实地名], faithful geographic layout: dark misty emerald-black river flowing strictly from [方向], [吊桥/石桥] spanning the dark water, [码头精确位于桥的左侧/右侧开放水岸], cluster of dark wet-roofed village houses descending toward the bank.
Surrounding mountain edges melt directly into deep dark midnight-blue void on all four corners — ZERO bright sky. Only tiny warm amber window squares, one small cyan-lit barbershop doorway, and a small string of red lanterns at the riverside square glow warmly against the dark misty village.
Miniature 45-degree overhead human figures & vehicles: [例如：桥上缓慢驶过的小摩托车、岸边等船的微小人影、河面暗绿水波上的一叶小乌篷渡船].
16:9 widescreen, moody dark twilight noir.
```

### 5. 人物与活物「真正动起来」的两张配套图模板（干净底板 ROI + 2×2 逐帧绿幕精灵）

不要空着底图凭空画人！先出带完整人物的主图，再截出目标人物的局部区域（`ref_roi.png`）与人物特写（`ref_char.png`），按以下两段模板各自生 1 张参考改图：

**A. 干净底板 ROI（Clean Plate — 仅擦人补背景）**
```text
Exact inpainting edit of the provided reference image: REMOVE ONLY [要动的目标人物/动物/小船].
Reconstruct cleanly the continuous wet stone surface / wooden floor / wall / shadows behind where the subject stood.
Keep every surrounding object, puddle reflection, light color, and soft oil brushstroke 100% identical in exact pixel position and dark nocturnal mood.
```

**B. 2×2 四帧「原地闭合循环」手绘绿幕精灵表（绝不做单向行走！）**
> 动作设计铁律：4 帧必须构成自然闭合的原地循环（`F1 → F2 → F3 → F4 → F1`），如「撑伞站立抖雨微抬头」「搅锅→捞起→轻顿→回锅」「灯串下相拥左右轻摇」「原地抽烟/端杯/狗摇尾甩水」，**严禁设计单向迈步爬楼或走过半条街**（循环播放会瞬移或倒走穿帮）。
```text
Create a clean 2x2 grid (4 frames: top-left, top-right, bottom-left, bottom-right) hand-painted 2D cel animation sprite sheet of the EXACT miniature figure from the reference image ([人物服装、动作身份与 45° 高俯角朝向]) on a SOLID PURE BRIGHT CHROMA-GREEN (#00FF00) background.
Show a subtle, naturally CLOSED IN-PLACE 4-frame looping micro-action (feet/base staying planted in place so Frame 4 loops seamlessly straight back into Frame 1 with ZERO one-way walking or teleport):
Frame 1 (TL): [循环起点静态/蓄势]; Frame 2 (TR): [动作展开/微倾]; Frame 3 (BL): [动作顶点/停顿呼吸]; Frame 4 (BR): [柔和回落衔接回 Frame 1].
Match the EXACT soft painterly nocturnal oil texture, dual-color cinema rim lighting, muted colors, and high 45-degree overhead isometric angle of the reference.
Strictly SOLID #00FF00 flat green background, ZERO shadows on the green, ZERO grid lines, ZERO text.
```

---

## 三、暗调与视角硬指标验收表（配合 `grid` / `qa` 自动体检）

| 体检项 | 合格黄金区间（标杆实测） | 常见跑偏症状 | 立即处理办法 |
| :--- | :--- | :--- | :--- |
| **全图平均亮度 `mean_lum`** | **`18 – 38`**（极暗夜戏 `18–28`，暮色全景 `30–48`） | `> 52`（整张像泛灰白天/宣传图） | 重绘并强调 `75% pitch-black void`，或在 `animate` 开启 `noir_grade` 压黑 |
| **深暗占比 `dark(<35)`** | **`≥ 62%`**（室内/舞厅标杆 `72%–82%`） | `< 45%`（四周亮块太多、没有孤岛感） | 检查是否露了亮天空/远景大雾；删掉远景亮背景，把外围全压进墨黑 |
| **画幅四边亮度 `border_lum`** | **`≤ 16`**（标杆实测 `9–10`） | `> 28`（边缘发灰，浮岛没融进暗夜） | 提示词加 `all four edges dissolve into pitch-black charcoal void` + 启用 `noir_vignette` |
| **高光过曝占比 `bright(>150)`** | **`≤ 1.5%`**（标杆实测 `0.7%–0.8%`） | `> 2.5%`（大面积刺眼灯块/亮雾） | 收紧光源只留 1–2 处局部暖光/霓虹，降低全局曝光 |
| **视角与人/物密度** | **严格 45° 俯视无天空 + 2–4 微型小人 + 5+ 生活小物件** | 低角度抬头看楼、空街无小人、像 3D 渲染 | 直接重绘底图，绝不拿跑偏底图硬做动效 |

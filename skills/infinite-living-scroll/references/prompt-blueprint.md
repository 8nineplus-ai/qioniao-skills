# 无限循环动态长卷 · 通用提示词蓝图与接龙工法

> **作者**：陈磊 (Lei Chan) · 雀鸟电影公司（Qioniao Film Company）｜仓库：[8nineplus-ai/qioniao-skills](https://github.com/8nineplus-ai/qioniao-skills)

制作《动态清明上河图》级无限循环长卷最容易翻车的 3 个地方：**① 跨与跨之间地平线上下漂移**、**② 画风和色温越画越偏**、**③ 尾跨回不到首跨形成硬切跳变**。下面 5 段模板把四层水平基线、25% 接龙锁死、双端收口跨、2×2 房间微剧场和 2×2 纯绿幕精灵全部固化，直接替换 `[方括号]` 即可用于任何题材。

---

## 一、全卷通用画风与四层水平基线前置锁（每一跨开头必带）

```text
Architectural orthographic cutaway horizontal scroll illustration (Qingming-scroll style living cross-section diorama, strictly parallel front-elevation / very slight high-angle orthographic view, ZERO fisheye distortion, ZERO vanishing-point street perspective, ZERO dramatic tilt).
STRICT FOUR-BAND HORIZONTAL LOCK (every span must keep these exact vertical horizons):
- Band 1 (top 0%–24%): [远景背景，例如：深蓝暮色远山薄雾与漫山错落亮起暖琥珀灯火的村落/城市天际线]
- Band 2 (24%–55%): [主建筑上层剖面，例如：2–3层传统木构/砖木楼阁的剖面室内与错落青瓦屋脊，清晰展现梁柱与室内热火朝天的生活场景]
- Band 3 (55%–76%): [贯穿全卷的绝对水平主廊/主街，廊顶/屋檐与暖红灯笼严格沿同一水平线从最左端水平延伸到最右端，剖开前侧栏杆露出市集、摊位、食客与行人]
- Band 4 (76%–100%): [前景基座与水岸/街道，例如：厚重青石桥墩与水平暗蓝河面，清晰倒映暖灯碎金、摇橹小船、水车或河滩人物]
Consistent painterly Ligne Claire / delicate ink-and-watercolor architectural illustration style, crisp readable miniature figures (each standing person ~4%–6% of total image height), rich warm tungsten interior glow contrasting cool indigo-teal night shadows, dense lived-in micro-storytelling, ZERO text, ZERO watermarks, ZERO UI borders.
```

---

## 二、首跨（Span 01）与 `25%` 重叠接龙跨（Span 02 ~ Span N）

### 1. 生成首跨（Span 01）
```text
[粘贴上方通用画风与四层水平基线前置锁]
Span 01 — [本跨主题名称，例如：迎客鼓楼与桥头茶肆].
Upper cutaway rooms (Band 2): [2–3个具体室内微场景，例如：顶层擂鼓吹号、二楼茶馆评书与摆满酒坛的储藏间].
Main horizontal corridor (Band 3): [水平长廊/主街里的具体烟火人物与小物件，例如：挑担卖花、现煮热面摊、几桌围坐喝酒的街坊、一只偷偷钻出背篓的小狗].
Foreground band (Band 4): [桥墩、船只、河灯或石阶细节].
Ensure the left edge and right edge extend cleanly horizontally with continuous corridor floorboards, eaves, and water line so adjacent spans can stitch seamlessly.
```

### 2. 生成后续接龙跨（Span k+1，带参考图输入）
> **操作要点**：先把上一跨（Span k）最右侧 `25%` 裁出来，贴在新画布（如 `1728×1728` 或 `1024×1024`）的最左侧 `25%` 区域，右侧 `75%` 留白（或中性灰），把这张拼接参考图传给支持图生图/局部重绘的模型：

```text
[粘贴上方通用画风与四层水平基线前置锁]
Seamless rightward horizontal extension of the provided reference canvas.
CRITICAL LOCK: Keep the leftmost 25% of the image 100% PIXEL-FAITHFUL in architecture height, roof eave line, corridor floor level, lantern height, river horizon, lighting color, and line weight.
Extend smoothly into the right 75% to depict Span [编号] — [本跨新主题，例如：打银作坊、染布坊与竹水车]:
- Upper cutaway rooms (Band 2): [新建筑造型与室内微叙事]
- Main horizontal corridor (Band 3): [延续完全同一水平高度的廊道、屋檐与灯笼线，塞满新的摊位与人物动作]
- Foreground band (Band 4): [延续完全同一水位线的河面/青石基座与新细节]
ZERO visible vertical seam line at the 25% boundary; continuous roof tiles, timber beams, and water reflections across the join.
```

---

## 三、首尾闭环收口跨（Closing Seam：连接末跨右侧 → 首跨左侧）

> **零跳变闭环核心**：新建一张过渡画布（宽度约为单跨的 `75%`），把**末跨最右侧 `25%`** 贴在左边，把**首跨最左侧 `20%–25%`** 贴在右边，只留中间 `50%–55%` 给模型补画过渡桥段！

```text
[粘贴上方通用画风与四层水平基线前置锁]
Seamless horizontal bridge-inpainting connecting the LEFT anchor strip (leftmost 25%) smoothly to the RIGHT anchor strip (rightmost 20%–25%) of the provided reference canvas.
CRITICAL LOCK: Preserve BOTH the left anchor edge AND the right anchor edge at exact matching roof height, corridor floor height, lantern line, waterline, palette, and ink stroke density.
Fill ONLY the middle section with a natural transitional span ([过渡主题，例如：宁静的红灯笼茶亭、挑灯画画的小摊与晚归行人]) that connects the timber beams, roof tiles, railings, and river reflections continuously from left anchor straight into right anchor.
ZERO vertical cut lines, ZERO sudden brightness jump.
```

---

## 四、让画面“真正活起来”的两类 2×2 循环素材模板

### A. 2×2 局部房间微剧场（Micro-Stage ROI，原地闭合循环）
> 从拼好的母卷中按 `grid` 坐标裁出单个铺面/房间/戏台 ROI（保留周围墙框与屋檐），作为参考图生成 2×2 四帧：

```text
Create a clean 2x2 grid (4 equal panels: TL=Frame 1, TR=Frame 2, BL=Frame 3, BR=Frame 4) showing a subtle, seamless 4-frame IN-PLACE looping micro-animation of the EXACT cutaway room / scene from the reference image.
LOCKED ARCHITECTURE: Every wall, roof tile, table, beam, pillar, window frame, and warm lamp position MUST stay 100% frozen in exact pixel alignment across all 4 panels.
ONLY animate the living subjects in a natural closed loop (Frame 4 transitions smoothly back to Frame 1):
- Frame 1 (TL): [起始姿态，如：银匠举锤蓄势 / 姐妹低头照水缸]
- Frame 2 (TR): [动作展开，如：落锤溅起细火星 / 水面泛起微光波纹]
- Frame 3 (BL): [动作顶点，如：火星散开旁人探头 / 姐妹掩口轻笑]
- Frame 4 (BR): [收势回位，衔接回 Frame 1]
Match exact ink linework, warm-cool color palette, and lighting of the reference. ZERO grid border lines, ZERO labels or numbers.
```

### B. 2×2 纯绿幕流动主角精灵表（绿幕抠像＋脚底锚点）
> 用于跨区穿行的船只、奔跑动物、迎亲仪仗、屋脊小彩蛋等；务必采用统一边框尺度防跳动：

```text
Create a clean 2x2 grid (4 equal quadrants: TL, TR, BL, BR) hand-painted 2D cel animation sprite sheet of [具体流动角色/船只，例如：一只满脸得意的小黑猪低头撒腿狂奔 / 一叶载着暖红灯笼的木船轻柔摇橹] facing strictly [RIGHT / LEFT] on a SOLID FLAT PURE CHROMA-GREEN (#00FF00) background.
Design a smooth 4-frame closed locomotion cycle where Frame 4 loops seamlessly back to Frame 1, keeping the subject centered at the EXACT SAME scale and ground baseline in all 4 quadrants (zero vertical hopping or scale drift).
Match the delicate painterly Ligne Claire ink-and-watercolor aesthetic and warm-night rim lighting of the panorama.
Strictly SOLID #00FF00 flat green background, ZERO cast shadows on the green, ZERO divider lines, ZERO text.
```

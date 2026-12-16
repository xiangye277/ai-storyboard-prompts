# 04 · 单镜头 → 生图 prompt（九槽 · 关键帧工匠）

> 分镜大师写完 `storyboard.json` 后，`image_prompt` / `frame_prompt` 是**关键帧**的施工图。
> 槽位与预算的完整定义在 [`08-slot-order.md`](08-slot-order.md)，本篇讲"每一槽怎么写才稳"。

## 一句话公式

```text
[1 画幅+景别+角度+焦段] + [2 空间层次/陈设] + [3 人物落位朝向] + [4 定格瞬间姿态] + [5 锁定词]
+ [6 光照锚点] + [7 主光与色温] + [8 构图] + [9 质感介质] + [参考图 @] + [2–3 类排除项]
```

预算：英文 **40–90 词**；`prompt_language = "zh"` 时同结构写中文。

## 九槽逐条

| # | 槽位 | 写什么 | 反例（模型会怎么歪） |
|---|---|---|---|
| 1 | 画幅 + 景别 + 角度 + 焦段 | `16:9 wide establishing shot, eye level, 24mm, deep focus` | 写 `camera 1.2m high` 会被当焦段 → 写 `low tripod height, slight low angle` |
| 2 | 空间层次 | 前 / 中 / 后景各一件可辨认物；**换朝向时按"画面从左到右依次是…"** | `beautiful bamboo forest` → 模型乱摆，灯跑出画面 |
| 3 | 人物落位朝向 | 站/坐在哪、胸口朝向与转头方向**分开写**、视线落点、手里拿什么 | `a swordsman` → 不知道面向谁，正反打接不上 |
| 4 | 定格瞬间姿态 | 起点这一刻已到位的姿态（手在哪、指节、重心、雨珠悬停） | 把终点写进来 → 首帧直接画出结果，没法演 |
| 5 | 锁定词 | `continuity_locks[].phrase` 原字；角色 `lock_phrase` 原字 | 换同义词 → 衣服/发型每镜都变 |
| 6 | 光照锚点 | 光源在哪、是什么：`a single warm paper lantern hanging at centre` | `moody lighting` → 随机冷暖 |
| 7 | 主光与色温 | 从画面哪侧来、亮哪半边、暗部留眼神光：`warm key from frame-left, cold rim from behind` | `dramatic lighting` → 脸一半黑死 |
| 8 | 构图 | 三分 / 中心 / 对角 / 对称；主体落在哪个等分点：`two figures at thirds, lantern dead centre` | `good composition` → 默认居中呆照 |
| 9 | 质感介质 | `35mm film grain, shallow depth of field, wet surfaces, anamorphic flare` | `8K, masterpiece, hyperrealistic` → 塑料感 + `gates` 警告 |

**参考图**：`@A-CH1-FRONT`（渲染后 `@图片2`）——用 `refs` 字段列出、`@id` 在 prompt 点名；顺序即上传顺序。
**排除项**：只写本镜真正有风险的 2–3 类（`no text, no watermark, no extra fingers`）。长串负面词会稀释权重，甚至召唤所禁之物。

## 常见镜头类型的配方

**大远景 / 建立镜头**（空间 + 关系 + 光）
```
16:9 extreme wide establishing shot, eye level, 24mm, deep focus: [前景][中景主体][后景层次] ...
主光从 [方向] 来，暖源在 [位置]；camera static，deep teal shadows，35mm film grain
```

**双人 / 关系镜头**（距离 = 关系）
```
16:9 medium two-shot, eye level, 35mm: on frame-left [角色A + 锁定词] facing right, on frame-right [角色B + 锁定词] facing left,
[两人之间隔着的物件/距离], [主光方向], [构图：midpoint object]
```

**单人近景 / 特写**（脸 + 眼神光 + 微表情）
```
16:9 close-up, slight low angle, 85mm, shallow DOF: [角色 + 锁定词] looking off frame-right, [可拍的微表情：lips pressed thin / eyes fixed on the blade],
catchlight in both eyes from [光源], cold fill, [背景虚化成什么]
```

**插入 / 道具特写**（信息镜头）
```
16:9 extreme close-up macro, 100mm, razor-thin DOF: [道具 + 材质], [状态瞬间：a droplet about to fall], held by [谁的手 + 袖口锁定词], background bokeh of [环境光]
```

**过肩 / 反打**（对话戏）
```
16:9 over-the-shoulder shot from behind [A 的肩/后脑, 虚化] on frame-left, focusing on [B + 锁定词] facing left, [表情动作], [光向与前一镜一致], 50mm
```

## 光的三条稳法

1. **一个主光方向贯穿全场**：写进 `style.lighting`，每镜只改"打到什么上"。
2. **夜戏 = 冷底 + 单一暖源**：冷青月光/雨光铺底，暖黄灯/火做视觉焦点；暖源位置就是画面锚点。
3. **眼神光别丢**：特写写 `catchlight in both eyes`，否则脸会"死"；逆光时补 `warm rim light on the cheek`。

## 质感词表（替换空泛词）

| 想要 | 写 |
|---|---|
| 电影感 | `35mm film grain, anamorphic lens flare, shallow depth of field, high contrast` |
| 写实 | `photorealistic, natural skin texture, practical lighting, subtle film grain` |
| 水墨 / 国风 | `Chinese ink wash painting style, bold brushstrokes, rice-paper grain, muted mineral pigments` |
| 潮湿夜雨 | `wet surfaces, rain streaks catching light, mist, puddles reflecting the lantern` |
| 旧年代 | `faded colors, tungsten practicals, period-accurate wardrobe` |

## 负例（不要这样写）

| 写法 | 问题 | 改 |
|---|---|---|
| `masterpiece, 8k, ultra detailed, award-winning` | 空泛词，无信息 | 换成具体镜头/胶片/光线词 |
| `two people arguing emotionally` | 不可拍的心理词 | `a man leaning across the table, jaw tight, finger jabbing at a contract` |
| `sign says "CLOSED"` | 模型写不对字 | 招牌留空；文字后期贴 |
| `same as previous shot but closer` | 无上下文，模型不知道 | 把锁定词与光向再写一遍 |
| `cinematic lighting` | 没方向没光源 | `warm key from frame-left, cold rain rim from behind` |
| 一个 prompt 里 3 个主体 + 4 个道具 | 权重打架，主体糊 | 本镜只留 1–2 个主体，其余虚化或删 |

## 与 `frame_prompt` / `image_prompt` 的分工

| 字段 | 语言 | 用途 | 写法 |
|---|---|---|---|
| `image_prompt` | 英文（或 `zh`） | 英文模型 / 通用生图 | 九槽全写，含锁定词与风格锚点 |
| `frame_prompt` | 中文 | 国内模型（Seedream / 即梦）、分镜图评审 | 直呼角色名（中文名），写起点画面 + `@A-...` 参考 |

两者画的是**同一个首帧**，不是两个镜头；改一个就同步改另一个。

## 自检

1. 九槽齐全，顺序没乱；词数在 40–90。
2. 只写首帧；没有任何终点才出现的结果。
3. 角色 `lock_phrase` / `LOCK` 的 `phrase` 原字在内。
4. 光有方向、有来源、有眼神光。
5. 没有空泛词、没有精确文字、没有真实人名。
6. `@A-...` 与 `refs` 一一对应（`storyboard.py assets` 会查）。

# 05 · 单镜头 → 生视频 prompt（七槽 · 40–80 词）

> 视频 prompt 只回答一个问题：**从这张首帧开始，接下来几秒发生什么。**
> 首帧已经画好的静态外观不要重复（锁定词除外）；槽位定义见 [`08-slot-order.md`](08-slot-order.md)。

## 一句话公式

```text
[1 镜头行为：一个运镜+速度+落点 | locked] + [2 起手状态（输入帧看不到的局部）]
+ [3 一个主动作 + 方向 + 节奏] + [4 一个环境回应] + [5 明确终点状态]
+ [6 锁定词] + [7 2–3 类排除项] + [时长] + [参考图 @]
```

预算：**40–80 个英文词**；槽 3（主动作）占 ~32%，槽 3 与槽 5 **永不删**。

## 七槽逐条

| # | 槽位 | 写什么 | 例 |
|---|---|---|---|
| 1 | 镜头行为 | 一个主运镜 + 速度 + 落点；固定就写 `locked` / `static` | `Very slow push-in stopping on his eyes` |
| 2 | 起手状态 | 只写输入帧里看不到的局部起手 | `fingers already tightened on the hilt` |
| 3 | 主动作 | 一个动作，从哪到哪，方向 + 节奏 | `he leans back as a curved blade passes one inch from his throat` |
| 4 | 环境回应 | 只写一个环境变化，证明世界是活的 | `rain streaks slant across the lantern glow` |
| 5 | 终点状态 | 动作落定后的画面（可对比 `end_state`） | `the blade cleaves empty air, his sleeve still raised` |
| 6 | 锁定词 | 1–2 个关键 `LOCK` 原字（或压缩成一句） | `white linen robe with a wide sash, black hair tied high` |
| 7 | 排除项 + 时长 + 参考 | 2–3 类真实风险；`5 seconds`；`Reference images: @图片2 as ...` | `no cuts, no camera shake, 5 seconds` |

## 镜头行为词表（一镜只用一种）

| 意图 | 写法 |
|---|---|
| 逼近 / 施压 | `slow push-in`, `creep forward`, `dolly in to a close-up` |
| 孤立 / 收束 | `slow pull-back`, `drift back revealing the lantern` |
| 跟随 | `handheld follow behind his shoulder`, `tracking beside her` |
| 视线 | `pan left with his gaze, settle on the blade`, `tilt up to the branch` |
| 关系 / 凝滞 | `arc halfway around them`, `orbit 90 degrees clockwise` |
| 静止 | `locked-off camera`, `static frame`, `no camera movement` |
| 手持不安 | `handheld, slight drift, breathing sway` |

- 速度与落点写在同一句：`slow push-in, stops when his eyes fill the frame`。
- 不要同时写推 + 摇 + 环绕；`whip pan` 只用在转场镜头并单独成镜。
- 慢动作：`slow motion, 240fps feel` **只出现一次**；节奏词贴动作写（`lowers slowly over two seconds`），不要孤立漂在句中。

## 动作写法（最常翻车的地方）

| 不要 | 要 |
|---|---|
| `he fights the assassin` | `he bursts forward two steps and swings overhead, blade meeting the curved short blade at centre frame` |
| `she is sad and turns away` | `she turns her face from the window, jaw tightening, and steps back into the shadow` |
| `先拔剑，然后冲过去，最后相撞` | 拆三镜；一镜只有一条动作链 |
| `camera cuts to the lantern` | 不允许在单镜内切镜；切镜是下一镜或剪辑 |
| 描述脸/衣服长什么样（首帧已有） | 只留锁定词，其余写"变化" |

**动作链上限**：一条 clip = 一个主运镜 + 一个主动作。动作量用"几秒内能做完"校准：5 秒 = 一个转身 / 一次挥砍 / 一个推移；超过就拆镜。

## 打戏 / 动作镜

- 每个标秒时段只让**一人出招**；写清出招路线（从右肩斜劈至左腰）与受击方全身反应。
- 不写接触点形变、不写"刀光剑影"；火花、水花是环境回应槽。
- 命中瞬间用 `brief freeze at contact then snap back to real time`（≤5 秒镜）。
- 慢动作打戏先按正常速度出片，剪辑里变速更省、更好调。

## ≥5 秒或多动作镜头：标秒分段

时段互不重叠、首尾紧接、总和 = `duration_sec`：

```text
0.0–3.0s: locked-off wide, rain slants across a single warm paper lantern; two figures still at frame edges
3.0–6.0s: very slow push-in, the swordsman's fingers tighten on the hilt, lantern flame trembles
```

## 首尾帧 / 图生视频的边界

- 视频 prompt 只说"从这张首帧往后发生什么"，不重写首帧静态描述。
- 首尾帧插值适合起止清楚的镜头（转身站定、递物落定、落座完毕）；复杂招式拆镜。
- 慢动作镜头在 `notes` 写明，拿到素材后剪辑再变速。
- 跨镜硬接同一动作：优先用上一镜成片尾端续接。

## 声音与台词（模型支持时）

- 台词逐字写在引号里并标说话人：`the swordsman says in a low voice: "..."`（中文模型用 `{角色用中文说："逐字台词"}`）。
- 环境声一件：`rain on bamboo leaves, a single drip into a puddle`。
- 不要让视频模型"配乐"；`audio.music` 是剪辑层的事。

## 常见坑

| 症状 | 原因 | 改法 |
|---|---|---|
| 画面像幻灯片 | 只有静态描写，没有动作终点 | 补槽 3 的主动作 + 槽 5 终点 |
| 模型乱切镜头 | prompt 写了"然后/接着/切到" | 删连接词；一镜一条动作链 |
| 动作只做一半 | 动作链太长 / 多动作 | 拆镜；5 秒只放一个动作 |
| 画面抖 | 固定镜没写 `locked`；或写了 handheld 又写 `no shake` | 固定镜写 `locked-off camera`；手持就别写 `no camera shake` |
| 人脸/服装漂 | 没挂参考图、锁定词被改词 | `refs` 挂 `@A-CH1-FRONT` + `@A-CH1-FACE`；锁定词原字 |
| 秒数对不上 | 文末秒数与 `duration_sec` 冲突 | 以 `duration_sec` 为准统一 |

## 自检

1. 词数 40–80；一个主运镜；一条动作链；有终点状态。
2. 不重复首帧静态描述；锁定词原字在内。
3. 时段（若有）互不重叠、总和 = `duration_sec`；文末秒数一致。
4. `@A-...` 参考都在 `refs` 里；`refs` 都出现在 prompt 里。
5. 没有"切镜头/转场"词；没有空泛词。

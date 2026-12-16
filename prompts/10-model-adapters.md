# 模型适配速查（2026-12 快照）

> 汇总自 `zenstory-ai/drama-skills`（MIT）的模型卡、`shuohao-skills` 的 H3 / Seedance 结构、`DirectorSKILL` 的 adapter 思路。**只记录语法骨架与上限口径；具体以你所用平台的当前文档为准。**

本仓 `storyboard.json` 里用 `target_model` 声明提示：`generic` / `seedance-2.5` / `seedance-2.0` / `kling-4.5` / `kling-4.0` / `minimax-h3` / `magi-2` / `wan-3.0`。`prompt_language` 决定提示词语种（`en` 或 `zh`）。

> 素材点名：分镜里统一写 `@A-素材ID`（自用资产层，见 [`12-asset-layer.md`](12-asset-layer.md)）；`render` / `libtv-nodes` / `prompt` 会按首次引用顺序换成 `@图片N`。Kling 的 `@ImageN`、Wan 的 `图1` 等方言，把输出里的 `@图片N` 按本表对应替换（或加一层后处理）。

## 一张表

| 模型 | 单段时长口径 | 提示词语种 | 素材点名 | 台词写法 | 备注 |
|---|---|---|---|---|---|
| generic | 5–10s | 中/英皆可 | 自然语言 | 引号原样 | 不绑任何符号，换模型只换后处理 |
| Seedance 2.5 | 4–30s | 中/英 | `@图片N` `@视频N` `@音频N` | `{角色用中文说：“逐字台词”}` | 时间戳分段 `镜头 1 [0:00–0:03]：`；`<声音>` `（音乐）`；任务类型 `reference` / `edit` / `extend` |
| Seedance 2.0 | 4–15s | 中/英 | `@图片N` | 同上 | 只认 `镜头1：` 序号，不认精确时间码；首帧 / 首尾帧 / 参考三种互斥 |
| Kling 4.0 | 单镜约 5s 档 | 中/英 | `@ImageN` | 中文引号 | 四段结构 |
| Kling 4.5 Preview | 3–45s（整秒） | 中/英 | 首帧 / 首尾帧 | 引号 | 一次多镜可写清「第几秒开始、谁在说话」；`multi_shot_containers` |
| MiniMax H3 | 4–15s | 画面英文；台词保留中文 | `<Picture k>` / reference 序数 | `<d>[Chinese] 逐字台词</d>` + `(S1)(S2)` | I2VA 三段 / 六段；首行对齐指令逐字推导切点 |
| MAGI-2 | 4–30s | 画面英文；台词原语种 | `reference image 1` 序数 | 引号 | 分段时间轴；`global_caption` |
| Wan 3.0 | 2–30s | 中/英 | `图1` `视频1` `音频1` | 中文引号 | 自然语言指令式；不混用 `@图片N` / `{…}` / `<声音>` |

## 通用原则

1. **一次生成内输入模式互斥**：文生 / 首帧 / 首尾帧 / 参考（多图）通常是互斥的，不要在同一请求里混着挂。
   能明确分清就让 `input_mode` 只留一个；需要首帧同时又要角色参考时，按目标模型规则降级（例如 Seedance 2.5 的 `reference` 模式把开场帧并入参考、把用途改标为构图）。
2. **素材编号 = 参考槽位顺序（1 起）**：正文里的 `@图片3` 必须真的是你提交时排第 3 张的那张；跨时段再提同一人物时用同一个编号，别混。
3. **对白引号里只放台词文本**：不塞素材编号、不塞标签；说话人身份/语气写在引号外。
4. **多镜合生**：同一段里切多个镜头时，切点时刻 = 前面镜头时长累计（Seedance 2.5 用 `[0:00–0:03]` 时间戳；H3 用 `At 00:03.000,`；Kling 4.5 用「第 X 秒起」）。
5. **一镜主运镜 + 一主动作**（motion budget）；单段 > 8s 时明确标秒分段铺满。
6. **台词时长**：中文按 4–5 字/秒估；`gates` 的 dialogue budget（`duration_sec * 5` 字）是硬下限参考。镜头 4–5s 内念不完就拆镜或加时长。
7. **不写画风到视频正文里**（除非模型卡明确要求）：画风 / 质感由 `style.visual` 统一提供，视频正文专注动作、表演、运镜、声音。
8. **画面文字**：模型会乱加字，风险镜用 `negative_prompt` 写 `no text, no watermark`（或对应语种）；需要画面内可读文字时，写清字样 + 语种 + 所在物体表面。

## Seedance 2.5 语法骨架

```text
镜头 1 [0:00–0:03]：@图片1 是开场画面，一名白衣剑客站在雨夜竹林，缓慢抬眼……
镜头 2 [0:03–0:06]：At 00:03.000, the camera cuts to …（可选英文）
```

- 声音：`{白衣剑客用中文说：“再耐心些。”}`、`<雨声>`、`（低音鼓）`
- 素材上限参考：单次 30 图 / 10 视频 / 10 音频（Flash 版 10 / 5 / 5，视频与音频各 ≤30s）
- `extend` 只顺着已有成片往后延；往前补拍走首尾帧（用原片第 0 帧当结束帧）

## MiniMax H3 三段 / 六段骨架

```text
How the reference pictures align with the target video — Picture 1 (from Shot 1) aligns with the 0.00-second mark ….

integrated_multimodal_description:
[Shot 1] …（首格锚定 → 动作 → 运镜 → 对白）
[Shot 2] At 00:03.000, the camera cuts to …

overall_soundscape: …

non_diegetic_music: …（没有就 N/A）
```

## 结尾检查

- [ ] 正文里素材编号与提交顺序一致
- [ ] 台词逐字，引号内没有标签
- [ ] 每镜一个主运镜；标秒分段总和 = `duration_sec`
- [ ] 视频正文没有角色名（H3 / Seedance 用通用身份；角色名只保留在 `image_prompt` / `frame_prompt` 里给设定图用）
- [ ] 风险镜已加 `negative_prompt`

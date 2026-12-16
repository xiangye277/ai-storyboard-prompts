# 连戏锁（continuity locks）

> 借自 `zenstory-ai/drama-skills`（MIT）的 `CON-07 / 连戏锁` 概念，落到本仓 JSON 字段。

跨镜不穿帮的本质是：**能被文字锁住的静态外观，就逐字锁住；锁不住的，靠参考图锁。**

两把锁分工（v1.2）：
- **文字锁** = `continuity_locks[].phrase` + `characters[].lock_phrase`（逐字进提示词，`gates` G4 强制）。
- **参考图锁** = 自用资产层：`shots[].refs[]` + prompt 里的 `@A-...`（渲染成 `@图片N`），资产定义在 `assets/<项目>/assets.json`，见 [`12-asset-layer.md`](12-asset-layer.md)。
- 脸型、神态这类"写不准"的东西，归参考图锁：角色正面全身锚点 + 正脸大头照，别指望形容词。

## 什么时候加锁

只锁「跨多镜反复出现、一旦画偏就穿帮」的静态核心外观：

- 主角的标志服装（颜色 + 版型 + 材质）
- 关键信物 / 武器 / 道具（主色、材质、造型）
- 长期出现的一个灯光或场景锚点（可选）

不要给每件衣服每个扣子都加锁——锁多了 prompt 会变成说明书，动作被挤掉。

## 锁定词怎么写

用与 `image_prompt` / `video_prompt` **相同的语种**写一个**静态名词短语**：

| 好 | 不好 | 为什么 |
|---|---|---|
| `pine-green lapel service jacket` | `wearing a classic vintage military-style uniform jacket` | 后者带评价与模糊形容 |
| `pale blue chunky knit wool sweater` | `a sweater` | 太泛锁不住 |
| `a single warm paper lantern` | `the lantern in her hand, glowing warmly` | 带临时方位/动作，换镜就假 |

规则：

1. 不带句号、动词时态、`in her hand` / `on the desk` 这类临时位置。
2. 不写画质词（`8K`、`cinematic`）。
3. 用「颜色 + 材质/款式 + 物件」的次序。
4. 一条锁只锁一个对象。

## 在 JSON 里怎么声明

文稿层（JSON 字段 `continuity_locks[]`）：

```json
{
  "continuity_locks": [
    {"id": "LOCK-WHITEROBE", "label": "白衣剑客常服",
     "phrase": "white linen robe with a wide sash, black hair tied high",
     "scope": "all", "shots": []}
  ]
}
```

| 字段 | 说明 |
|---|---|
| `id` | `LOCK-` + 大写字母数字连字符，全文件唯一 |
| `label` | 人类可读的对象名（报告 / 渲染用） |
| `phrase` | 锁定词原字，**大小写不敏感地子串匹配**校验 |
| `scope` | `all` = 全片所有镜；`shots` = 只锁 `shots[]` 列出的镜号；`images` = 还要出现在 `frame_prompt` |
| `shots` | `scope=shots` 时的镜号数组 |

镜头层：`shot.continuity_locks` 显式挂上该镜生效的锁 id（`validate` 会检查引用是否存在）。
`scope=all` 时不必逐镜挂，但显式挂上可读性更好，也方便后续改成 `scope=shots`。

## 生效范围与豁免

**必须原字出现在**：

1. 该镜的 `image_prompt`（生图 / 首帧）
2. 该镜的 `video_prompt`（生视频）
3. `scope=images` 时还要出现在 `frame_prompt`
4. 角色自己的 `lock_phrase` 可作为锁的来源，但校验只认 `continuity_locks[].phrase`

**可以豁免**（和 drama-skills 规则一致）：

- 该镜已经挂了**锁住同样外观的参考图 / 起始帧**（图生视频时静态外观由参考图承载，prompt 不必重复堆砌）。
  本仓里的表达方式：把该镜的 `continuity_locks` 去掉该锁 id，并在 `notes` 写「起始帧已锁」；参考图在 `shots[].refs` 里挂对应素材 id（如 `A-CH1-FRONT`），prompt 里写 `@A-CH1-FRONT`。
  `gates` 只对 `continuity_locks` 里列出的锁（或 `scope=all`）要求字面出现。

## 延迟生效 / 状态变化

服装变了、道具坏了、灯灭了，不要偷偷改锁定词；在 `notes` 写明变化 + 触发镜头，
必要时新建一条 `LOCK-...-TATTERED` 之类的锁（限定 `scope: shots`），保持原锁在未变前不变。

## 自动校验

```bash
python3 scripts/storyboard.py validate examples/zhulin-yeyu.json   # 锁 id / 引用是否存在
python3 scripts/storyboard.py gates    examples/zhulin-yeyu.json   # 锁定词是否逐字出现
```

`gates` 的 G4 会逐个检查 `LOCK-...` 的 `phrase` 是否出现在 `image_prompt` 与 `video_prompt`（`scope=images` 再加 `frame_prompt`）。

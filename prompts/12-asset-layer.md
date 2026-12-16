# 12 · 自用资产层（本地资产 · 图片 · 人物 · `@图片N`）

> v1.2 新增；v1.3 加入**设定表字段**（`label` / `variant` / `sheet_views`）与**覆盖检查**（角色缺正脸或全身锚点会警告）。
> 把"只能在提示词里描述"升级成"有文件、有哈希、有编号、可校验"的自用素材库：
> 本地图片 / 角色设定图（正脸 + 多套造型三视图）/ 道具三视图 / 场景光照变体 / 音色 —— 都能被分镜引用、被画布上传、被 CI 检查。

## 1. 两个文件

| 文件 | 作用 |
|---|---|
| `examples/zhulin-yeyu.json`（分镜） | `assets_manifest` 指向清单；`shots[].refs[]` 列出用到的素材 id；prompt 里用 `@A-...` 点名 |
| `assets/zhulin-yeyu/assets.json`（清单） | 每项素材：id、类型、名称、文件、sha256、tier、parent、prompt、状态 |

目录就长这样：

```text
assets/zhulin-yeyu/
├── assets.json          # 清单（路径相对 storyboard 的 assets_manifest）
├── L1-rain-bamboo.png   # 场景锚点
├── CH1-front.png        # 白衣剑客 · 正面全身（锚点，tier 1）
├── CH1-face.png         # 白衣剑客 · 正脸大头照（tier 2，parent=A-CH1-FRONT）
├── CH2-front.png        # 黑衣刺客 · 正面全身（锚点）
├── CH2-face.png         # 黑衣刺客 · 斗笠下正脸（tier 2，parent=A-CH2-FRONT）
└── P1-lantern.png       # 孤灯 · 道具锚点
```

## 2. 清单字段（`schema: "storyboard-assets/1.0"`）

| 字段 | 必填 | 说明 |
|---|---|---|
| `id` | ✅ | `[A-Z][A-Z0-9_-]*`，如 `A-CH1-FRONT`；也是 prompt 里的 `@` token |
| `type` | ✅ | `character` / `prop` / `location` / `style` / `voice` / `other` |
| `name` | ✅ | 人看的名字（会进素材上传清单） |
| `file` | 状态 `ready` 时必填 | **相对清单目录**的路径 |
| `sha256` | 推荐 | 文件哈希；不填则无法发现素材被换过（`--pin` 自动写入） |
| `status` | | `ready`（默认）/ `planned`（还没出图）/ `stale` / `rejected` |
| `tier` | | 1 锚点 / 2 默认视图 / 3 细节 / 4 额外（借自 `shuohao-skills` 分档出图） |
| `parent` | | 派生视图的锚点 id（只参考锚点，不互相参考，坏一张只重出一张） |
| `view` | | 允许值：`front_full` `front` `side_90` `side` `back` `face` `portrait` `full_body` `three_view` `outfit` `prop` `scene_wide` `scene` `detail` `style` `voice` `other` |
| `sheet_views` | | 一张图里同框了多个视角时列出，如 `["front","side","back"]`（角色造型三视图 / 道具三视图）；值必须在 `view` 允许表里 |
| `label` | | **画布/资产库短标签**，如 `白衣剑客·白袍`、`黑衣刺客·斗笠下`（v1.3，素材上传清单的「标签·造型」列） |
| `variant` | | 变体键：造型 `outfit:white-robe`、光照 `lighting:rain-night`、年龄 `age:young`（v1.3）；同一 `owner` 下靠它区分多张卡 |
| `owner` | | 对应的分镜注册表 id（`CH1` / `P1` / `L1`）；有 `lock_phrase` 时会与分镜比对，不一致报错 |
| `lock_phrase` | | 角色锁定短语；写进 prompt 的原字 |
| `prompt` | | 这张素材自己的生成提示词（重新生成 / 补图时用） |
| `updated_at` | | `--pin` 自动写入 |
| `note` | | 人读备注：为什么需要这张、什么时候用 |

## 3. 分镜侧的改动（v1.2 起）

```jsonc
{
  "version": "1.3",
  "assets_manifest": "../assets/zhulin-yeyu/assets.json",
  "characters": [{ "id": "CH1", "name": "白衣剑客", "lock_phrase": "...", "asset": "A-CH1-FRONT" }],
  "locations":  [{ "id": "L1", "name": "雨夜竹林", "asset": "A-L1-WIDE" }],
  "props":      [{ "id": "P1", "name": "孤灯", "asset": "A-P1-LAMP" }],
  "shots": [{
    "id": "S01",
    "refs": ["A-L1-WIDE", "A-CH1-FRONT", "A-CH2-FRONT", "A-P1-LAMP"],
    "video_prompt": "... Reference images: @A-L1-WIDE as location, @A-CH1-FRONT as the white-robed swordsman ...",
    "frame_prompt": "……参考 @A-L1-WIDE 场景、@A-CH1-FRONT 白衣剑客。"
  }]
}
```

- `refs` 的**顺序**就是上传顺序；`@图片N` 按首次引用顺序编号（跨镜头全局唯一）。
- prompt 里写 `@A-CH1-FRONT`，不要手写 `@图片2`；编号由命令算，增删素材自动重排。
- `validate` 会查：`@id` 必须在 `refs` 里；`refs` 里的 id 必须存在于清单、状态不能是 `planned`/`rejected`。

## 3.5 设定表（v1.3：学自外部画布的参考区）

外部画布的左参考区把一个角色拆成「**1 张正脸 + N 套造型三视图**」——脸管认人，造型卡管这镜穿什么。本仓用同一套清单字段表达：

```jsonc
// 同一角色 CH1（白衣剑客）：正脸 + 两套造型，造型卡是一张 正/侧/背 三视图
{"id": "A-CH1-FRONT", "type": "character", "owner": "CH1", "label": "白衣剑客·白袍",
 "variant": "outfit:white-robe", "view": "front_full", "tier": 1, "sheet_views": ["front","side","back"], ...}
{"id": "A-CH1-FACE",  "type": "character", "owner": "CH1", "label": "白衣剑客·正脸",
 "view": "face", "tier": 2, "parent": "A-CH1-FRONT", ...}
{"id": "A-CH1-NIGHT", "type": "character", "owner": "CH1", "label": "白衣剑客·夜行衣",
 "variant": "outfit:night", "view": "front_full", "tier": 2, "parent": "A-CH1-FRONT", ...}

// 道具：白底三视图一张
{"id": "A-P1-PHONE", "type": "prop", "owner": "P1", "label": "手机", "view": "three_view",
 "sheet_views": ["front","side","back"], ...}

// 场景：锚点 + 光照/朝向变体
{"id": "A-L1-WIDE", "type": "location", "owner": "L1", "label": "雨夜竹林", "variant": "lighting:rain-night", "view": "scene_wide", ...}
{"id": "A-L1-DAWN", "type": "location", "owner": "L1", "label": "雨后竹林·清晨", "variant": "lighting:dawn", "view": "scene_wide", ...}
```

规则：

- **`owner` 相同 = 同一角色/道具/场景**；`label` 给画布和资产库看，`variant` 给筛选/批处理用。
- **换装不改 prompt 里的衣服描述，直接加一张造型卡**，在对应镜头的 `refs` 挂它。
- `sheet_views` 让「三视图同框」的设定图与「单视角」素材可区分，素材表的 meta 会显示 `sheet: front+side+back`。
- **覆盖检查（警告，不阻断）**：一个角色被 ≥2 镜使用却没有任何 `face`/`portrait` 素材 → `coverage: character CH1 ... no face/portrait asset - close-ups will drift`；没有任何全身锚点（`front_full`/`front`/`full_body`/`three_view`）→ 另一条警告；场景被 ≥2 镜使用却无 `scene_wide`/`scene` → 警告。`assets` 会打印这些 `WARN:`，CI 不失败，但上画布前应补齐。

## 4. CLI

```bash
# 资产表：@图片N、文件、sha256、被哪些镜头引用
python3 scripts/storyboard.py assets examples/zhulin-yeyu.json

# 换了素材之后：重新钉哈希 + updated_at（状态 planned/stale → ready）
python3 scripts/storyboard.py assets examples/zhulin-yeyu.json --pin

# 结构 + 资产层一起校验（CI 就是这条）
python3 scripts/storyboard.py validate examples/zhulin-yeyu.json
python3 scripts/storyboard.py validate examples/zhulin-yeyu.json --no-assets   # 只查 JSON 结构

# 渲染：Markdown 里出现「素材上传清单」表，prompt 里的 @A-... 全部换成 @图片N
python3 scripts/storyboard.py render examples/zhulin-yeyu.json -o storyboard.md

# 画布：素材上传清单节点 + 分镜表 + 每镜节点（含「素材：@图片N = A-...」行）
python3 scripts/storyboard.py libtv-nodes examples/zhulin-yeyu.json --project-id <uuid> --doc -o nodes.json

# 画布布局草案（v1.3）：左参考区打组 + 顶板 + 右生成列 + 连线 + 画布动作
python3 scripts/storyboard.py canvas-plan examples/zhulin-yeyu.json --project-id <uuid> -o plan.json
```

`assets` 输出示例：

```text
  @图片1  A-L1-WIDE   location   雨夜竹林 · 场景锚点（16:9）  L1-rain-bamboo.png  [sha256 fresh]  used by S01,S03,S05
  @图片2  A-CH1-FRONT character  白衣剑客 · 正面全身（锚点）  CH1-front.png       [sha256 fresh]  used by S01,S02,S03,S04,S05
  ...
PASS: 6 assets linked, 6 in manifest, 0 error(s), 0 warning(s)
```

## 5. 过期（staleness）怎么算

- `sha256` 是"出这些提示词时看到的素材版本"。文件被覆盖/重新生成 → 哈希不符 → `STALE`，`validate` 报 ERROR，`gates` 第 9 门 fail，并提示受影响镜头。
- 处理流程：重出/替换文件 → 目视确认新素材与提示词里的描述仍一致（必要时改 prompt）→ `assets --pin` → 重跑 `validate` / `gates` → 重出受影响关键帧。
- `assets --pin` 会同时写 `updated_at`，并把 `planned` / `stale` 但文件已存在的项改回 `ready`。
- 没填 `sha256` 的项不会被判过期，只会给 warning：无法发现素材被换过。

## 6. 推荐工作流

1. `storyboard.py new` 写分镜 → `02-storyboard-master` 填镜头，给每个主要角色/场景/道具登记 `refs`。
2. 建 `assets/<项目>/assets.json`，先放 `status: planned` + `prompt`。
3. 出图（LibTV / 即梦 / 本地）：**先 tier 1 锚点**（正面全身 / 场景 / 道具）→ 满意后派生 tier 2（正脸、90° 侧、背面；多套造型按 `variant: outfit:*` 各出一张三视图）→ 需要才 tier 3。
4. 覆盖 `file` 路径 → `assets --pin` → `validate` + `gates` 全绿；看一遍 `assets` 的 `coverage:` 警告把设定表补齐。
5. `canvas-plan` / `render` / `libtv-nodes` → 上传素材（按 `@图片N`，左区打组）→ 连 `refs` 线 → 生成关键帧 → 视频。

## 7. 示例里的图片是什么

`assets/zhulin-yeyu/*.png` 是**程序生成的占位卡**（图上写着 `占位素材 · PLACEHOLDER`），用来把链路跑通、让 CI 有真实文件可校验；它们不是美术成品。
替换成你自己的生成图（保持 `file` 路径不变）后跑 `assets --pin` 即可；未替换前不要把这些图当角色设定上传去生成视频。

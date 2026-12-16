# AI 提示词分镜设计 · `ai-storyboard-prompts`

把**一句话创意**写成**可执行的分镜表**：结构化 JSON → 分镜文档 → 生图 prompt / 生视频 prompt / 连戏锁 / 质量门 → 直接进 AI 视频画布。

一个 JSON 文件同时驱动：人工审阅的分镜表（Markdown）、CSV 镜头表、批量出图的 image prompt、逐镜出视频的 video prompt、连戏锁定词逐字校验、节拍覆盖与台词预算检查、以及投给支持 MCP 的画布（如 LibTV）的节点内容。纯标准库、无依赖，`pip install` 都不用。

```
examples/zhulin-yeyu.json  ──validate──▶  结构 / 交叉引用校验
                           ──gates─────▶  8 条 editorial 质量门
                           ──render────▶  storyboard.md
                           ──export-csv─▶ storyboard.csv
                           ──libtv-nodes▶ N 个 create_node 参数（每镜一个画布节点）
```

> v1.1：吸收 `drama-skills`、`DirectorSKILL`、`shuohao-skills`、`story-shot-agent` 等开源项目的提示词工艺与结构 —— 连戏锁、9 槽关键帧、7 槽视频预算、节拍认领、失败诊断表、模型适配。详见 [`docs/upstream-research.md`](docs/upstream-research.md)。

---

## 目录

| 路径 | 内容 |
|---|---|
| [`schema/storyboard.schema.json`](schema/storyboard.schema.json) | 分镜 JSON Schema v1.1：顶层注册表（characters/props/locations/continuity_locks/beats）+ 每镜 30+ 字段 |
| [`prompts/01-idea-to-storyboard.md`](prompts/01-idea-to-storyboard.md) | system prompt：创意 → 分镜表（12 条硬规则） |
| [`prompts/02-shot-to-image-prompt.md`](prompts/02-shot-to-image-prompt.md) | 单镜头 → 生图 prompt 的公式与示例 |
| [`prompts/03-shot-to-video-prompt.md`](prompts/03-shot-to-video-prompt.md) | 单镜头 → 生视频 prompt 的公式与示例 |
| [`prompts/04-continuity-check.md`](prompts/04-continuity-check.md) | 连续性检查清单（角色 / 光向 / 道具 / 轴线 / 节奏） |
| [`prompts/05-continuity-locks.md`](prompts/05-continuity-locks.md) | **连戏锁**：锁定词怎么写、scope 与豁免、自动校验 |
| [`prompts/06-slot-order.md`](prompts/06-slot-order.md) | 关键帧 **9 槽顺序** 与视频 **7 槽 + 40–80 词预算**；首尾帧边界；标秒分段 |
| [`prompts/07-failure-modes.md`](prompts/07-failure-modes.md) | 失败诊断：症状 → 原因 → 修哪一镜 |
| [`prompts/08-model-adapters.md`](prompts/08-model-adapters.md) | Seedance 2.5 / 2.0、Kling 4.0/4.5、MiniMax H3、MAGI-2、Wan 3.0、generic 语法速查 |
| [`prompts/09-quality-gates.md`](prompts/09-quality-gates.md) | 8 道可机械检查的质量门 + 节拍认领 / 景别呼吸 / 时长对白规则 |
| [`docs/how-to-write-prompts.md`](docs/how-to-write-prompts.md) | 中英镜头语言词表、常见废片与修法、模型适配表 |
| [`docs/upstream-research.md`](docs/upstream-research.md) | **上游源码研究**：10 个开源项目、钉死的 commit、学到什么 / 没抄什么 |
| [`examples/zhulin-yeyu.json`](examples/zhulin-yeyu.json) | 完整 v1.1 示例：武侠短片《竹林夜雨》5 镜 25 秒（含连戏锁 / 拍 / 分镜图 prompt / 调度） |
| [`templates/storyboard.template.json`](templates/storyboard.template.json) | v1.1 空白骨架，配 `storyboard.py new` 使用 |
| [`scripts/storyboard.py`](scripts/storyboard.py) | 命令行：`validate` / `gates` / `render` / `export-csv` / `libtv-args` / `libtv-nodes` / `prompt` / `new` |
| [`scripts/check_upstream.py`](scripts/check_upstream.py) | 对比 [`upstream/upstream.json`](upstream/upstream.json) 钉死的 commit，报告上游更新 |
| [`tests/test_storyboard.py`](tests/test_storyboard.py) | 20 个 unittest（校验、gates、渲染、CSV、LibTV 参数、新字段） |
| [`.github/workflows/ci.yml`](.github/workflows/ci.yml) | CI：Ubuntu 22.04/Windows × Python 3.9/3.13 跑测试；每周一检查上游更新 |

## 快速开始

要求 Python 3.9+，只用标准库。

```bash
# 1) 结构校验（等价于 JSON Schema + 交叉引用）
python3 scripts/storyboard.py validate examples/zhulin-yeyu.json
#    OK: 5 shots, 25s total

# 2) 质量门：拍覆盖 / 连戏锁逐字 / 景别节奏 / 台词预算 …
python3 scripts/storyboard.py gates examples/zhulin-yeyu.json
#    PASS: 8 pass, 0 warn, 0 fail

# 3) 渲染成可读分镜表 / CSV
python3 scripts/storyboard.py render examples/zhulin-yeyu.json -o storyboard.md
python3 scripts/storyboard.py export-csv examples/zhulin-yeyu.json -o storyboard.csv

# 4) 只看第 4 镜的生视频 prompt / 中文分镜图 prompt
python3 scripts/storyboard.py prompt examples/zhulin-yeyu.json S04 --kind video
python3 scripts/storyboard.py prompt examples/zhulin-yeyu.json S04 --kind frame

# 5) 逐镜推上 LibTV 画布（每镜一个文本节点，3 列网格）
python3 scripts/storyboard.py libtv-nodes examples/zhulin-yeyu.json --project-id <uuid> -o nodes.json

# 6) 生成新骨架 / 跑测试
python3 scripts/storyboard.py new "雨夜便利店" -o my-flick.json
python3 -m unittest discover -s tests -v

# 7) 上游项目有没有更新
python3 scripts/check_upstream.py
```

## 分镜 JSON 长什么样

顶层字段（都有示例）：

| 字段 | 说明 |
|---|---|
| `version` / `title` / `logline` / `genre` | 版本、片名、一句话故事、类型 |
| `target_model` / `prompt_language` | 模型提示（`seedance-2.5` … `generic`）/ 提示词语种（`en` / `zh`） |
| `style.visual` | **风格锚点**：所有 prompt 都会带上的质感描述 |
| `style.aspect_ratio` / `palette` / `reference` | 画幅、主色调、参考影片 |
| `style.lighting` / `style.camera` / `style.negative` | 全局光线 / 镜头语法 / 通用负面词 |
| `audio.music` / `audio.ambience` | 整片声音基调 |
| `characters[]` | `id`、`name`、`description`、`lock_phrase`（外观不变短语）、`voice` |
| `props[]` / `locations[]` | 道具（含 `state`）；地点（`lighting`、`anchors` 左右陈设顺序） |
| `continuity_locks[]` | `id`（`LOCK-...`）、`label`、`phrase`（锁定词，逐字进提示词）、`scope`（`all`/`shots`/`images`）、`shots` |
| `beats[]` | 可选的节拍清单：`id`、`scene`、`description`、`seconds` |
| `shots[]` | 镜头数组 |

每个镜头（`shots[]`）：

| 字段 | 必填 | 说明 |
|---|---|---|
| `id` / `scene` / `shot_size` / `duration_sec` | ✅ | `S01` 起唯一；场景标题行；8 档景别；1–15 秒 |
| `action` | ✅ | **一镜一事**（中文即可） |
| `image_prompt` / `video_prompt` | ✅ | 生图（英文 40–90 词）/ 生视频（英文 40–80 词） |
| `frame_prompt` | | 中文分镜图提示词（直呼角色名，配设定图用） |
| `beat` | | 认领的拍 id（有 `beats[]` 时 `gates` 强制恰好一次、按顺序） |
| `purpose` / `blocking` / `start_state` / `end_state` | | 戏剧目的 / 走位 / 起手画面 / 收尾画面 |
| `camera_angle` / `camera_movement` / `lens` / `composition` / `lighting` | | 机位角度 / 一个运镜 / 焦段 / 构图 / 主光方向 |
| `characters[]` / `props[]` | | 出场角色与道具 |
| `dialogue` / `dialogue_speaker` / `sound` | | 台词（逐字）/ 说话人 / 音效 |
| `continuity_locks[]` | | 本镜生效的锁 id |
| `negative_prompt` / `transition` / `notes` | | 负面词 / 转场 / 备注 |

字段约束由 [`schema/storyboard.schema.json`](schema/storyboard.schema.json) 定义；`storyboard.py validate` 内置同一套检查，不需要装 `jsonschema`。

## 工作流：四段提示词 + 质量门

1. **创意 → 分镜表**：把 [`prompts/01-idea-to-storyboard.md`](prompts/01-idea-to-storyboard.md) 当 system prompt，附创意、目标时长、画幅、风格，模型直接吐符合 schema 的 JSON。
2. **微调**：`style.visual` 定全片质感，`continuity_locks` 锁住关键外观，逐镜改 `action` / `start_state` / `end_state`。
3. **出 prompt**：`02` 生图、`03` 生视频、`06` 槽位与预算、`08` 模型语法。
4. **连续性检查**：`04` 清单 + `05` 连戏锁 + 跑 `gates`；失败症状查 `07` 诊断表。

> 语言：`action` / `notes` 用中文方便审阅；`image_prompt` / `video_prompt` 默认英文（跨模型最稳）。全中文管线把 `prompt_language` 设为 `"zh"`，公式不变。

## 送进 AI 画布（LibTV MCP 示例）

```bash
python3 scripts/storyboard.py libtv-args examples/zhulin-yeyu.json --project-id <uuid> -o args.json
python3 scripts/storyboard.py libtv-nodes examples/zhulin-yeyu.json --project-id <uuid> --doc -o nodes.json
```

`libtv-args` 输出一个 `create_node` 参数对象（整份分镜表 Markdown）；`libtv-nodes` 输出每镜一个文本节点的参数数组（铺 3 列网格，`idempotencyKey` 由内容哈希生成，重复调用不会建重复节点）。在支持 LibTV MCP 的 agent（如 Hermes，见 [`xiangye277/hermes-libtv`](https://github.com/xiangye277/hermes-libtv)）里执行即可在 Desktop 画布看到分镜。

## 设计原则

- **分镜是数据，不是散文**：可校验、可 diff、可重排。
- **一镜一事**；一个主运镜 + 一个主动作；每个动作都有终点状态。
- **连续性靠工程**：锁定词逐字贴、`blocking` 固定站位、`lighting` 固定光向、首帧只画起点。
- **可验证的创作规则**：能机械检查的（拍覆盖、锁词、台词预算）写成 `gates`，放进 CI；检查不了的（节奏、审美）留给人。
- **模型无关**：JSON 不绑任何模型 API；模型差异放在 `prompts/08-model-adapters.md` 的语法层。
- **向开源学习，但不抄**：上游钉在 `upstream/upstream.json`，方法重写为中文文档；AGPL / 无 LICENSE 仓只研究不复制。

## 参与

Issue / PR 都欢迎：新提示词模板（广告、MV、短剧）、新语言版本、模型适配经验、新的导出器（Runway / 可灵 / 即梦批量任务表）、新的质量门。

```bash
python3 -m unittest discover -s tests -v
python3 scripts/storyboard.py gates examples/zhulin-yeyu.json
python3 scripts/check_upstream.py
```

## License

[MIT](LICENSE) © 2026 xiangye277

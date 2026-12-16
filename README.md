# AI 提示词分镜设计 · `ai-storyboard-prompts`

把**一句话创意**写成**可执行的分镜表**：编剧大师 → 分镜大师 → AI 画布使用大师，三段 system prompt + 一个结构化 JSON 文件，驱动生图 prompt / 生视频 prompt / 自用资产（本地图片、人物设定图、场景、道具）/ 连戏锁 / 质量门 / LibTV 画布节点。

纯标准库、无依赖，`pip install` 都不用。

```text
一句话创意 ──prompts/01 编剧大师──▶ 场表 + 节拍表（premise / 价值翻转 / 潜台词）
          ──prompts/02 分镜大师──▶ storyboard.json（schema v1.3）
          ──prompts/03 画布大师──▶ LibTV 画布：参考区打组 → 素材上传 → 关键帧 → 视频 → 导出

storyboard.json ──validate──▶ 结构 / 交叉引用 / 资产层（文件存在、sha256 未漂、@token 对齐）
                ──gates───▶ 9 道 editorial 质量门（拍覆盖 / 锁词 / 景别呼吸 / 台词预算 / 资产层）
                ──assets──▶ @图片N 映射表 + 过期检查（--pin 重钉哈希）+ 设定表覆盖警告
                ──render──▶ storyboard.md（含「素材上传清单」与 @图片N 替换）
                ──libtv-nodes▶ 素材清单节点 + 分镜表节点 + 每镜一个画布节点
                ──canvas-plan▶ 参考区打组 + 生成列 + refs 连线 + 画布动作清单
```

> v1.3：学自真实在用的外部画布（见 [`docs/canvas-teardown.md`](docs/canvas-teardown.md)）—— **左参考素材区打组 / 顶板 / 右生成列 / 参考卡到镜头扇出连线**；资产设定表落地为清单字段 `label` / `variant` / `sheet_views`（角色 = 正脸 + 多套造型三视图，道具 = 三视图，场景 = 光照变体）与 `coverage:` 覆盖警告；新增 `canvas-plan` 命令（分区、参考卡、连线、`打组 / 保存到资产 / 创建副本 / 创建为Skill / 重试`）。
> v1.2：新增**自用资产层**（`assets/<项目>/assets.json` + PNG、`shots[].refs[]`、`@A-...` → `@图片N`、sha256 过期判定）；三段核心 prompt 重写为**电影/电视剧编剧大师**、**分镜大师**、**AI 画布使用大师**。v1.1 吸收 `drama-skills`、`DirectorSKILL`、`shuohao-skills`、`story-shot-agent` 等开源项目的工艺（连戏锁、9 槽关键帧、7 槽视频预算、节拍认领、失败诊断、模型适配），见 [`docs/upstream-research.md`](docs/upstream-research.md)。

---

## 三段大师 prompt（怎么用）

| 阶段 | 文件 | 角色 | 输入 → 输出 |
|---|---|---|---|
| 1 · 戏 | [`prompts/01-screenwriter-master.md`](prompts/01-screenwriter-master.md) | **电影 / 电视剧编剧大师** | 创意 → `screenplay-brief` JSON：premise 四问、每场 GOTR（目标-障碍-转折-结果）、价值翻转、潜台词、信息控制、节拍表 |
| 2 · 镜 | [`prompts/02-storyboard-master.md`](prompts/02-storyboard-master.md) | **分镜大师** | brief → `storyboard.json`：覆盖/轴线/30° 规则/景别呼吸/运镜动机/构图/光向连戏/调度/首尾状态/连戏锁/`@` 资产引用 |
| 3 · 画 | [`prompts/03-canvas-master.md`](prompts/03-canvas-master.md) | **AI 画布使用大师** | 分镜 JSON + 资产 → LibTV 画布六步法：对表 → 资产 → 幂等推节点 → 关键帧 → 视频 → 剪辑导出（含成本纪律） |

用法：把整段 system prompt 复制给任意大模型（或 Hermes / Claude / GPT），按阶段喂输入；每阶段只做自己的事。

## 目录

| 路径 | 内容 |
|---|---|
| [`schema/storyboard.schema.json`](schema/storyboard.schema.json) | 分镜 JSON Schema **v1.3**：顶层注册表（characters/props/locations/continuity_locks/beats）+ `assets_manifest` + 每镜 30+ 字段含 `refs[]` |
| [`prompts/01-screenwriter-master.md`](prompts/01-screenwriter-master.md) | 编剧大师 system prompt：创意 → 场表 + 节拍表 |
| [`prompts/02-storyboard-master.md`](prompts/02-storyboard-master.md) | 分镜大师 system prompt：场表 → v1.3 分镜 JSON（十律 + 字段表 + 自检） |
| [`prompts/03-canvas-master.md`](prompts/03-canvas-master.md) | AI 画布使用大师：分镜 JSON → LibTV 画布 → 成片六步法；**画布三区 / 连线 / 资产设定表 / 错误卡重试 / 工具栏动作** |
| [`prompts/04-shot-to-image-prompt.md`](prompts/04-shot-to-image-prompt.md) | 单镜头 → 生图 prompt：九槽逐条 + 六种镜头配方 + 光的三条稳法 + 质感词表 |
| [`prompts/05-shot-to-video-prompt.md`](prompts/05-shot-to-video-prompt.md) | 单镜头 → 生视频 prompt：七槽、40–80 词、动作写法、打戏、标秒分段 |
| [`prompts/06-continuity-check.md`](prompts/06-continuity-check.md) | 连续性检查清单（机械可查项 + 人要看的项 + 资产层专用检查） |
| [`prompts/07-continuity-locks.md`](prompts/07-continuity-locks.md) | 连戏锁：锁定词怎么写、scope 与豁免、文字锁 vs 参考图锁 |
| [`prompts/08-slot-order.md`](prompts/08-slot-order.md) | 关键帧 **9 槽顺序** 与视频 **7 槽 + 40–80 词预算**；首尾帧边界；标秒分段 |
| [`prompts/09-failure-modes.md`](prompts/09-failure-modes.md) | 失败诊断：症状 → 原因 → 修哪一镜（含 `@图片N` 错位 / 素材过期 / 近景不像） |
| [`prompts/10-model-adapters.md`](prompts/10-model-adapters.md) | Seedance 2.5 / 2.0、Kling 4.0/4.5、MiniMax H3、MAGI-2、Wan 3.0、generic 语法速查 |
| [`prompts/11-quality-gates.md`](prompts/11-quality-gates.md) | 9 道可机械检查的质量门 + 节拍认领 / 景别呼吸 / 时长对白规则 |
| [`prompts/12-asset-layer.md`](prompts/12-asset-layer.md) | **自用资产层**：清单字段（含 `label`/`variant`/`sheet_views`）、设定表（正脸/多套造型三视图/道具三视图/场景变体）、`refs`/`@token`、`--pin`、过期判定、`coverage:` 警告 |
| [`assets/zhulin-yeyu/`](assets/zhulin-yeyu/) | 示例资产：`assets.json` 清单 + 6 张 PNG（**程序生成的占位卡**，换真图后 `--pin`） |
| [`docs/canvas-teardown.md`](docs/canvas-teardown.md) | **外部画布拆解**（5 张截图）：三区布局、扇出连线、资产设定表、错误卡重试、工具栏动作 → 本仓映射 |
| [`docs/how-to-write-prompts.md`](docs/how-to-write-prompts.md) | 中英镜头语言词表、常见废片与修法、模型适配表 |
| [`docs/upstream-research.md`](docs/upstream-research.md) | 上游源码研究：10 个开源项目、钉死的 commit、学到什么 / 没抄什么 |
| [`examples/zhulin-yeyu.json`](examples/zhulin-yeyu.json) | 完整 v1.3 示例：武侠短片《竹林夜雨》5 镜 25 秒（连戏锁 / 拍 / 分镜图 prompt / 调度 / 6 个素材引用） |
| [`templates/storyboard.template.json`](templates/storyboard.template.json) | v1.3 空白骨架，配 `storyboard.py new` 使用 |
| [`scripts/storyboard.py`](scripts/storyboard.py) | 命令行：`validate` / `assets` / `gates` / `render` / `export-csv` / `canvas-plan` / `libtv-args` / `libtv-nodes` / `prompt` / `new` |
| [`scripts/check_upstream.py`](scripts/check_upstream.py) | 对比 [`upstream/upstream.json`](upstream/upstream.json) 钉死的 commit，报告上游更新 |
| [`tests/test_storyboard.py`](tests/test_storyboard.py) | 42 个 unittest（校验、资产层、设定表字段与覆盖警告、canvas-plan、gates、渲染、CSV、LibTV 参数） |
| [`.github/workflows/ci.yml`](.github/workflows/ci.yml) | CI：Ubuntu 22.04/Windows × Python 3.9/3.13 跑测试；每周一检查上游更新 |

## 快速开始

要求 Python 3.9+，只用标准库。

```bash
# 1) 结构与资产层校验
python3 scripts/storyboard.py validate examples/zhulin-yeyu.json
#    OK: 5 shots, 25s total
#    assets: 6 in manifest, 6 linked, sha256 fresh

# 2) 自用资产表：@图片N ↔ 素材 id ↔ 文件 ↔ 被哪些镜头引用
python3 scripts/storyboard.py assets examples/zhulin-yeyu.json

# 3) 质量门：拍覆盖 / 连戏锁逐字 / 景别节奏 / 台词预算 / 资产层 …
python3 scripts/storyboard.py gates examples/zhulin-yeyu.json
#    PASS: 9 pass, 0 warn, 0 fail

# 4) 渲染成可读分镜表（含「素材上传清单」；@A-... 已换成 @图片N）/ CSV
python3 scripts/storyboard.py render examples/zhulin-yeyu.json -o storyboard.md
python3 scripts/storyboard.py export-csv examples/zhulin-yeyu.json -o storyboard.csv

# 5) 只看第 4 镜的生视频 prompt / 中文分镜图 prompt
python3 scripts/storyboard.py prompt examples/zhulin-yeyu.json S04 --kind video

# 6) 画布布局草案：左参考区打组 + 顶板 + 右生成列 + refs 连线 + 工具栏动作
python3 scripts/storyboard.py canvas-plan examples/zhulin-yeyu.json --project-id <uuid> -o plan.json

# 7) 逐镜推上 LibTV 画布（素材清单节点 + 每镜一个文本节点，3 列网格）
python3 scripts/storyboard.py libtv-nodes examples/zhulin-yeyu.json --project-id <uuid> --doc -o nodes.json

# 8) 换了素材：重钉 sha256（然后 validate / gates 重跑）
python3 scripts/storyboard.py assets examples/zhulin-yeyu.json --pin

# 9) 生成新骨架 / 跑测试 / 查上游更新
python3 scripts/storyboard.py new "雨夜便利店" -o my-flick.json
python3 -m unittest discover -s tests -v
python3 scripts/check_upstream.py
```

## 自用资产层（v1.2 / v1.3 设定表）

本地图片、人物设定图、场景锚点、道具图 —— 不再只能"用文字描述"，而是有文件、有哈希、有编号、可校验：

```text
assets/zhulin-yeyu/
├── assets.json          # 清单：id / type / name / file / sha256 / tier / parent / prompt / status
├── L1-rain-bamboo.png   # 场景锚点
├── CH1-front.png        # 白衣剑客 · 正面全身（锚点 tier 1）
├── CH1-face.png         # 白衣剑客 · 正脸大头照（tier 2，parent=A-CH1-FRONT）
├── CH2-front.png        # 黑衣刺客 · 正面全身
├── CH2-face.png         # 黑衣刺客 · 斗笠下正脸（tier 2，parent=A-CH2-FRONT）
└── P1-lantern.png       # 孤灯 · 道具锚点
```

- 分镜里：`"assets_manifest": "../assets/zhulin-yeyu/assets.json"`；角色/道具/地点可挂 `"asset"`；每个镜头 `"refs": ["A-CH1-FRONT", ...]`。
- 提示词里写 `@A-CH1-FRONT`；命令按首次引用顺序换成 `@图片1`、`@图片2`… 并生成「素材上传清单」表（`render` / `libtv-nodes` / `prompt` 都换）。
- `validate` / `gates` G9 / `assets` 三处查：文件存在、`sha256` 与钉定值一致（否则 `STALE` 并列出受影响镜头）、`refs` 与 `@token` 互相对齐、`owner` 的 `lock_phrase` 与分镜一致。
- **设定表（v1.3）**：角色 = 1 张正脸 + N 套造型三视图（`label` 短标签、`variant: outfit:*`、`sheet_views: ["front","side","back"]`）；道具 = 三视图 (`view: three_view`)；场景 = 锚点 + 光照变体 (`variant: lighting:*`)。跨 ≥2 镜的角色缺正脸或全身锚点，`assets` 会给 `coverage:` 警告。
- `canvas-plan` 把资产摆成外部画布的样子：左参考区 2 列打组 + 顶板 + 右 3 列生成节点 + 每对 (素材, 镜头) 一条 `edges` 连线 + `打组 / 保存到资产 / 创建副本 / 创建为Skill / 重试`。
- 改了素材：覆盖同路径文件 → `assets --pin` → 重跑 `validate`/`gates` → 重出受影响关键帧。详见 [`prompts/12-asset-layer.md`](prompts/12-asset-layer.md) 与 [`docs/canvas-teardown.md`](docs/canvas-teardown.md)。
- ⚠️ 示例里的 PNG 是**程序生成的占位卡**（图上写着 PLACEHOLDER），只为把链路跑通；换成自己的图后 `--pin` 即可。

## 分镜 JSON 长什么样

顶层字段：

| 字段 | 说明 |
|---|---|
| `version` / `title` / `logline` / `genre` | 版本（`"1.3"`）、片名、一句话故事、类型 |
| `assets_manifest` | 自用资产清单路径（相对分镜文件），没有就省略 |
| `target_model` / `prompt_language` | 模型提示（`seedance-2.5` … `generic`）/ 提示词语种（`en` / `zh`） |
| `style.visual` | **风格锚点**：所有 prompt 都会带上的质感描述 |
| `style.aspect_ratio` / `palette` / `reference` | 画幅、主色调、参考影片 |
| `style.lighting` / `style.camera` / `style.negative` | 全局光线 / 镜头语法 / 通用负面词 |
| `audio.music` / `audio.ambience` | 整片声音基调 |
| `characters[]` | `id`、`name`、`description`、`lock_phrase`、`voice`、`asset` |
| `props[]` / `locations[]` | 道具（含 `state`）；地点（`lighting`、`anchors` 左右陈设顺序）；均可挂 `asset` |
| `continuity_locks[]` | `id`（`LOCK-...`）、`label`、`phrase`（逐字进提示词）、`scope`（`all`/`shots`/`images`）、`shots` |
| `beats[]` | 节拍清单：`id`、`scene`、`description`、`seconds` |
| `shots[]` | 镜头数组 |

每个镜头（`shots[]`）：

| 字段 | 必填 | 说明 |
|---|---|---|
| `id` / `scene` / `shot_size` / `duration_sec` | ✅ | `S01` 起唯一；场景标题行；8 档景别；1–15 秒 |
| `action` | ✅ | **一镜一事**（中文即可） |
| `image_prompt` / `video_prompt` | ✅ | 生图（英文 40–90 词）/ 生视频（英文 40–80 词） |
| `refs[]` | | 本镜用到的素材 id（顺序 = 上传顺序，渲染成 `@图片N`） |
| `frame_prompt` | | 中文分镜图提示词（直呼角色名 + `@A-...` 参考） |
| `beat` | | 认领的拍 id（有 `beats[]` 时 `gates` 强制恰好一次、按顺序） |
| `purpose` / `blocking` / `start_state` / `end_state` | | 戏剧目的 / 走位 / 起手画面 / 收尾画面 |
| `camera_angle` / `camera_movement` / `lens` / `composition` / `lighting` | | 机位角度 / 一个运镜 / 焦段 / 构图 / 主光方向 |
| `characters[]` / `props[]` | | 出场角色与道具 |
| `dialogue` / `dialogue_speaker` / `sound` | | 台词（逐字）/ 说话人 / 音效 |
| `continuity_locks[]` | | 本镜生效的锁 id |
| `negative_prompt` / `transition` / `notes` | | 负面词 / 转场 / 备注 |

字段约束由 [`schema/storyboard.schema.json`](schema/storyboard.schema.json) 定义；`storyboard.py validate` 内置同一套检查，不需要装 `jsonschema`。

## 工作流

1. **戏（01 编剧大师）**：创意 → `screenplay-brief`：premise 四问 → 每场 GOTR + 价值翻转 → 节拍表（每拍带秒数）。
2. **镜（02 分镜大师）**：brief → `storyboard.json` v1.3：覆盖、轴线、30° 规则、景别呼吸、运镜动机、构图、光向、调度、连戏锁、`refs`。
3. **画（03 画布大师）**：`assets --pin` → `gates` → `canvas-plan` / `libtv-nodes` → 左参考区打组上传（按 `@图片N`）→ 连 `refs` 线 → 关键帧 → 视频 → 剪辑导出；花积分前先报预算。
4. **查**：`06` 连续性清单 + `07` 连戏锁 + 跑 `validate` / `assets` / `gates`；失败症状查 `09` 诊断表，模型方言查 `10`。

> 语言：`action` / `notes` 用中文方便审阅；`image_prompt` / `video_prompt` 默认英文（跨模型最稳）。全中文管线把 `prompt_language` 设为 `"zh"`，公式不变。

## 送进 AI 画布（LibTV MCP 示例）

```bash
python3 scripts/storyboard.py libtv-args  examples/zhulin-yeyu.json --project-id <uuid> -o args.json
python3 scripts/storyboard.py libtv-nodes examples/zhulin-yeyu.json --project-id <uuid> --doc -o nodes.json
```

- `libtv-args`：一个 `create_node` 参数对象（整份分镜表 Markdown）。
- `libtv-nodes`：数组 —— 有资产时先一个「素材上传清单」文本节点 `(0,-560)`，`--doc` 再一个分镜表节点 `(420,-560)`，之后每镜一个文本节点（3 列网格，含「素材：@图片N = A-...」行与已替换的 prompt）。`canvas-plan` 在此之上加参考卡、连线与分组（板移到 `y=-1120`）。
- `idempotencyKey` 由内容哈希生成，重复调用不会建重复节点；内容变了才建新的。
- 在支持 LibTV MCP 的 agent（如 Hermes，见 [`xiangye277/hermes-libtv`](https://github.com/xiangye277/hermes-libtv)）里逐条 `create_node` 即可在 Desktop 画布看到分镜。

## 设计原则

- **戏大于镜**：先有冲突与翻转，再谈构图；没有 value shift 的场不进分镜。
- **分镜是数据，不是散文**：可校验、可 diff、可重排。
- **一镜一问**；一个主运镜 + 一个主动作；每个动作都有终点状态。
- **连续性靠工程**：文字锁逐字贴，脸和衣服靠参考图（`@图片N`）；`blocking` 定站位、`lighting` 定光向、首帧只画起点。
- **素材是资产**：有文件、有哈希、有编号、能过期、能 CI 检查。
- **可验证的创作规则**：能机械检查的（拍覆盖、锁词、台词预算、资产新鲜度）写成 `gates` 放进 CI；检查不了的（节奏、审美）留给人。
- **模型无关**：JSON 不绑任何模型 API；模型差异放在 `prompts/10-model-adapters.md`。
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

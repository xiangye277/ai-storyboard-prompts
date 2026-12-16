# 上游源码研究：我们向哪些开源项目学习

> 核对日期：2026-12-17。源码都在本地 shallow clone 读过（`drama-skills` / `shuohao-skills` / `Seedance2-Storyboard-Generator` 用 tarball，其余 `git clone`）。
> 版本钉死在 [`upstream/upstream.json`](../upstream/upstream.json)；`python scripts/check_upstream.py` 检查上游有没有动。

只学**方法、结构与提示词工艺**；文本均为重写，没有搬运上游代码或全文。许可证不一（见每项）：AGPL 与无 LICENSE 的仓只做研究参考，**不复制任何代码/文本片段**。

---

## 1. `zenstory-ai/drama-skills` — 12 个短视频技能（MIT，5.9k★，`9b25bfff`）

**是什么**：面向编剧/漫剧工作室的 AI 短剧创作技能包。技能拆成：原著分析 → 分集剧本 → 视觉设定 → 图片提示词与分镜 → 视频提示词 → 投产 → 剪辑 → 审查；以五份 Markdown 文档（`剧本.md` / `视觉设定.md` / `分镜.md` / `图片提示词.md` / `视频提示词.md`）管项目。
**源码级收获**：

- `continuity-and-locks.md`：**连戏锁** `LOCK-...` 与 `锁定词` —— 精炼静态名词短语（颜色+材质/款式），原字贴进首帧/文生视频/未锁参考图的提示词；已挂起始帧或主体参考图的镜头自动豁免。→ 本仓 `continuity_locks[]` + gate G4（[`prompts/07-continuity-locks.md`](../prompts/07-continuity-locks.md)）
- `shot-craft.md`：场次覆盖、**节拍拆镜**、每镜目的、接招反应、景别呼吸（主力景别上下浮动，大远景/大特写留给重音）、对白估时与拆镜、全集时长核对 → [`prompts/11-quality-gates.md`](../prompts/11-quality-gates.md)
- `keyframe-craft.md`：五步首帧写法；首帧只画起点、尾帧只画终点；**换朝向时列出「画面从左到右依次是…」**，并附小样本实测（灯位 4/4 修正）→ [`prompts/08-slot-order.md`](../prompts/08-slot-order.md)
- `video-prompt-guide.md`：单镜七段结构、参考分工（图生视频不重复参考图已承载的静态信息）、双人争抢/脑内心理/否定句的改写技巧、打戏「每个标秒时段只让一人出招」
- `performance-action-timing.md`：微表情发力顺序「感官截获 → 情绪渗出 → 重心/决断 → 落定」；标秒分段必须铺满 `duration_sec`
- `format-spec.md`：`SHOT-...` 机读格式，`输入参考图` 的十种 `用途`（外貌/主体/造型状态/空间布局/构图/尺度/效果/起始帧/结束帧/风格）与每镜配额
- `model-and-delivery-profiles.md` 与模型卡：Seedance 2.0/2.5、Kling 4.0/4.5、MiniMax H3、MAGI-2、Wan 3.0、HappyWan → 压缩为 [`prompts/10-model-adapters.md`](../prompts/10-model-adapters.md)

## 2. `wuwangzhang1216/DirectorSKILL` — 导演/预演技能（MIT，529★，`c65ae0d1`）

**是什么**：一个 `cinematic-director` 技能：把剧本/散文/关键帧变成 beat sheet、director's book、blocking、shot list with coverage、keyframe & video prompts、sound plan、edit timeline、continuity bible、QC 修复；含 20 个导演风格模块。
**源码级收获**：

- 关键帧 **9 槽顺序**（景别+角度+焦段 / 空间陈设 / 人物落位 / 定格姿态 / 服饰道具 / 地点时代 / 光源方向 / 构图 / 质感），以及「不写运镜进静帧」「别把机位高度写成 mm」等禁区 → [`prompts/08-slot-order.md`](../prompts/08-slot-order.md)
- 视频提示词 **7 槽 + 词数预算**（图生视频 40–80 词；动作 32%、终点 15% 永不删）→ 同上
- 11 条 hard rules：story function first、blocking before framing、one dominant camera move + one primary action、every action has an end state、behavior not emotion、continuity is engineered、the keyframe is the control point、match the tool's control surface、targeted negatives naming instances、one style lens at a time、answer the size of the question
- failure-modes：症状 → 诊断码 → 修法（本仓压成表）→ [`prompts/09-failure-modes.md`](../prompts/09-failure-modes.md)
- Shot plan 字段字典（`Sec`, `Beat / function`, `Light dir`, `Continuity anchors`, `Risk`, `Transition`）→ 本仓 shot 新字段 `purpose` / `lighting` / `transition` 等

## 3. `eternityspring/shuohao-skills` — 短剧全流程技能（Apache-2.0，7.8k★，`d40251d2`）

**是什么**：7 个技能 `novel-outline → novel-script → novel-characters → novel-art → character-refs → novel-staging → novel-storyboard`；每个技能带零依赖 Node 脚本 + 质量门。
**源码级收获**：

- `novel-storyboard/references/schema.md`：**段（≤15s，一次生成）→ 分镜（2–5s）→ 分镜图（每切一张关键帧）** 三层结构；点赞/认领节拍 `beats: [起, 止]`，每个拍恰好被一个镜头认领、按顺序 → 本仓 `beats[]` + `shot.beat` + G3
- 构图量化六字段：`lens` / `cameraPosition` / `composition` / `eyeline` / `focus` / `stability`；`blocking` 段级一份 → 本仓 shot 字段 `lens` / `camera_angle` / `composition` / `blocking`
- `shot-writing.md`：视频正文用**通用身份**（不写角色名），`frame` 分镜图提示词**直呼其名**（配设定图用）；声音分三层（台词 / 声景 / 配乐）；"声景也是动作指令"；不写画风进正文 → [`prompts/08-slot-order.md`](../prompts/08-slot-order.md)
- 18 道机械质量门（节拍全覆盖、段 ≤15s、每切 2–5s、台词装得下、集时长 ±15%、…）→ 本仓 `gates` 的实现依据（[`prompts/11-quality-gates.md`](../prompts/11-quality-gates.md)）

## 4. `liangdabiao/Seedance2-Storyboard-Generator` — Seedance 分镜生成技能（3.1k★，`ab54d2ef`，**无 LICENSE 文件**）

**是什么**：面向 Seedance 2.0 的一整套 skill：「文-资-视-剪」工作流、短剧剧本格式、资产清单与提示词、Seedance 分镜表（15s 时间块 + `@图片N`）。
**源码级收获（参考，不抄文本）**：

- 资产提示词规则：人物必须全身正面 / 纯白背景 / 含鞋 / 中性表情；场景至少三张（正打 / 反打 / 侧面全景）；道具纯白背景 —— 写进 `docs/upstream-research.md` 备忘，未固化到 CLI
- 分镜时间块格式 `0-3秒：场景建立 - 远景 …` + `【声音】` + `【参考】@图片1 …` → 本仓 `video_prompt` 的 `0.0–3.0s` 写法与 `08-model-adapters.md` 的 `@图片N` 说明
- 说明：该仓未附 LICENSE，**只借鉴工作流思路，不复制代码或大段文本**。

## 5. `neopen/story-shot-agent`（PenShot）— 分镜规划引擎（Apache-2.0，259★，`abb21522`）

**是什么**：LangGraph 编排的「剧本 → 可验证分镜规划」引擎；输出一份 `FilmPlan` JSON 契约，JSON Schema + 语义双重校验；多端入口（SDK / CLI / REST / MCP）。
**源码级收获**：

- `film-plan.schema.json`：一份计划里同时含 `script / storyboard / characters / scenes / shots / fragments / prompts / assets / style_profile / continuity / quality_report / provenance`，以及 `revision` 单一递增号 —— 说明「分镜 JSON 不只是镜头列表，还可以带连续性报告与质量报告」→ 本仓在 `storyboard.schema.json` 里补上 `version`、`characters`、`props`、`locations`、`continuity_locks`、`beats`（保持轻量，不引入 20 个顶层区块）
- `shot.schema.json`：`camera{angle,movement,lens}` / `visual_description{environment,lighting,visual_style}` / `character_ids` / `prompt_ids` → 本仓 shot 字段 `camera_angle` / `lens` / `lighting` / `props`
- `prompts[]` 记录 `target_type` / `prompt_type` / `language` / `negative_prompt` → 对应本仓 `image_prompt`/`video_prompt`/`negative_prompt`/`prompt_language`

## 6. 其它参考平台（只读 README/结构，未取代码）

| 仓库 | 许可 | 看什么 |
|---|---|---|
| `HBAI-Ltd/Toonflow-app`（24.6k★） | MIT | 无限画布 + 3D 预演 + 逐镜生成的产品形态；LibTV 之外的另一条路 |
| `Forget-C/Jellyfish`（7.7k★） | Apache-2.0 | **自带 MCP 集成**的短剧画布工作台；外部 MCP 客户端可读写候选帧 |
| `ArcReel/ArcReel`（7.6k★） | AGPL-3.0 | 小说 → 资产 → 分镜 → 视频 → 剪映草稿的自托管流水线；资产一致性参考 |
| `ddcat-ai/open-ai-canvas` 影策（2.3k★） | MIT | 无限画布 + 世界引擎，Agent 在画布上操作 |
| `shijue-aid/aid-studio`（2.1k★） | MIT | 自托管漫剧工作台（剧本/角色/分镜/配音） |

## 7. 我们有意没做的

- **不抄整套剧本创作技能**（drama-skills 的 12 个技能有 100+ KB 规则文档）。本仓保持「一个 JSON + 一组模板 + 一个零依赖脚本」的轻定位。
- **不把 3D 预演 / 无限画布** 做进来（Toonflow / 影策的领域），画布交给 LibTV / Hermes（见 `hermes-libtv` 仓）。
- **不绑平台 API**；只产出模板与可校验 JSON，投到哪个模型由调用方决定。
- **不复制 AGPL / 无 LICENSE 仓的代码**。

## 8. 上游变化怎么跟

1. `python scripts/check_upstream.py` —— 对比钉死的 commit，列出有新提交的仓与 compare 链接。
2. 看 diff（重点：`drama-skills` 的 `skills/short-drama-*/references/`、`DirectorSKILL` 的 `SKILL.md` / `assets/`、`shuohao-skills` 的 `skills/novel-storyboard/references/`）。
3. 有实质更新 → 改本仓对应的 `prompts/*.md` / `schema` / `scripts`，跑 `python -m unittest discover -s tests` 与 `python scripts/storyboard.py gates examples/zhulin-yeyu.json`。
4. 确认后 `python scripts/check_upstream.py --update` 刷新 `upstream/upstream.json`，再 commit & push。
5. GitHub Actions 每周一跑 `check_upstream.py`（不自动改仓，只出报告）。

## 9. 本仓 v1.1 对应 changelog

- `schema/storyboard.schema.json` → v1.1：`version`、`target_model`、`prompt_language`；`style.lighting/camera/negative`；`characters[]`、`props[]`、`locations[]`、`continuity_locks[]`、`beats[]`；shot 增 `beat`、`purpose`、`camera_angle`、`lens`、`composition`、`lighting`、`start_state`、`end_state`、`blocking`、`props`、`dialogue_speaker`、`continuity_locks`、`frame_prompt`、`transition`
- `scripts/storyboard.py`：`validate` 增交叉引用/类型校验；新增 `gates`（8 条质量门）与 `libtv-nodes`（每镜一个画布节点）；`render` 输出连戏锁/拍表/新字段
- `prompts/07–11`：连戏锁、槽位顺序、失败诊断、模型适配、质量门
- `upstream/` + `scripts/check_upstream.py` + `.github/workflows/`：上游钉死与追踪、CI
- `examples/zhulin-yeyu.json`、`templates/storyboard.template.json` 升到 v1.1

### v1.2 增补（不是从上游抄的，是本仓自己的资产层）

- 上游里「自用资产 + 提示词」的四种做法（`Seedance2-Storyboard-Generator` 的素材清单 + `@图片N`、`drama-skills` 的视觉设定与 authored records、`story-shot-agent/PenShot` 的 asset_plan→AssetManifest、`shuohao-skills` 的 character-refs 锚点 + 分档）已吸收成本仓的**自用资产层**：`assets/<项目>/assets.json`、`shots[].refs[]`、`@A-...` → `@图片N`、sha256 过期判定、`assets --pin`；说明见 `prompts/12-asset-layer.md`。
- 分档规则（tier 1 锚点 → tier 2 脸/侧/背 → tier 3 细节 → tier 4 额外；派生视图只参考锚点）取自 `shuohao-skills/character-refs` 的思路，重写为清单字段 `tier` / `parent`；没有复制其脚本或资源。
- `Seedance2-Storyboard-Generator` 仍为无 LICENSE：只借鉴「素材上传清单 → `@图片N` 作为…参考」的结构，占位 PNG 为本仓程序生成的原创图。

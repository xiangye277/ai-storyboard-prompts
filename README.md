# AI 提示词分镜设计 · `ai-storyboard-prompts`

把**一句话创意**写成**可执行的分镜表**：结构化 JSON → 分镜文档 → 生图 prompt / 生视频 prompt → 直接进 AI 视频画布。

一个 JSON 文件同时驱动四件事：人工审阅的分镜表（Markdown）、批量出图的 image prompt、逐镜出视频的 video prompt、以及投给支持 MCP 的画布（如 LibTV）的节点内容。纯标准库、无依赖，`pip install` 都不用。

```
examples/zhulin-yeyu.json  ──render──▶  storyboard.md   （分镜表：景别 / 运镜 / 时长 / 动作 / prompt）
                           ──export-csv──▶  storyboard.csv
                           ──libtv-args──▶  create_node 参数（写进 LibTV 画布）
```

---

## 目录

| 路径 | 内容 |
|---|---|
| [`schema/storyboard.schema.json`](schema/storyboard.schema.json) | 分镜表 JSON Schema（顶层 + 每个镜头 15 个字段） |
| [`prompts/01-idea-to-storyboard.md`](prompts/01-idea-to-storyboard.md) | system prompt：创意 → 分镜表（10 条硬规则） |
| [`prompts/02-shot-to-image-prompt.md`](prompts/02-shot-to-image-prompt.md) | 单镜头 → 生图 prompt 的公式与示例 |
| [`prompts/03-shot-to-video-prompt.md`](prompts/03-shot-to-video-prompt.md) | 单镜头 → 生视频 prompt 的公式与示例 |
| [`prompts/04-continuity-check.md`](prompts/04-continuity-check.md) | 连续性检查清单（角色 / 光向 / 道具 / 轴线 / 节奏） |
| [`docs/how-to-write-prompts.md`](docs/how-to-write-prompts.md) | 中英镜头语言词表、常见废片与修法、模型适配表 |
| [`examples/zhulin-yeyu.json`](examples/zhulin-yeyu.json) | 完整示例：武侠短片《竹林夜雨》5 镜 25 秒 |
| [`templates/storyboard.template.json`](templates/storyboard.template.json) | 空白骨架，配 `storyboard.py new` 使用 |
| [`scripts/storyboard.py`](scripts/storyboard.py) | 命令行：`validate` / `render` / `export-csv` / `libtv-args` / `prompt` / `new` |
| [`tests/test_storyboard.py`](tests/test_storyboard.py) | 8 个 unittest（校验、渲染、CSV、LibTV 参数、CLI） |

## 快速开始

要求 Python 3.9+，只用标准库。

```bash
# 1) 校验示例分镜
python3 scripts/storyboard.py validate examples/zhulin-yeyu.json
#    OK: 5 shots, 25s total

# 2) 渲染成可读分镜表
python3 scripts/storyboard.py render examples/zhulin-yeyu.json -o storyboard.md

# 3) 导出 CSV（Excel / 飞书表格可直接打开）
python3 scripts/storyboard.py export-csv examples/zhulin-yeyu.json -o storyboard.csv

# 4) 只看第 4 镜的生视频 prompt
python3 scripts/storyboard.py prompt examples/zhulin-yeyu.json S04 --kind video

# 5) 生成新骨架
python3 scripts/storyboard.py new "雨夜便利店" -o my-flick.json

# 6) 跑测试
python3 -m unittest discover -s tests -v
```

## 分镜 JSON 长什么样

顶层字段：

| 字段 | 说明 |
|---|---|
| `title` / `logline` | 片名 / 一句话故事 |
| `genre` | 类型（武侠 / 悬疑…） |
| `style.visual` | **风格锚点**：所有 prompt 都会带上的质感描述 |
| `style.aspect_ratio` | 画幅，默认 `16:9` |
| `style.reference` | 参考影片 / 摄影风格（给人和模型看的） |
| `style.palette` | 主色调数组 |
| `audio.music` / `audio.ambience` | 整片声音基调 |
| `shots[]` | 镜头数组（3–12 个为宜） |

每个镜头（`shots[]` 的元素）：

| 字段 | 必填 | 说明 |
|---|---|---|
| `id` | ✅ | `S01` 起，唯一 |
| `scene` | ✅ | 场景标题行，如 `EXT. 竹林 - 夜` |
| `shot_size` | ✅ | 大远景 / 远景 / 全景 / 中景 / 中近景 / 近景 / 特写 / 大特写 |
| `camera_movement` | | 运镜：固定 / 缓推 / 环绕 / 手持跟拍… |
| `duration_sec` | ✅ | 1–15 的整数（秒） |
| `location` / `time_of_day` | | 地点 / 时间 |
| `characters[]` | | 出场角色名 |
| `action` | ✅ | **一镜一事**的画面动作描述（中文即可） |
| `dialogue` / `sound` | | 台词 / 音效 |
| `image_prompt` | ✅ | 生图 prompt（英文，40–90 词，含景别 + 主体 + 光 + 质感 + 画幅） |
| `video_prompt` | ✅ | 生视频 prompt（英文，运镜 + 动作 → 结果 + 速度 + 秒数） |
| `negative_prompt` | | 负面词（畸形手、文字水印、过曝…） |
| `notes` | | 导演备注 / 假设 |

字段约束由 [`schema/storyboard.schema.json`](schema/storyboard.schema.json) 定义；`storyboard.py validate` 内置同一套检查，不需要装 `jsonschema`。

## 工作流：四段提示词

1. **创意 → 分镜表**：把 [`prompts/01-idea-to-storyboard.md`](prompts/01-idea-to-storyboard.md) 作为 system prompt 交给任意大模型，附上你的创意和目标时长（例如「30 秒，5 镜，16:9，武侠悬疑」），它会直接吐出符合 schema 的 JSON。
2. **微调**：改 `style.visual` 定全片质感；逐镜改 `action`。跑 `validate` 确保没破格式。
3. **出 prompt**：`02` 和 `03` 是模板与公式（`storyboard.py prompt` 可以从 JSON 里直接取）。
4. **连续性检查**：按 [`04-continuity-check.md`](prompts/04-continuity-check.md) 过一遍角色外观、光向、道具状态、景别节奏。

> 关于语言：`action` / `notes` 用中文方便审阅；`image_prompt` / `video_prompt` 用英文，因为跨模型（Flux、Midjourney、Runway、Kling、Seedance…）最稳。如果你的管线全是国产模型（Seedream / 可灵 / LibTV），把 prompt 改写成中文同样成立——公式不变。

## 送进 AI 画布（LibTV MCP 示例）

`libtv-args` 会输出一份可直接作为 LibTV 云端 MCP `create_node` arguments 的 JSON（一个 `text` 节点，内容为渲染好的分镜 Markdown）：

```bash
python3 scripts/storyboard.py libtv-args examples/zhulin-yeyu.json \
    --project-id <你的项目UUID> -o args.json
```

```jsonc
{
  "projectId": "<你的项目UUID>",
  "nodeType": "text",
  "name": "竹林夜雨 · 分镜表",
  "idempotencyKey": "storyboard-<sha256 前 12 位>",
  "data": { "content": "# 竹林夜雨\n..." },
  "x": 0, "y": 0
}
```

在支持 LibTV MCP 的 agent（例如 Hermes，见 [`xiangye277/hermes-libtv`](https://github.com/xiangye277/hermes-libtv)）里执行 `create_node(args)`，打开 LibTV Desktop 画布就能看到分镜表。`idempotencyKey` 由内容哈希生成，重复调用同一份分镜不会建出重复节点。

## 设计原则

- **分镜是数据，不是散文**：每个镜头是带 id、景别、时长、双向 prompt 的对象，可校验、可 diff、可重排。
- **一镜一事**：一个镜头只承担一个动作或一个情绪；超过两拍就拆镜。
- **先定风格锚点，再写镜头**：`style.visual` 翻译成固定的英文质感短语，复制进每条 prompt，避免逐镜漂移。
- **连续性写进数据**：角色描述、光向、道具状态在相邻镜头逐字复用；变化一定要有 `notes`。
- **模型无关**：JSON 不绑任何模型 API；prompt 是纯文本，换模型只换后半段参数。

## 参与

Issue / PR 都欢迎：新提示词模板（例如广告、MV、短剧）、新语言版本的 prompt、模型适配经验、`libtv-args` 以外的导出器（Runway / 可灵 / 即梦 批量任务表）。

## License

[MIT](LICENSE) © 2026 xiangye277

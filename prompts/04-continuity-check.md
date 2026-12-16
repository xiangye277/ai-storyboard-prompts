# 连续性检查清单（拿到分镜表后跑一遍）

按镜头逐项过；有问题把「怎么改」写进对应的 `notes` 或直接改字段。

| 项 | 检查什么 | 常见修法 |
|---|---|---|
| 角色外观 | 同一角色的服装、发型、配饰、武器在相邻镜头是否逐字一致 | 把角色描述固定成一段英文短语，复制到每个镜头 |
| 光向 | 主光从哪侧来（左/右/上）；相邻镜头的明暗方向是否一致 | 统一写 `key light from camera-left` 或暖灯在画面中心 |
| 道具 | 孤灯、剑、水洼等是否随剧情状态变化（灯灭/剑断/雨停） | 在 `notes` 明确道具状态进入下一镜 |
| 空间 | 两人相对位置（白衣左 / 黑衣右）是否翻转 | 越过轴线的镜头要有意写 `cross the line` |
| 时间 | 雨量、天色随镜头递进是否符合「雨停」等设定 | `sound` / `action` 同步更新 |
| 节奏 | 景别有递进，没有连续三镜同景别 | 大远景 → 特写 → 中景 → 近景 → 远景 |
| 时长 | 各镜头 `duration_sec` 之和 = 目标时长（±1s） | 调整过渡镜 |
| 画幅 | 所有 prompt 结尾画幅与 `style.aspect_ratio` 一致 | 批量替换 |
| 安全 | 无真实名人名、无精确文字/数字要求、无版权 IP 名 | 改成通用描述 |

## 快速命令

```bash
python scripts/storyboard.py validate examples/zhulin-yeyu.json
python scripts/storyboard.py render   examples/zhulin-yeyu.json -o storyboard.md
python scripts/storyboard.py export-csv examples/zhulin-yeyu.json -o storyboard.csv
```

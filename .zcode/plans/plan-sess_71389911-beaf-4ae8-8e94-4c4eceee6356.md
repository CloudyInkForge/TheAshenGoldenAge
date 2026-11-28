# 自动生成地图定位器脚本设计方案

## Context

mod 采用"复用原版省份 ID 空间 + 重绘 provinces.png 地理"的移植方式，但 `gfx/map/map_object_data/` 下的定位器（建筑/军队/围攻/战斗/商埠等 3D 锚点）仍缺失——游戏会回退到原版定位器，其坐标对应旧地理，导致建筑、军队棋子、战场等摆错位置。需要一个可靠脚本，从**新的 provinces.png** 批量生成全套定位器，坐标自洽、可重复运行、带校验报告。

## 方案总览

新建一个脚本 `tools/gen_map_locators.py`（遵循 `tools/province_history.py` 的现有规范：argparse、项目根自动推断、默认路径常量、中文 docstring/注释）。

**依赖**：需要先 `C:/Python313/python -m pip install numpy pillow`（42.5M 像素必须向量化处理；scipy 不装，连通域标记用脚本内自带的 numpy 游程并查集实现）。

## 输入

| 来源 | 用途 |
|---|---|
| mod `map_data/definition.csv` | id ↔ RGB 颜色 ↔ 名称 |
| mod `map_data/provinces.png` | 每省像素（9216×4608） |
| 原版 `map_data/default.map`（mod 无 override 时回退） | `sea_zones`/`lakes` 区间 → 海省/湖省集合，land = 其余 id |
| 原版 `gfx/map/map_object_data/*.txt` | ①提取每个文件的**头部模板**（`game_object_locator={ name/render_pass/clamp_to_water_level/generated_content/layer`，原样复用，防版本漂移）；②保留原版 `id=0` 哨兵实例（stack/combat 文件里的空省锚） |

## 核心算法（每省锚点计算）

1. **颜色→id 映射**：PIL 读 PNG → numpy RGB → 打包 int32 → LUT 查表得全图像素省份图（一次向量化，~170MB 内存）。
2. **质心**：`np.bincount` 按 id 累加 x/y 与计数 → 亚像素质心。
3. **最大连通域精化**（对每个有像素的 id）：取 bbox 裁剪 → 连通域标记（优先 scipy 若装了，否则自实现游程并查集）→ 取最大连通域重算质心；若最大域 < 80% 像素 → 标记 `fragmented`（断岛/绘制错误预警）。
4. **质心入域钳制**：若质心像素不属于本省（凹形省/断岛），移到本省最大连通域中离质心最近的像素，标记 `clamped`。
5. **世界坐标**：`x = 像素x + 0.5`，`z = 4608 − 像素y − 0.5`，`y = 0`（冰岛/罗马两点已验证；公式随 PNG 实际尺寸自适应）。
6. **旋转/缩放**：初版一律单位四元数 `{0,0,0,1}`、scale `{1,1,1}`（原版有朝向，后续可在地图编辑器里手调重点城市）。

## 输出文件（写入 mod `TheAshenGoldenAge/gfx/map/map_object_data/`，文件名与原版一致，整体覆盖）

| 文件 | 覆盖 id 集合 | 原版参照数 |
|---|---|---|
| `building_locators.txt` / `special_building_locators.txt` / `entrepot_locators.txt` / `siege_locators.txt` / `activities.txt` | 仅陆地省（= 原版 11490 的口径） | 11490 |
| `combat_locators.txt` / `player_stack_locators.txt` / `other_stack_locators.txt` / `stack_locators.txt` | 陆地省 + 海省（超集，原版本就含海省 id）+ 保留原版 `id=0` | 4481~12271 |

实例格式严格对齐原版：BOM、LF、Tab、`%.6f` 浮点、按 id 升序、字节级确定性（重跑输出不变）。

## 校验与报告（"靠谱"的核心）

- **硬错误（中止）**：PNG 尺寸 ≠ 原版；definition.csv 内 id/颜色重复；输入文件缺失。
- **软问题（报告 + 继续跑）**：definition 有 id 但图上没画（列出，陆地上漏画会破省）；图上有颜色但 definition 没有（统计+采样）；质心被钳制/碎裂省/极小省（<50px）。
- **产物**：
  - `tools/output/map_locators_report.json` + `map_locators_report.csv`（每省：id、名称、像素数、连通域数、最大域占比、像素坐标、世界坐标、flags）
  - `--debug-overlay`（默认开）：生成叠加质心红点 + 问题省高亮的 PNG 到 `tools/output/`，肉眼快速验收
  - 控制台摘要

## CLI

```
python tools/gen_map_locators.py [--game G:/CK3/Crusader Kings III/game]
  [--mod TheAshenGoldenAge] [--dry-run] [--only building_locators,...]
  [--only-ids 10905,10073 | -f ids.txt] [--land-mode defaultmap|titles|all] [--no-overlay]
```
`--dry-run` 只算不写；`--only-ids` 支持以后只重定位个别省；`land-mode=titles` 备用（以 landed_titles 绑定为准），默认 `defaultmap`。

## 实施步骤

1. `pip install numpy pillow`（装到 C:/Python313）
2. 编写 `tools/gen_map_locators.py`（单文件，~450 行，纯函数分层：解析 → 像素统计 → 锚点计算 → 渲染输出 → 报告）
3. `--dry-run` 跑通全图 → 审查报告（重点：陆地主锚数、碎裂省列表、质心钳制列表）
4. 正式生成 9 个文件 + 报告 + overlay
5. 抽查 overlay 图：质心无落水、无偏移到邻省
6. 进游戏验证（用户）：建筑出现在各省中心、围攻/战斗/军队锚正常、无 locator 报错日志

## 非目标（后续另做）

`docks.txt`/`bridges.txt`/`lakes.txt`/城市簇（changan_building 等）装饰物、`positions.txt`（已证实是死文件，不碰）、`province_terrain`/`climate.txt`/`geographical_regions`（属其他流水线）。另外提醒：原版的装饰物文件会继续生效，若新地理上有漂浮的桥/码头/长城，后续需逐个清空或重摆。
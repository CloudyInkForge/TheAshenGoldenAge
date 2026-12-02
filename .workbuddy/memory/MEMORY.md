# TheAshenGoldenAge 项目长期记忆

## 基础
- CK3 **1.21.0**；主模组 `TheAshenGoldenAge/`，`OLD/` 仅作回滚参考，不再修改。
- 东亚地图 1371 省，`descriptor.mod` 已 replace_path：landed_titles / history(provinces,characters,titles)。
- 书签开局 305.1.25 / 313.4.1 / 339.1.1 / 347.1.1 / 361.1.1（四个"时代"对应人口表 01–04 列）。

## 地形优劣的唯一权威来源
`OLD/01/tools/provincedata/`（**不要再用原版 terrain tier 或自造温湿矩阵判断优劣**）：
- `config.py`：等降水线 400/800/1600、积温线 3000/4500/5300/6000、海拔 1000/2000/3000、8 气候带 a/b/c 比例。
- 第13列气候：1 高温 / 2 炎热 / 3 温润 / 4 温暖 / 5 温和 / 6 湿润草原 / 7 干旱草原 / 8 戈壁沙漠。
- 第16列平坦度 = 平原×10 + 丘陵×3 + 高原×1，再乘方差系数；`apply_end.py` 带内按平坦度降序切 a/b/c（a 最平）。
- `analyze.py` 内置换算表：15 地形 × 产业 × 四时代户口。**04 列户口 = 地形优劣**。

## 15 地形定档（04 户口 / 产业）
SST_BSN 4.00 圩田 > MST_PLN 3.50 水田 > NST_PLN 2.50 水旱田 > WT_FLD 2.00 良田 > MST_HIL 1.80 水梯田 = SST_HIL 1.80 梯田 > WT_PLN 1.50 农田 = NST_HIL 1.50 水旱梯田 > MST_VLY 1.20 小水田（**谷地，非河谷**） > CT_PLT 1.00 旱田 > WT_HIL 0.90 小农田 > CT_HIL 0.37 小旱田 > JGL 0.22 牧田 > GOB/DSR 0.12 牧场/薄田。

## 地形修正约定（v3）
- 冲突项 2–9 是刻意设计，不得修改（负 hard_casualty、retreat_losses -0.6、平原 advantage 3~4、supply 与 provision_cost 矛盾、非标补给档、危险色=地形色、combat_effects 无 name/image、combat_width 现状）。
- 只改：废弃字段 `development_growth_factor`→`prosperity_growth_factor`（28 处）、危险值双轨合一、补 `agricultural_tax_mult` / `province_size_baseline_add` / `county_fertility_growth_add`。
- 农税 = -(1-t)，基线 = -100+300t，t 为户口对数归一；基线必须写数字，不能走 tier 宏。
- `terrain_types` 是 keyed DB：同名文件整份替换，同 key 整块替换（块必须写全字段）；`@provisions_cost_*` 是文件局部宏，01 文件需自行重定义。

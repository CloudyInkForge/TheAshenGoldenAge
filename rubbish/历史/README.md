# 历史数据目录（TheAshenGoldenAge 头衔历史研究底稿）

本目录是模组头衔历史的**研究底稿与数据源**，生成产物在 `TheAshenGoldenAge/history/`。

## 管线

```
《中国行政区划通史·三国两晋南朝卷(上)》PDF（D:\CloudyInkForge\CK3\MAPS\）
        │  书页N = PDF页 N+24；无文字层，130dpi渲染逐页视觉转录
        ▼
raw/*.md                     —— 逐页忠实转录（保真底稿，含(?)疑字标注）
        │
        ├─ 晋_太康二年281行政区划.md（书766-774）─┐
        ├─ 晋_永兴元年304行政区划.md（书775-788）─┴→ 郡县变迁_西晋_281至304.md（程序化比对）
        ├─ 西晋都督区.md（书193-210）───────────┐
        ├─ 东晋都督区.md（书211-231）───────────┴→ 都督区与e头衔对照.md
        ├─ 东晋沿革_*.md（书789-894）────────────→ 郡县变迁_东晋_州总述辑录.md
        └─ 东晋_义熙十四年418行政区划.md（书895-903）
        │
holders/holders_<年>.md       —— 晋书+资治通鉴逐条系年考证（8个剧本日期的方镇刺史/都督，
                                 每条含官职原文、卷次出处、置信度）
        │  人工 curated
        ▼
tools/holders_data.py         —— 各日期 e/k 持有配置 + 设计人物 + 帝位链
        │  tools/build_taga_title_history.py
        ▼
TheAshenGoldenAge/history/titles/e_taga_hanjin.txt   （头衔历史）
TheAshenGoldenAge/history/characters/jin.txt          （人物，OLD 设计版导入+研究新增+占位）
TheAshenGoldenAge/common/dynasties/00_taga_dynasties.txt（自 OLD 导入，culture 暂落 han）
```

## 头衔体系（与用户设计约定一致）

- **d = 郡**，**c = 治所城/县组团**，**b = 县**（b 依赖成组，不单独设史）。
- **k = 州**；有时为小于州的都督区（会稽五郡、三魏、定、朔方、江西等，见 `都督区与e头衔对照.md` 附录）。
- **e = 都督区**（一般大于州，如都督数州军事；有时与州等同）。
- **e/k 范围相等且都督刺史分置**时：两个头衔各有持有人，各自直辖治所伯爵领
  （生成器按"d/k/e 治所堆叠"惯例处理：无研究持有者时，d/k/e 挂其治所 c 的当日持有者）。

## 各剧本日期（common/bookmarks）

| 日期 | 年号 | 数据源 |
|---|---|---|
| 305.1.25 | 永兴二年 | OLD 设计版全量移植（e_taga_hanjin.txt 305 条目）+ 304 断代验证 |
| 313.4.1 | 建兴元年 | holders/holders_313.md |
| 327.12.8 | 咸和二年 | holders/holders_327.md |
| 339.1.1 | 咸康五年 | holders/holders_339.md |
| 347.1.1 | 永和三年 | holders/holders_347.md |
| 361.1.1 | 升平五年 | holders/holders_361.md |
| 373.1.1 | 咸安二年 | holders/holders_373.md |
| 377.12.1 | 太元二年 | holders/holders_377.md |

## 结算规则（tools/build_taga_title_history.py）

1. `305.1.25 / 327.12.8 / 361.1.1`：原样移植 OLD 头衔历史（滤除 government 行、自引 liege 行），
   再按 `holders_data.HOLDERS` 覆盖 holder/liege（保留 set_title_name 等效果）。
2. `313/339/347/373/377`：逐头衔结算——配置指定者用设计人物；上一日期持有者存活则沿用（不写块）；
   已死者：c 级生成占位人物 `{title}_{年}`（生卒=日期±30年，姓名沿用305设计人物），
   d/k/e 级挂其治所 c 当日持有者。
3. liege = 最近一个有人的法理上级，全无则 h_taga_hanjin。
4. h_taga_hanjin = 帝位链（holders_data.EMPERORS，惠帝至孝武帝 12 帝）+ OLD 治所迁移效果。
5. 政府行不写（新模组未定义政体）；religion jingxue→confucian_faith、culture TAGA_jin→han
   （新模组暂未定义自定义宗教/文化，待用户补 common 后可改回——见生成文件头注释）。

## 生成与校验

```bash
python tools/build_taga_title_history.py            # 生成三个文件
python tools/build_taga_title_history.py --dry-run  # 只打印统计
```

校验项（生成后手动）：花括号平衡、holder 全部在 characters 中有定义、
每块日期升序且不重复、块数=905（884 OLD 覆盖 + 21 个 305 无人持有的 e/k）。

## 已知取舍

- 305 年 d/c 级全部沿用 OLD 设计人物（用户既有设计）；313+ 年死亡者的占位人物按 OLD 惯例
  复制姓名/王朝生成。
- 北方沦陷诸州：研究给出姓名者（石生、石虎、曹嶷、慕容氏、苻氏、吕护、悦绾、张茂、刘卫辰等）
  挂为 k/e 持有人；无考者置 NONE（无人），不臆造。所有条目在 holders_*.md 中带出处与置信度。
- 旧 e/k 范围在东晋大量缩小或侨置，landed_titles de jure 为静态（≈304年断代+东晋实体），
  动态归属全部由 history/titles 的 liege 行表达。

# -*- coding: utf-8 -*-
"""
ek_rulers_305.py — 305.1.25 剧本已设计好的 e/k 级统治者清单
============================================================

数据来源（OLD 存档中手工设计的部分）：
  OLD/01/TheAshenGoldenAge/history/titles/e_taga_hanjin.txt   （头衔历史）
  OLD/01/TheAshenGoldenAge/history/characters/jin.txt         （人物）
  头衔中文名：OLD .../localization/simp_chinese/TAGAtitle_l_simp_chinese.yml
  人物全名：名字键经 OLD .../localization/names/taga_character_names_l_simp_chinese.yml，
            姓氏取自其 dynasty 的 dynn_taga_* 本地化。

格式：每名统治者一条嵌套列表 [头衔键, 头衔英文, 人物名]。

说明：
  * 仓库内并无头衔英文本地化，头衔英文为本文件按汉语拼音补写
    （与书签键 ShiZhi / ZhiGong / XuanWu 的拼写习惯一致）；
    徐州按标准拼音写作 Xuzhou（头衔键内作 xv）。
    凉州 / 梁州拼音同为 Liangzhou，靠头衔键区分。
  * 327.12.8 与 361.1.1 的 holder 全部是 build_title_history.py 自动生成的
    占位角色（生卒＝日期 ±30 年、名字从 _01 角色复制而来），
    不属于已设计内容，故未收录——即"327 年没有已设计统治者"。
  * 帝级本体 h_taga_hanjin（汉晋）不在 e/k 清单内，其 holder 为：
    290.5.16 司马衷 → 325.10.19 司马衍 → 344.9.27 司马聃。
  * 司马模同时持有 k_taga_sanwei（三魏）与 e_taga_ji（冀州），故出现两条。
  * 26 条与头衔历史文件中的出现顺序一致。
"""

EK_RULERS_305 = [
    # 头衔键             头衔英文     人物名        （头衔中文 / OLD 持有者角色 ID）
    ["e_taga_si",        "Sizhou",    "刘暾"],      # 司州 / c_taga_luoyang_01
    ["k_taga_sanwei",    "Sanwei",    "司马模"],    # 三魏 / c_taga_wei_01
    ["e_taga_ji",        "Jizhou",    "司马模"],    # 冀州 / c_taga_wei_01
    ["k_taga_ji",        "Jizhou",    "李义"],      # 冀州 / c_taga_xindu_j_01
    ["k_taga_yang",      "Yangzhou",  "曹虎"],      # 扬州 / c_taga_jiankang_01
    ["k_taga_jiang",     "Jiangzhou", "应邈"],      # 江州 / c_taga_nanchang_01
    ["e_taga_yu",        "Yuzhou",    "司马虓"],    # 豫州 / c_taga_xvchang_01
    ["k_taga_yu",        "Yuzhou",    "刘乔"],      # 豫州 / c_taga_chen_y_01
    ["e_taga_jing",      "Jingzhou",  "刘弘"],      # 荆州 / c_taga_xiangyang_01
    ["k_taga_guang",     "Guangzhou", "王毅"],      # 广州 / c_taga_fanyu_01
    ["k_taga_jiao",      "Jiaozhou",  "吾彦"],      # 交州 / c_taga_longbian_01
    ["e_taga_xv",        "Xuzhou",    "司马楙"],    # 徐州 / c_taga_xiapi_01
    ["e_taga_qing",      "Qingzhou",  "司马略"],    # 青州 / c_taga_linzi_01
    ["k_taga_puyang",    "Puyang",    "苟晞"],      # 濮阳 / c_taga_puyang_01
    ["k_taga_you",       "Youzhou",   "王浚"],      # 幽州 / c_taga_ji_y_01
    ["k_taga_ping",      "Pingzhou",  "李臻"],      # 平州 / c_taga_xiangping_01
    ["k_taga_bing",      "Bingzhou",  "司马腾"],    # 并州 / c_taga_jinyang_01
    ["k_taga_shuofang",  "Shuofang",  "刘诰升爰"],  # 朔方 / c_taga_yunzhong_01
    ["e_taga_liang",     "Liangzhou", "司马颙"],    # 凉州 / c_taga_lantian_01
    ["k_taga_yong",      "Yongzhou",  "高诞"],      # 雍州 / c_taga_gaoling_01
    ["k_taga_liang",     "Liangzhou", "张轨"],      # 凉州 / c_taga_guzang_01
    ["k_taga_qin",       "Qin",       "皇甫重"],    # 秦 / c_taga_ji_q_01
    ["e_taga_yi",        "Yizhou",    "罗尚"],      # 益州 / c_taga_ba_01
    ["k_taga_yi",        "Yizhou",    "李雄"],      # 益州 / c_taga_shu_01
    ["k_taga_liang_yi",  "Liangzhou", "游揩"],      # 梁州 / c_taga_hanzhong_01
    ["k_taga_ning",      "Ningzhou",  "李毅"],      # 宁州 / c_taga_jianning_01
]

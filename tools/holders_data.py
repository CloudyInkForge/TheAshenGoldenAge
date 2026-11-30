# -*- coding: utf-8 -*-
"""
holders_data.py — TheAshenGoldenAge 各剧本日期头衔持有配置（研究 curated 数据）
=============================================================================

数据来源：
  * 历史/holders/holders_*.md        —— 晋书/资治通鉴/方镇年表研究成果（各条目含出处与置信度）
  * 历史/old_title_history_parsed.json —— OLD 设计版 305.1.25（305 全量采用，不在此配置）
  * 历史/raw/*.md                    —— 《中国行政区划通史·三国两晋南朝卷(上)》转录

约定：
  * holder 一律是设计人物字符 ID（人物本体定义在 DESIGNED_CHARACTERS）。
  * 'NONE' 表示该头衔在该日期明确无人持有（州废/陷落无牧守/阙任）；
    上一日期有人时生成器会写 holder = 0。
  * 未列出的头衔走自动策略：上一日期持有者存活则沿用，否则按治所堆叠/占位规则结算。
  * 治所伯爵领与 e/k/d 持有人相同者不另配（生成器按堆叠惯例处理）。
"""

# 剧本日期（书签）
BOOKMARK_DATES = [
    '305.1.25',   # 永兴二年（bm_FJin_heji）
    '313.4.1',    # 建兴元年（bm_PJin_ShiZhi）
    '327.12.8',   # 咸和二年（bm_PJin_test）
    '339.1.1',    # 咸康五年（bm_PJin_ZhiGong）
    '347.1.1',    # 永和三年（bm_PJin_YuanZi）
    '361.1.1',    # 升平五年（bm_PJin_NanJun）
    '373.1.1',    # 宁康元年（bm_PJin_XuanWu）
    '377.12.1',   # 太元二年（bm_PJin_CiLun）
]

# ---------------------------------------------------------------------------
# 帝位链 h_taga_hanjin（晋书纪年；标注"约"者为公历换算近似）
# ---------------------------------------------------------------------------
EMPERORS = [
    ('taga_simazhong',  '290.5.16',  '惠帝 司马衷（OLD 设计）'),
    ('taga_simachi',    '307.1.8',   '怀帝 司马炽，惠帝崩'),
    ('taga_simaye',     '313.4.1',   '愍帝 司马邺，建兴元年四月即位（约）'),
    ('taga_simarui',    '318.4.26',  '元帝 司马睿，太兴元年三月即帝位（愍帝 316.11 已降汉）'),
    ('taga_simashao',   '322.11.10', '明帝 司马绍，永昌元年十一月（约）'),
    ('taga_simayan',    '325.10.19', '成帝 司马衍（OLD 设计）'),
    ('taga_simayue_s',  '342.7.26',  '康帝 司马岳，成帝崩'),
    ('taga_simadan',    '344.9.27',  '穆帝 司马聃（OLD 设计）'),
    ('taga_simapi',     '361.7.10',  '哀帝 司马丕，穆帝崩'),
    ('taga_simayi_he',  '365.3.1',   '废帝 司马奕（海西公），哀帝崩（约）'),
    ('taga_simayu_s',   '372.1.6',   '简文帝 司马昱，咸安元年十一月废帝禅位（约）'),
    ('taga_simayao',    '372.9.12',  '孝武帝 司马曜，简文帝崩（约）'),
]

# h 块迁移治所效果（移植自 OLD）
CAPITAL_EFFECTS = [
    ('305.12.4',  'c_taga_jingzhao'),   # 惠帝幸长安
    ('306.7.5',   'c_taga_luoyang'),    # 还洛阳
    ('318.4.26',  'c_taga_jiankang'),   # 元帝即位建康
]

# ---------------------------------------------------------------------------
# 研究新增设计人物
# ---------------------------------------------------------------------------
DESIGNED_CHARACTERS = {
    # —— 帝位链补缺 ——
    'taga_simachi':   {'name': 'taga_chi',   'dynasty': 'taga_sima', 'birth': '284.1.1',  'death': '313.3.18',  'note': '怀帝 司马炽 307-313'},
    'taga_simaye':    {'name': 'taga_ye_m',  'dynasty': 'taga_sima', 'birth': '300.1.1',  'death': '318.2.7',   'note': '愍帝 司马邺 313-316 降汉'},
    'taga_simarui':   {'name': 'taga_rui',   'dynasty': 'taga_sima', 'birth': '276.1.1',  'death': '322.11.10', 'note': '元帝 司马睿 318-322'},
    'taga_simashao':  {'name': 'taga_shao',  'dynasty': 'taga_sima', 'birth': '299.1.1',  'death': '325.10.18', 'note': '明帝 司马绍 322-325'},
    'taga_simayue_s': {'name': 'taga_yue_s', 'dynasty': 'taga_sima', 'birth': '322.1.1',  'death': '344.9.27',  'note': '康帝 司马岳 342-344'},
    'taga_simapi':    {'name': 'taga_pi',    'dynasty': 'taga_sima', 'birth': '341.1.1',  'death': '365.3.1',   'note': '哀帝 司马丕 361-365'},
    'taga_simayi_he': {'name': 'taga_yi_he', 'dynasty': 'taga_sima', 'birth': '342.1.1',  'death': '386.11.7',  'note': '废帝 司马奕 365-371'},
    'taga_simayu_s':  {'name': 'taga_yu_s',  'dynasty': 'taga_sima', 'birth': '320.1.1',  'death': '372.9.12',  'note': '简文帝 司马昱 371-372'},
    'taga_simayao':   {'name': 'taga_yao',   'dynasty': 'taga_sima', 'birth': '362.1.1',  'death': '396.11.6',  'note': '孝武帝 司马曜 372-396'},

    # —— 313.4.1（建兴元年） holders_313.md ——
    'taga_shile':     {'name': 'taga_shile',    'birth': '274.1.1',  'death': '333.7.21',  'note': '石勒：汉署都督冀幽并营四州、冀州牧，据襄国'},
    'taga_shihu':     {'name': 'taga_shihu',    'birth': '295.1.1',  'death': '349.5.1',   'note': '石虎：313春破邺镇邺，署魏郡方面'},
    'taga_wangjun':   {'name': 'taga_wangjun',  'dynasty': 'taga_wang', 'birth': '252.1.1', 'death': '314.3.1',  'note': '王浚：大司马、大都督督幽冀、幽州牧，镇蓟（314.3为石勒所灭）'},
    'taga_liukun':    {'name': 'taga_liukun',   'dynasty': 'taga_liu', 'birth': '271.1.1', 'death': '318.6.22', 'note': '刘琨：并州刺史、平北大将军，镇晋阳/阳曲'},
    'taga_xunzu':     {'name': 'taga_xunzu',    'birth': '257.1.1',  'death': '322.1.1',   'note': '荀组：领司隶校尉、行豫州刺史事，保开封'},
    'taga_zhouyi':    {'name': 'taga_zhouyi',   'birth': '269.1.1',  'death': '322.1.1',   'note': '周顗：荆州刺史、领护南蛮校尉（312末-313秋冬）'},
    'taga_guomo':     {'name': 'taga_guomo',    'birth': '277.1.1',  'death': '330.1.1',   'note': '郭默：刘琨署河内太守，据怀'},
    'taga_xunsong':   {'name': 'taga_xunsong',  'birth': '262.1.1',  'death': '329.1.1',   'note': '荀崧：监江北军事、后将军，襄城→宛'},
    'taga_caoyi':     {'name': 'taga_caoyi',    'dynasty': 'taga_cao', 'birth': '266.1.1', 'death': '320.1.1',  'note': '曹嶷：汉署青州刺史，镇临淄/广固，半独立'},
    'taga_sujun':     {'name': 'taga_sujun',    'birth': '286.1.1',  'death': '328.1.1',   'note': '苏峻：长广掖县坞主，拒曹嶷'},
    'taga_liuyan':    {'name': 'taga_liuyan',   'dynasty': 'taga_liu', 'birth': '288.1.1', 'death': '318.1.1',  'note': '刘演：刘琨署行北中郎将、兖州刺史，镇廪丘'},
    'taga_xijian':    {'name': 'taga_xijian',   'birth': '269.1.1',  'death': '339.9.1',   'note': '郗鉴：元帝承制兖州刺史，镇邹山/峄山'},
    'taga_gumi':      {'name': 'taga_gumi',     'birth': '258.1.1',  'death': '315.1.1',   'note': '顾秘：交州刺史（约卒于建兴二年前后）'},
    'taga_wangji':    {'name': 'taga_wangji',   'dynasty': 'taga_wang', 'birth': '278.1.1', 'death': '315.1.1',  'note': '王机：312篡据广州'},
    'taga_zhanggui':  {'name': 'taga_zhanggui', 'dynasty': 'taga_zhang', 'birth': '255.1.1', 'death': '314.5.1', 'note': '张轨：护羌校尉、凉州刺史、都督陇右，镇姑臧'},
    'taga_simabao':   {'name': 'taga_bao_s',    'dynasty': 'taga_sima', 'birth': '278.1.1', 'death': '320.1.1',  'note': '司马保：秦州刺史→大司马，镇上邽，总陇右'},
    'taga_quyun':     {'name': 'taga_quyun',    'birth': '272.1.1',  'death': '317.1.1',   'note': '麹允：领雍州刺史、录尚书事，主关中'},
    'taga_lixiong':   {'name': 'taga_lixiong',  'dynasty': 'taga_li', 'birth': '274.1.1',  'death': '334.1.1',  'note': '李雄：成汉皇帝（306-334），益州牧'},
    'taga_zhangguang': {'name': 'taga_zhangguang', 'dynasty': 'taga_zhang', 'birth': '250.1.1', 'death': '313.9.1', 'note': '张光：梁州刺史，镇汉中（313.9卒）'},
    'taga_wangxun':   {'name': 'taga_wangxun',  'birth': '255.1.1',  'death': '323.1.1',   'note': '王逊：南夷校尉、宁州刺史（310-323）'},
    'taga_zhaogu':    {'name': 'taga_zhaogu',   'birth': '280.1.1',  'death': '321.1.1',   'note': '赵固：汉署荆州刺史领河南太守，镇洛阳'},
    'taga_tuobayilu': {'name': 'taga_yilu',     'birth': '250.1.1',  'death': '316.1.1',   'note': '拓跋猗卢：代公（315进代王），都盛乐/平城'},
    'taga_zhugehui':  {'name': 'taga_zhugehui', 'birth': '265.1.1',  'death': '326.1.1',   'note': '诸葛恢：元帝承制会稽太守'},
    'taga_zhangping': {'name': 'taga_zhangping', 'dynasty': 'taga_zhang', 'birth': '278.1.1', 'death': '320.1.1', 'note': '张平：谯坞主，刘演署豫州刺史'},
    'taga_cuiwei':    {'name': 'taga_cuiwei',   'birth': '265.1.1',  'death': '320.1.1',   'note': '崔毖：平州刺史、东夷校尉，镇辽东（王浚妻舅）'},
    'taga_wangdun':   {'name': 'taga_wangdun',  'dynasty': 'taga_wang', 'birth': '266.1.1', 'death': '324.4.1', 'note': '王敦：扬州刺史，屯豫章讨杜弢'},

    # —— 327.12.8（咸和二年） holders_327.md ——
    'taga_wangdao':   {'name': 'taga_wangdao',  'dynasty': 'taga_wang', 'birth': '276.1.1', 'death': '339.7.1',  'note': '王导：司徒、领扬州刺史，都督中外'},
    'taga_zuyue':     {'name': 'taga_zuyue',    'birth': '280.1.1',  'death': '330.1.1',   'note': '祖约：镇西将军、豫州刺史，退保寿春（11月反）'},
    'taga_zuhuan':    {'name': 'taga_zuhuan',   'birth': '300.1.1',  'death': '330.1.1',   'note': '祖涣：沛内史'},
    'taga_wenqiao':   {'name': 'taga_wenqiao',  'birth': '288.1.1',  'death': '329.1.1',   'note': '温峤：都督江州诸军事、江州刺史，镇江州（327.8）'},
    'taga_wangshu':   {'name': 'taga_wangshu',  'dynasty': 'taga_wang', 'birth': '273.1.1', 'death': '329.1.1',  'note': '王舒：会稽内史（327.8出为外援）'},
    'taga_taoakan':   {'name': 'taga_taoakan',  'birth': '259.1.1',  'death': '334.6.1',   'note': '陶侃：征西大将军、都督荆湘雍梁四州、荆州刺史，镇江陵'},
    'taga_biaodun':   {'name': 'taga_biaodun',  'birth': '270.1.1',  'death': '337.1.1',   'note': '卞敦：湘州刺史（苏峻乱中拥兵不赴）'},
    'taga_yinfeng':   {'name': 'taga_yinfeng',  'birth': '270.1.1',  'death': '340.1.1',   'note': '尹奉：宁州刺史（330代王坚；333降成汉）'},
    'taga_dengyue':   {'name': 'taga_dengyue',  'birth': '285.1.1',  'death': '345.1.1',   'note': '邓岳：西阳太守→督交广二州、广州刺史'},
    'taga_ruanfu':    {'name': 'taga_ruanfu',   'birth': '282.1.1',  'death': '330.1.1',   'note': '阮孚：广州刺史（327新授）'},
    'taga_zhanglian': {'name': 'taga_zhanglian', 'dynasty': 'taga_zhang', 'birth': '275.1.1', 'death': '329.1.1', 'note': '张璉：交州刺史（约太宁末在任；328据始兴反）'},
    'taga_murongwei': {'name': 'taga_murongwei', 'birth': '269.1.1',  'death': '333.5.1',  'note': '慕容廆：都督幽平二州东夷诸军事、平州牧、辽东郡公，镇棘城'},
    'taga_liuhu':     {'name': 'taga_liuhu',    'dynasty': 'taga_liu_tf', 'birth': '280.1.1', 'death': '341.1.1', 'note': '铁弗刘虎：居朔方肆卢川，附前赵（楼烦公）'},
    'taga_zhangjun':  {'name': 'taga_zhangjun', 'dynasty': 'taga_zhang', 'birth': '307.1.1', 'death': '346.1.1', 'note': '张骏：大都督、大将军、凉州牧、领护羌校尉、西平公，镇姑臧'},
    'taga_lishou':    {'name': 'taga_lishou',   'dynasty': 'taga_li', 'birth': '300.1.1',  'death': '343.1.1',  'note': '李寿：成汉大将军、西夷校尉，屯晋寿（梁州）；338弑主称帝'},
    'taga_shisheng':  {'name': 'taga_shisheng', 'birth': '285.1.1',  'death': '333.1.1',   'note': '石生：后赵司州刺史，屯洛阳'},
    'taga_duandiao':  {'name': 'taga_duandiao', 'birth': '290.1.1',  'death': '339.1.1',   'note': '段辽：辽西公（327自立），据令支'},
    'taga_tuobahena': {'name': 'taga_hena',     'birth': '285.1.1',  'death': '335.1.1',   'note': '拓跋纥那：代王（327.11为石虎所败徙大宁）'},
    'taga_weigai':    {'name': 'taga_weigai',   'birth': '275.1.1',  'death': '328.1.1',   'note': '魏该：平北将军、雍州刺史，咸和二年奔襄阳（兼辖南阳）'},

    # —— 339.1.1（咸康五年） holders_339.md ——
    'taga_yubing':    {'name': 'taga_yubing',   'birth': '296.1.1',  'death': '344.1.1',   'note': '庾冰：会稽内史（339.7征为中书监、扬州刺史）'},
    'taga_yuliang':   {'name': 'taga_yuliang',  'birth': '289.1.1',  'death': '340.1.1',   'note': '庾亮：征西将军、都督江荆豫益梁雍（交广）七州、领江豫荆三州刺史，镇武昌（340.1卒）'},
    'taga_wangyunzhi': {'name': 'taga_wangyunzhi', 'dynasty': 'taga_wang', 'birth': '303.1.1', 'death': '342.1.1', 'note': '王允之：宣城内史、监扬州江西四郡事，镇于湖'},
    'taga_huanxuan':  {'name': 'taga_huanxuan', 'birth': '290.1.1',  'death': '344.1.1',   'note': '桓宣：都督沔北前锋征讨军事、司州刺史，镇襄阳'},
    'taga_zhouzhou':  {'name': 'taga_zhouzhou', 'birth': '300.1.1',  'death': '366.1.1',   'note': '周抚：监巴东诸军事、益州刺史（遥领），镇巴东'},
    'taga_muronghao': {'name': 'taga_muronghao', 'birth': '297.1.1',  'death': '348.9.1',  'note': '慕容皝：燕王（337自称/341晋册）、幽州牧、领平州刺史，镇棘城'},

    # —— 347.1.1（永和三年） holders_347.md ——
    'taga_yinhao':    {'name': 'taga_yinhao',   'birth': '300.1.1',  'death': '356.1.1',   'note': '殷浩：扬州刺史（永和二年任；六年正月始加都督）'},
    'taga_xieshang':  {'name': 'taga_xieshang', 'birth': '308.1.1',  'death': '357.1.1',   'note': '谢尚：安西将军、豫州刺史（督扬州之六郡），侨历阳/马头'},
    'taga_huanwen':   {'name': 'taga_huanwen',  'birth': '312.1.1',  'death': '373.7.1',   'note': '桓温：安西将军、都督荆司雍益梁宁六州诸军事、荆州刺史，镇江陵（347.3灭成汉）'},
    'taga_liudan':    {'name': 'taga_liudan',   'birth': '320.1.1',  'death': '349.1.1',   'note': '刘惔：监沔中诸军事、领义成太守（永和三年十二月迁丹阳尹）'},
    'taga_chupou':    {'name': 'taga_chupou',   'birth': '303.1.1',  'death': '349.1.1',   'note': '褚裒：卫将军、都督徐兖青三州、徐兖二州刺史，镇京口'},
    'taga_zhufan':    {'name': 'taga_zhufan',   'birth': '300.1.1',  'death': '352.1.1',   'note': '朱蕃：交州刺史'},
    'taga_zhangzhonghua': {'name': 'taga_zhangzhonghua', 'dynasty': 'taga_zhang', 'birth': '327.1.1', 'death': '353.11.1', 'note': '张重华：使持节、大都督、凉州牧、西平公（永和二年十月晋授大将军督陇右关中）'},
    'taga_lishi':     {'name': 'taga_lishi',    'dynasty': 'taga_li', 'birth': '320.1.1',  'death': '361.1.1',  'note': '李势：成汉皇帝（343-347.3降晋）'},
    'taga_simaxun':   {'name': 'taga_simaxun',  'dynasty': 'taga_sima', 'birth': '310.1.1', 'death': '365.1.1', 'note': '司马勋：梁州刺史，戍西城（晋侨梁州）'},
    'taga_zhangmao':  {'name': 'taga_zhangmao', 'dynasty': 'taga_zhang', 'birth': '290.1.1', 'death': '352.1.1', 'note': '张茂：后赵雍州刺史（永和五年见载，或前此在任）'},
    # —— 361.1.1（升平五年） holders_361.md ——
    'taga_liuwuhuan': {'name': 'taga_liuwuhuan', 'dynasty': 'taga_liu_tf', 'birth': '300.1.1', 'death': '356.1.1', 'note': '铁弗刘务桓：继刘虎立，两属赵代，赵署平北将军、左贤王、丁零单于'},
    'taga_wangshu361': {'name': 'taga_wangshu', 'dynasty': 'taga_wang', 'birth': '306.1.1', 'death': '365.1.1', 'note': '王述：扬州刺史（兴宁二年五月迁尚书令）'},
    'taga_daishi':    {'name': 'taga_daishi',  'birth': '300.1.1',  'death': '365.1.1',   'note': '戴施：辅国将军、河南太守，戍洛阳（356-362）'},
    'taga_xitan':     {'name': 'taga_xitan',   'birth': '320.1.1',  'death': '361.2.1',   'note': '郗昙：都督徐兖青冀幽五州、徐兖二州刺史，镇下邳（升平五年正月卒）'},
    'taga_tenghan':   {'name': 'taga_tenghan', 'birth': '295.1.1',  'death': '361.12.1',  'note': '滕含：平南将军、广州刺史（升平五年卒）'},
    'taga_wenfangzhi': {'name': 'taga_wenfangzhi', 'birth': '310.1.1', 'death': '370.1.1',  'note': '温放之：交州刺史（讨参黎耽潦）'},
    'taga_wangbiaozhi': {'name': 'taga_wangbiaozhi', 'birth': '304.1.1', 'death': '378.1.1',  'note': '王彪之：会稽内史（361年在任可能性最大，无确证）'},
    'taga_murongyou': {'name': 'taga_murongyou', 'birth': '320.1.1',  'death': '362.7.1',   'note': '慕容友：前燕范阳王、征东将军冀州刺史，镇信都（362被刺杀）'},
    'taga_murongchen': {'name': 'taga_murongchen', 'birth': '315.1.1', 'death': '370.1.1',  'note': '慕容尘：前燕青州刺史，镇广固（361.4移许昌为桓豁所破）'},
    'taga_yuewan':    {'name': 'taga_yuewan',   'birth': '310.1.1',  'death': '366.1.1',   'note': '悦绾：前燕并州刺史（升平三年署以抚并州壁垒）'},
    'taga_lvhu':      {'name': 'taga_lvhu',     'birth': '310.1.1',  'death': '361.11.1',  'note': '吕护：前燕河内太守，镇野王（361.2降晋拜冀州刺史，十月复叛奔燕）'},
    'taga_fuliu':     {'name': 'taga_fuliu',    'birth': '320.1.1',  'death': '368.1.1',   'note': '苻柳：前秦并州牧，镇蒲阪（368反死）'},
    'taga_fushuang':  {'name': 'taga_fushuang', 'birth': '320.1.1',  'death': '367.1.1',   'note': '苻双：前秦赵公、都督雍河凉三州、雍州刺史，镇安定（367反死）'},
    'taga_liweichen': {'name': 'taga_liweichen', 'dynasty': 'taga_liu_tf', 'birth': '340.1.1', 'death': '391.1.1', 'note': '铁弗刘卫辰：359继立，361叛秦附代'},
    'taga_zhangxuanjing': {'name': 'taga_zhangxuanjing', 'dynasty': 'taga_zhang', 'birth': '350.1.1', 'death': '363.1.1', 'note': '张玄靓：前凉凉州牧（年十三即位，宋混专政；361.12晋授大都督督陇右）'},

    # —— 377.12.1（太元二年） holders_377.md ——
    'taga_xiean':     {'name': 'taga_xiean',    'birth': '320.1.1',  'death': '385.8.1',   'note': '谢安：中书监录尚书事、扬州刺史（375.5任）、都督扬豫徐兖青五州'},
    'taga_wangyun':   {'name': 'taga_wangyun',  'birth': '330.1.1',  'death': '391.1.1',   'note': '王蕴：徐州刺史（377.10），镇江口'},
    'taga_xiexuan':   {'name': 'taga_xiexuan',  'birth': '343.1.1',  'death': '388.1.1',   'note': '谢玄：兖州刺史、领广陵相、监江北诸军事（北府兵）'},
    'taga_huansi':    {'name': 'taga_huansi',   'birth': '335.1.1',  'death': '390.1.1',   'note': '桓嗣：建威将军、江州刺史（377.10）'},
    'taga_zhengyi':   {'name': 'taga_zhengyi',  'birth': '330.1.1',  'death': '378.1.1',   'note': '郑裔：南阳太守（378城陷被执）'},
    'taga_dailu':     {'name': 'taga_dailu',    'birth': '325.1.1',  'death': '390.1.1',   'note': '戴逯：沛郡太守，戍彭城'},
    'taga_fuluo':     {'name': 'taga_fuluo',    'birth': '340.1.1',  'death': '385.1.1',   'note': '苻洛：前秦行唐公、幽州刺史，镇和龙（380反）'},
    'taga_dengqiang': {'name': 'taga_dengqiang', 'birth': '310.1.1',  'death': '385.1.1',  'note': '邓羌：前秦并州刺史（376.12署，盖镇晋阳）'},
    'taga_liangxi':   {'name': 'taga_liangxi',  'birth': '320.1.1',  'death': '386.1.1',   'note': '梁熙：前秦凉州刺史（376.9灭前凉后署，镇姑臧）'},
    'taga_gouchi':    {'name': 'taga_gouchi',   'birth': '310.1.1',  'death': '383.1.1',   'note': '苟池：前秦秦州刺史'},
    'taga_yangan':    {'name': 'taga_yangan',   'birth': '315.1.1',  'death': '385.1.1',   'note': '杨安：前秦右大将军、益州牧，镇成都'},
    'taga_maodang':   {'name': 'taga_maodang',  'birth': '320.1.1',  'death': '383.1.1',   'note': '毛当：前秦镇西将军、梁州刺史，镇汉中'},
    'taga_yaochang':  {'name': 'taga_yaochang', 'birth': '330.1.1',  'death': '393.1.1',   'note': '姚苌：前秦宁州刺史（遥领，屯垫江；后建后秦）'},
    # —— 373.1.1（咸安二年） holders_373.md ——
    'taga_huanchong': {'name': 'taga_huanchong', 'birth': '328.1.1', 'death': '384.2.1',  'note': '桓冲：江州刺史（治寻阳；领西阳谯二郡太守）'},
    'taga_huanhuo':   {'name': 'taga_huanhuo',  'birth': '320.1.1',  'death': '377.7.1',   'note': '桓豁：征西将军、都督荆州（遥领益宁）、荆州刺史，治江陵'},
    'taga_xiyin':     {'name': 'taga_xiyin',    'birth': '313.1.1',  'death': '384.1.1',   'note': '郗愔：会稽内史（后加都督浙江东五郡军事）'},
    'taga_huanyi':    {'name': 'taga_huanyi',   'birth': '320.1.1',  'death': '391.1.1',   'note': '桓伊：建威将军、历阳太守，督豫州十二郡、扬州江西五郡诸军事'},
    'taga_maomuzhi':  {'name': 'taga_maomuzhi', 'birth': '310.1.1',  'death': '376.1.1',   'note': '毛穆之（毛虎生）：冠军将军、都督沔中，镇襄阳一带'},
    'taga_zhouzhongsun': {'name': 'taga_zhouzhongsun', 'birth': '315.1.1', 'death': '378.1.1', 'note': '周仲孙：假节、监益梁二州诸军事、益州刺史（373底失守免官）'},
    'taga_yangliang': {'name': 'taga_yangliang', 'birth': '310.1.1',  'death': '380.1.1',  'note': '杨亮：梁州刺史，镇汉中'},
    'taga_zhangtianxi': {'name': 'taga_zhangtianxi', 'dynasty': 'taga_zhang', 'birth': '346.1.1', 'death': '406.1.1', 'note': '张天锡：前凉凉州牧，都姑臧，两属晋秦（376降秦）'},
    'taga_huanxi':    {'name': 'taga_huanxi',   'birth': '340.1.1',  'death': '390.1.1',   'note': '桓熙：桓温世子，遥领豫州刺史（未莅镇）'},
    'taga_furong':    {'name': 'taga_furong',   'birth': '340.1.1',  'death': '383.11.1',  'note': '苻融：前秦阳平公、都督关东六州、冀州牧，镇邺（淝水战死）'},
    'taga_guoqing':   {'name': 'taga_guoqing',  'birth': '315.1.1',  'death': '378.1.1',   'note': '郭庆：前秦都督幽州诸军事、幽州刺史，镇蓟（兼统辽东）'},
    'taga_xvcheng':   {'name': 'taga_xvcheng',  'birth': '310.1.1',  'death': '380.1.1',   'note': '徐成：前秦并州刺史，盖镇晋阳（373底出剑门伐蜀）'},
    'taga_weizhong':  {'name': 'taga_weizhong', 'birth': '310.1.1',  'death': '380.1.1',   'note': '韦钟：前秦青州刺史（原魏郡太守）'},
    'taga_liangcheng': {'name': 'taga_liangcheng', 'birth': '320.1.1', 'death': '383.11.1', 'note': '梁成：前秦兖州刺史（洛涧战死）'},
    'taga_fupi':      {'name': 'taga_fupi',     'birth': '340.1.1',  'death': '386.1.1',   'note': '苻丕：前秦长乐公、雍州刺史，镇蒲阪（后冀州牧邺城）'},
    'taga_fuya':      {'name': 'taga_fuya',     'birth': '315.1.1',  'death': '380.1.1',   'note': '苻雅：前秦西县侯、秦州牧，治上邽'},
    'taga_wangjian':  {'name': 'taga_wangjian', 'birth': '310.1.1',  'death': '380.1.1',   'note': '王鉴：前秦豫州刺史（371.2署，盖镇洛阳）'},
    'taga_murongchong': {'name': 'taga_murongchong', 'birth': '359.1.1', 'death': '386.1.1', 'note': '慕容冲：前秦平阳太守（384叛秦建西燕）'},
}

# ---------------------------------------------------------------------------
# 各剧本日期 e/k 持有配置（305 全量走 OLD，不在此配置）
# ---------------------------------------------------------------------------
NONE = 'NONE'

HOLDERS = {
    # ------------------------------------------------------------------
    # 313.4.1 建兴元年（holders_313.md）
    # ------------------------------------------------------------------
    '313.4.1': {
        'e_taga_si':    {'holder': NONE, 'note': '司州都督阙；汉刘曜屯蒲坂'},
        'k_taga_henan': {'holder': 'taga_zhaogu'},      # 汉署赵固（荆州刺史领河南太守，镇洛阳）
        'k_taga_hedong': {'holder': NONE, 'note': '汉帝都平阳，晋无刺史'},
        'k_taga_henei': {'holder': 'taga_guomo'},       # 郭默（刘琨署河内太守，据怀）
        'k_taga_sanwei': {'holder': 'taga_shihu'},      # 石虎镇邺（勒署魏郡方面）
        'e_taga_ji':    {'holder': 'taga_shile'},       # 汉署石勒（都督冀幽并营四州、冀州牧）
        'k_taga_ji':    {'holder': 'taga_shile'},       # 石勒冀州牧镇襄国
        'k_taga_ding':  {'holder': NONE, 'note': '无考，勒浚拉锯'},
        'e_taga_yang':  {'holder': 'taga_simarui'},     # 司马睿（督扬江湘交广五州→大都督陕东）
        'k_taga_yang':  {'holder': 'taga_wangdun'},     # 王敦（扬州刺史，屯豫章）
        'k_taga_jiangxi': {'holder': NONE, 'note': '无统一刺史，属睿直辖诸郡'},
        'k_taga_kuaiji': {'holder': 'taga_zhugehui'},   # 诸葛恢（承制会稽太守，约313-314到任）
        'k_taga_jiang': {'holder': NONE, 'note': '江州刺史阙（华轶311被斩后）'},
        'e_taga_yu':    {'holder': NONE, 'note': '豫州都督阙；荀组行刺史事'},
        'k_taga_yu':    {'holder': 'taga_xunzu'},       # 荀组（行豫州刺史事，保开封）
        'k_taga_pei':   {'holder': 'taga_zhangping'},   # 张平（刘演署豫州刺史，据谯）
        'k_taga_yiyang': {'holder': NONE, 'note': '无考'},
        'e_taga_jing':  {'holder': NONE, 'note': '荆州都督阙（山简312.4卒）'},
        'k_taga_nanyang': {'holder': 'taga_xunsong'},   # 荀崧（监江北军事，襄城→宛）
        'k_taga_jing':  {'holder': 'taga_zhouyi'},      # 周顗（荆州刺史，313秋冬陶侃继）
        'k_taga_xiang': {'holder': NONE, 'note': '湘州阙任（杜弢乱中）'},
        'e_taga_jiao':  {'holder': NONE, 'note': '交州无都督'},
        'k_taga_guang': {'holder': 'taga_wangji'},      # 王机（312篡据广州）
        'k_taga_jiao':  {'holder': 'taga_gumi'},        # 顾秘（交州刺史）
        'e_taga_qing':  {'holder': NONE, 'note': '青州都督阙'},
        'k_taga_qing':  {'holder': 'taga_caoyi'},       # 汉署曹嶷（青州刺史，镇临淄）
        'k_taga_jiaodong': {'holder': 'taga_sujun'},    # 苏峻（长广掖县坞主）
        'e_taga_yan':   {'holder': NONE, 'note': '兖州都督阙'},
        'k_taga_puyang': {'holder': 'taga_liuyan'},     # 刘演（行兖州刺史，镇廪丘）
        'k_taga_gaoping': {'holder': 'taga_xijian'},    # 郗鉴（承制兖州刺史，镇邹山）
        'e_taga_you':   {'holder': 'taga_wangjun'},     # 王浚（大司马、大都督督幽冀）
        'k_taga_you':   {'holder': 'taga_wangjun'},     # 王浚（幽州牧，镇蓟）
        'k_taga_ping':  {'holder': 'taga_cuiwei'},      # 崔毖（平州刺史、东夷校尉）
        'e_taga_bing':  {'holder': NONE, 'note': '刘琨都督并州拜于314.2'},
        'k_taga_bing':  {'holder': 'taga_liukun'},      # 刘琨（并州刺史，镇晋阳/阳曲）
        'k_taga_shuofang': {'holder': 'taga_tuobayilu'},  # 拓跋猗卢（代公，据陉北）
        'e_taga_liang': {'holder': 'taga_zhanggui'},    # 张轨（都督陇右诸军事）
        'k_taga_yong':  {'holder': 'taga_quyun'},       # 麹允（领雍州刺史，主关中）
        'k_taga_liang': {'holder': 'taga_zhanggui'},    # 张轨（凉州刺史，镇姑臧）
        'k_taga_qin':   {'holder': 'taga_simabao'},     # 司马保（秦州刺史，镇上邽）
        'e_taga_yi':    {'holder': NONE, 'note': '益州都督阙'},
        'k_taga_yi':    {'holder': 'taga_lixiong'},     # 成汉李雄（帝，都成都）
        'k_taga_liang_yi': {'holder': 'taga_zhangguang'},  # 张光（梁州刺史，镇汉中）
        'k_taga_ning':  {'holder': 'taga_wangxun'},     # 王逊（南夷校尉、宁州刺史）
        'e_taga_xv':    {'holder': NONE, 'note': '无正授都督（裴盾311遇害后阙）'},
        'k_taga_xv':    {'holder': NONE, 'note': '徐州刺史阙任（祖逖逆用寻征）'},
        'k_taga_nanxv': {'holder': NONE, 'note': '无考；313年末司马绍镇广陵'},
    },

    # ------------------------------------------------------------------
    # 327.12.8 咸和二年（holders_327.md）
    # ------------------------------------------------------------------
    '327.12.8': {
        'e_taga_si':    {'holder': 'taga_shisheng'},    # 后赵石生（司州刺史，屯洛阳）
        'k_taga_henan': {'holder': NONE, 'note': '陷后赵，无考'},
        'k_taga_hedong': {'holder': NONE, 'note': '前赵北防，无考'},
        'k_taga_henei': {'holder': NONE, 'note': '陷后赵（李矩郭默南撤）'},
        'k_taga_sanwei': {'holder': NONE, 'note': '后赵邺畿，无考（世子弘镇邺）'},
        'e_taga_ji':    {'holder': NONE, 'note': '后赵腹地'},
        'k_taga_ji':    {'holder': NONE, 'note': '陷后赵'},
        'k_taga_ding':  {'holder': NONE, 'note': '后赵腹地'},
        'e_taga_yang':  {'holder': 'taga_wangdao'},     # 王导（都督诸军、领扬州刺史）
        'k_taga_yang':  {'holder': 'taga_wangdao'},     # 王导（司徒领扬州刺史）
        'k_taga_jiangxi': {'holder': 'taga_sujun'},     # 苏峻（历阳内史，11月反）
        'k_taga_kuaiji': {'holder': 'taga_wangshu'},    # 王舒（会稽内史，327.8出为外援）
        'k_taga_jiang': {'holder': 'taga_wenqiao'},     # 温峤（都督江州诸军事、江州刺史，镇江州）
        'e_taga_yu':    {'holder': NONE, 'note': '祖约求都督不获'},
        'k_taga_yu':    {'holder': 'taga_zuyue'},       # 祖约（镇西将军、豫州刺史，寿春）
        'k_taga_pei':   {'holder': 'taga_zuhuan'},      # 祖涣（沛内史）
        'k_taga_yiyang': {'holder': 'taga_dengyue'},    # 邓岳（西阳太守）
        'e_taga_jing':  {'holder': 'taga_taoakan'},     # 陶侃（征西大将军、都督荆湘雍梁四州）
        'k_taga_nanyang': {'holder': 'taga_weigai'},    # 魏该（平北将军、雍州刺史，奔襄阳兼辖南阳）
        'k_taga_jing':  {'holder': 'taga_taoakan'},     # 陶侃（荆州刺史，镇江陵）
        'k_taga_xiang': {'holder': 'taga_biaodun'},     # 卞敦（湘州刺史）
        'e_taga_jiao':  {'holder': NONE, 'note': '陶侃咸和四年始加督交广宁'},
        'k_taga_guang': {'holder': 'taga_ruanfu'},      # 阮孚（广州刺史，327新授）
        'k_taga_jiao':  {'holder': 'taga_zhanglian'},   # 张璉（交州刺史，约太宁末在任）
        'e_taga_xv':    {'holder': 'taga_xijian'},      # 郗鉴（车骑大将军、都督徐兖青三州）
        'k_taga_xv':    {'holder': 'taga_xijian'},      # 郗鉴（领徐州刺史，镇京口/广陵）
        'k_taga_nanxv': {'holder': 'taga_xijian'},      # 郗鉴（镇广陵，广陵临淮一带）
        'e_taga_qing':  {'holder': NONE, 'note': '青州实土陷后赵（刘徵镇广固）；郗鉴遥督从徐兖'},
        'k_taga_qing':  {'holder': NONE, 'note': '后赵刘徵青州刺史，非晋官不置'},
        'k_taga_jiaodong': {'holder': NONE, 'note': '陷后赵，无考'},
        'e_taga_yan':   {'holder': 'taga_xijian'},      # 郗鉴（兖州刺史，遥领侨兖）
        'k_taga_puyang': {'holder': NONE, 'note': '陷后赵'},
        'k_taga_gaoping': {'holder': NONE, 'note': '陷后赵'},
        'e_taga_you':   {'holder': 'taga_murongwei'},   # 慕容廆（都督幽平二州东夷诸军事）
        'k_taga_you':   {'holder': NONE, 'note': '河北实土陷后赵；段辽晋衔约咸和中，置信低'},
        'k_taga_ping':  {'holder': 'taga_murongwei'},   # 慕容廆（平州牧，镇棘城）
        'e_taga_bing':  {'holder': NONE, 'note': '晋无都督；代国据其北'},
        'k_taga_bing':  {'holder': NONE, 'note': '陷后赵'},
        'k_taga_shuofang': {'holder': 'taga_liuhu'},    # 铁弗刘虎（附前赵，居朔方）
        'e_taga_liang': {'holder': 'taga_zhangjun'},    # 张骏（去前赵官号复称晋大将军凉州牧）
        'k_taga_yong':  {'holder': NONE, 'note': '前赵都长安，无考'},
        'k_taga_liang': {'holder': 'taga_zhangjun'},    # 张骏（凉州牧，镇姑臧）
        'k_taga_qin':   {'holder': NONE, 'note': '前赵刘胤屯狄道，无考'},
        'e_taga_yi':    {'holder': NONE, 'note': '晋无都督'},
        'k_taga_yi':    {'holder': 'taga_lixiong'},     # 成汉李雄（益州牧→帝）
        'k_taga_liang_yi': {'holder': 'taga_lishou'},   # 成汉李寿（大将军西夷校尉，屯晋寿）
        'k_taga_ning':  {'holder': 'taga_yinfeng'},     # 尹奉（宁州刺史）
    },

    # ------------------------------------------------------------------
    # 339.1.1 咸康五年（holders_339.md）
    # ------------------------------------------------------------------
    '339.1.1': {
        'e_taga_si':    {'holder': 'taga_huanxuan'},    # 桓宣（晋侨司州刺史，镇襄阳）
        'k_taga_henan': {'holder': NONE, 'note': '后赵洛州境，无考'},
        'k_taga_hedong': {'holder': NONE, 'note': '后赵境，无考'},
        'k_taga_henei': {'holder': NONE, 'note': '后赵境，无考'},
        'k_taga_sanwei': {'holder': NONE, 'note': '后赵邺畿（司隶校尉石韬），无考'},
        'e_taga_ji':    {'holder': NONE, 'note': '后赵腹地'},
        'k_taga_ji':    {'holder': NONE, 'note': '后赵腹地'},
        'k_taga_ding':  {'holder': NONE, 'note': '后赵腹地'},
        'e_taga_yang':  {'holder': 'taga_wangdao'},     # 王导（丞相领扬州刺史，339.7薨）
        'k_taga_yang':  {'holder': 'taga_wangdao'},     # 王导（领扬州刺史）
        'k_taga_jiangxi': {'holder': 'taga_wangyunzhi'},  # 王允之（宣城内史、监扬州江西四郡事，镇于湖）
        'k_taga_kuaiji': {'holder': 'taga_yubing'},     # 庾冰（会稽内史，339.7征为中书监扬州刺史）
        'k_taga_jiang': {'holder': 'taga_yuliang'},     # 庾亮（领江州，镇武昌）
        'e_taga_yu':    {'holder': 'taga_yuliang'},     # 庾亮（都督区兼统豫州）
        'k_taga_yu':    {'holder': 'taga_yuliang'},     # 庾亮（领豫州刺史；339春解授毛宝）
        'k_taga_pei':   {'holder': NONE, 'note': '无考'},
        'k_taga_yiyang': {'holder': NONE, 'note': '无考（西阳太守樊峻戍邾城）'},
        'e_taga_jing':  {'holder': 'taga_yuliang'},     # 庾亮（都督江荆豫益梁雍七州）
        'k_taga_nanyang': {'holder': 'taga_huanxuan'},  # 桓宣（司州刺史镇襄阳，兼辖襄阳新野南乡）
        'k_taga_jing':  {'holder': 'taga_yuliang'},     # 庾亮（领荆州刺史）
        'k_taga_xiang': {'holder': NONE, 'note': '湘州329年省并荆州'},
        'e_taga_jiao':  {'holder': 'taga_dengyue'},     # 邓岳（督交广二州+宁州军事）
        'k_taga_guang': {'holder': 'taga_dengyue'},     # 邓岳（广州刺史）
        'k_taga_jiao':  {'holder': NONE, 'note': '无考（阮放后至349无刺史名）'},
        'e_taga_xv':    {'holder': 'taga_xijian'},      # 郗鉴（太尉都督徐兖青，八九月间薨）
        'k_taga_xv':    {'holder': 'taga_xijian'},      # 郗鉴（领徐州刺史，镇京口）
        'k_taga_nanxv': {'holder': 'taga_xijian'},      # 郗鉴（徐兖都督府辖广陵一带）
        'e_taga_qing':  {'holder': 'taga_xijian'},      # 郗鉴（都督徐兖青三州，遥领）
        'k_taga_qing':  {'holder': NONE, 'note': '实土陷后赵，无考'},
        'k_taga_jiaodong': {'holder': NONE, 'note': '后赵青州东境，无考'},
        'e_taga_yan':   {'holder': 'taga_xijian'},      # 郗鉴（兖州刺史，侨置名义）
        'k_taga_puyang': {'holder': NONE, 'note': '实土陷后赵；侨郡太守无考'},
        'k_taga_gaoping': {'holder': NONE, 'note': '实土陷后赵'},
        'e_taga_you':   {'holder': 'taga_muronghao'},   # 慕容皝（晋授幽州牧，名义）
        'k_taga_you':   {'holder': 'taga_muronghao'},   # 慕容皝（幽州牧，名义；实土西部在后赵）
        'k_taga_ping':  {'holder': 'taga_muronghao'},   # 慕容皝（领平州刺史，镇棘城）
        'e_taga_bing':  {'holder': NONE, 'note': '后赵境；代国据其北'},
        'k_taga_bing':  {'holder': NONE, 'note': '后赵境，无考'},
        'k_taga_shuofang': {'holder': 'taga_liuhu'},    # 铁弗刘虎（居朔方，341卒）
        'e_taga_liang': {'holder': 'taga_zhangjun'},    # 张骏（晋授大将军、都督陕西雍秦凉州诸军事）
        'k_taga_yong':  {'holder': NONE, 'note': '后赵长安，无考'},
        'k_taga_liang': {'holder': 'taga_zhangjun'},    # 张骏（凉州牧，境内称凉王）
        'k_taga_qin':   {'holder': NONE, 'note': '后赵境，无考'},
        'e_taga_yi':    {'holder': 'taga_zhouzhou'},    # 周抚（监巴东诸军事、益州刺史，遥领）
        'k_taga_yi':    {'holder': NONE, 'note': '实土在成汉李寿'},
        'k_taga_liang_yi': {'holder': NONE, 'note': '成汉任调梁州刺史；晋无考'},
        'k_taga_ning':  {'holder': NONE, 'note': '333年尹奉降成汉，实土全陷'},
    },

    # ------------------------------------------------------------------
    # 347.1.1 永和三年（holders_347.md）
    # ------------------------------------------------------------------
    '347.1.1': {
        'e_taga_si':    {'holder': NONE, 'note': '桓宣卒后阙；河洛全属后赵'},
        'k_taga_henan': {'holder': NONE, 'note': '后赵洛州，刺史无考'},
        'k_taga_hedong': {'holder': NONE, 'note': '后赵境，无考'},
        'k_taga_henei': {'holder': NONE, 'note': '后赵腹地，无考'},
        'k_taga_sanwei': {'holder': NONE, 'note': '后赵邺畿，无考'},
        'e_taga_ji':    {'holder': NONE, 'note': '全属后赵'},
        'k_taga_ji':    {'holder': NONE, 'note': '后赵，刺史无考'},
        'k_taga_ding':  {'holder': NONE, 'note': '后赵，无考'},
        'e_taga_yang':  {'holder': NONE, 'note': '都督阙（殷浩永和六年正月始加都督）'},
        'k_taga_yang':  {'holder': 'taga_yinhao'},      # 殷浩（扬州刺史，秉建康朝政）
        'k_taga_jiangxi': {'holder': 'taga_xieshang'},  # 谢尚（以督扬州之六郡诸军事兼统）
        'k_taga_kuaiji': {'holder': NONE, 'note': '会稽内史无考（王述约永和六七年始任）'},
        'k_taga_jiang': {'holder': NONE, 'note': '庾冰卒后至桓云间缺载，无考'},
        'e_taga_yu':    {'holder': 'taga_xieshang'},    # 谢尚（豫州都督区主官，侨历阳/马头）
        'k_taga_yu':    {'holder': 'taga_xieshang'},    # 谢尚（豫州刺史）
        'k_taga_pei':   {'holder': NONE, 'note': '侨沛无考，实土属赵'},
        'k_taga_yiyang': {'holder': NONE, 'note': '无考（西阳太守曹据后阙载）'},
        'e_taga_jing':  {'holder': 'taga_huanwen'},     # 桓温（都督荆司雍益梁宁六州诸军事）
        'k_taga_nanyang': {'holder': 'taga_liudan'},    # 刘惔（监沔中诸军事、领义成太守）
        'k_taga_jing':  {'holder': 'taga_huanwen'},     # 桓温（荆州刺史，镇江陵，大军伐蜀峡中）
        'k_taga_xiang': {'holder': NONE, 'note': '湘州不存（咸和三年省）'},
        'e_taga_jiao':  {'holder': 'taga_dengyue'},     # 邓岳（督交广二州军事，卒年无考）
        'k_taga_guang': {'holder': 'taga_dengyue'},     # 邓岳（广州刺史，或已由弟逸继）
        'k_taga_jiao':  {'holder': 'taga_zhufan'},      # 朱蕃（交州刺史）
        'e_taga_xv':    {'holder': 'taga_chupou'},      # 褚裒（都督徐兖青三州）
        'k_taga_xv':    {'holder': 'taga_chupou'},      # 褚裒（徐州刺史，镇京口）
        'k_taga_nanxv': {'holder': NONE, 'note': '广陵属徐州都督辖区，太守无考'},
        'e_taga_qing':  {'holder': 'taga_chupou'},      # 褚裒（都督徐兖青，名义）
        'k_taga_qing':  {'holder': NONE, 'note': '实土陷后赵，无考'},
        'k_taga_jiaodong': {'holder': NONE, 'note': '陷，守令无考'},
        'e_taga_yan':   {'holder': 'taga_chupou'},      # 褚裒（徐兖二州刺史，侨兖同授）
        'k_taga_puyang': {'holder': NONE, 'note': '侨郡太守无考'},
        'k_taga_gaoping': {'holder': NONE, 'note': '陷后赵，无考'},
        'e_taga_you':   {'holder': 'taga_muronghao'},   # 慕容皝（晋名义幽州牧，348.9卒）
        'k_taga_you':   {'holder': NONE, 'note': '实土后赵（征东邓恒屯乐安），刺史无考'},
        'k_taga_ping':  {'holder': 'taga_muronghao'},   # 慕容皝（领平州刺史，实控辽东昌黎）
        'e_taga_bing':  {'holder': NONE, 'note': '后赵境；代国据其北'},
        'k_taga_bing':  {'holder': NONE, 'note': '后赵，刺史无证（张平永和六年始见）'},
        'k_taga_shuofang': {'holder': 'taga_liuwuhuan'},  # 铁弗刘务桓（两属赵代）
        'e_taga_liang': {'holder': 'taga_zhangzhonghua'},  # 张重华（自署大都督遥督陇右关中，十月晋授）
        'k_taga_yong':  {'holder': 'taga_zhangmao'},    # 张茂（后赵雍州刺史，乐平公石苞镇长安）
        'k_taga_liang': {'holder': 'taga_zhangzhonghua'},  # 张重华（凉州牧、假凉王，镇姑臧）
        'k_taga_qin':   {'holder': NONE, 'note': '后赵秦州刺史无考（麻秋等伐凉出秦陇）'},
        'e_taga_yi':    {'holder': 'taga_huanwen'},     # 桓温（都督益梁宁，兼摄）
        'k_taga_yi':    {'holder': 'taga_lishi'},       # 成汉李势（汉主，都成都；3.17降晋）
        'k_taga_liang_yi': {'holder': 'taga_simaxun'},  # 司马勋（晋侨梁州刺史，戍西城）
        'k_taga_ning':  {'holder': NONE, 'note': '成汉实土，末任可考者霍彪已执'},
    },

    # ------------------------------------------------------------------
    # 361.1.1 升平五年（holders_361.md）
    # ------------------------------------------------------------------
    '361.1.1': {
        'e_taga_si':    {'holder': NONE, 'note': '都督/刺史无考（谢尚王胡之除而不行）'},
        'k_taga_henan': {'holder': 'taga_daishi'},      # 戴施（河南太守，戍洛阳356-362）
        'k_taga_hedong': {'holder': 'taga_fuliu'},      # 苻柳（前秦并州牧，镇蒲阪=河东治）
        'k_taga_henei': {'holder': 'taga_lvhu'},        # 吕护（前燕河内太守，镇野王）
        'k_taga_sanwei': {'holder': NONE, 'note': '前燕邺畿，太守无考'},
        'e_taga_ji':    {'holder': NONE, 'note': '晋虚名（郗昙都督五州）；实土前燕'},
        'k_taga_ji':    {'holder': 'taga_murongyou'},   # 慕容友（前燕范阳王、冀州刺史，镇信都）
        'k_taga_ding':  {'holder': NONE, 'note': '前燕无此州建置'},
        'k_taga_xiang': {'holder': NONE, 'note': '湘州已省'},
        'e_taga_yang':  {'holder': NONE, 'note': '扬州都督号阙（殷浩废后）'},
        'k_taga_yang':  {'holder': 'taga_wangshu361'},  # 王述（扬州刺史，治建康）
        'k_taga_jiangxi': {'holder': NONE, 'note': '淮南庐江历阳郡守无考'},
        'k_taga_kuaiji': {'holder': 'taga_wangbiaozhi'},  # 王彪之（会稽内史，可能性最大无确证）
        'k_taga_jiang': {'holder': NONE, 'note': '桓云卒（360）至桓冲（363）间无考'},
        'e_taga_yu':    {'holder': NONE, 'note': '阙员（谢万359废后）'},
        'k_taga_yu':    {'holder': NONE, 'note': '阙员（袁真362始复置）'},
        'k_taga_pei':   {'holder': NONE, 'note': '淮北陷燕，侨郡太守无考'},
        'k_taga_yiyang': {'holder': NONE, 'note': '无考'},
        'e_taga_jing':  {'holder': 'taga_huanwen'},     # 桓温（征西大将军都督荆司雍益梁宁，361镇宛）
        'k_taga_nanyang': {'holder': 'taga_huanwen'},   # 桓温（亲驻宛）
        'k_taga_jing':  {'holder': 'taga_huanwen'},     # 桓温（荆州刺史，移驻沔北）
        'e_taga_jiao':  {'holder': NONE, 'note': '邓岳卒后无督交广可考者'},
        'k_taga_guang': {'holder': 'taga_tenghan'},     # 滕含（平南将军、广州刺史）
        'k_taga_jiao':  {'holder': 'taga_wenfangzhi'},  # 温放之（交州刺史）
        'e_taga_xv':    {'holder': 'taga_xitan'},       # 郗昙（都督徐兖青冀幽五州，正月卒）
        'k_taga_xv':    {'holder': 'taga_xitan'},       # 郗昙（徐州刺史，镇下邳）
        'k_taga_nanxv': {'holder': NONE, 'note': '广陵属徐州都督辖区，太守无考'},
        'e_taga_qing':  {'holder': NONE, 'note': '晋无实土；郗昙虚名都督'},
        'k_taga_qing':  {'holder': 'taga_murongchen'},  # 慕容尘（前燕青州刺史，镇广固）
        'k_taga_jiaodong': {'holder': NONE, 'note': '前燕境，守令无考'},
        'e_taga_yan':   {'holder': 'taga_xitan'},       # 郗昙（徐兖二州刺史兼督兖）
        'k_taga_puyang': {'holder': NONE, 'note': '燕晋拉锯，侨太守无考'},
        'k_taga_gaoping': {'holder': NONE, 'note': '高平郡晋有而太守无考'},
        'e_taga_you':   {'holder': NONE, 'note': '晋虚名；实土前燕'},
        'k_taga_you':   {'holder': NONE, 'note': '前燕乙逸后无考，蓟留戍'},
        'k_taga_ping':  {'holder': NONE, 'note': '前燕龙城留官，刺史无考'},
        'e_taga_bing':  {'holder': NONE, 'note': '晋虚名；实土分属前燕前秦'},
        'k_taga_bing':  {'holder': 'taga_yuewan'},      # 悦绾（前燕并州刺史，置信中低）
        'k_taga_shuofang': {'holder': 'taga_liweichen'},  # 铁弗刘卫辰（361叛秦附代）
        'e_taga_liang': {'holder': 'taga_zhangxuanjing'},  # 张玄靓（名义凉州牧；361.12晋授大都督）
        'k_taga_yong':  {'holder': 'taga_fushuang'},    # 苻双（前秦赵公、雍州刺史，镇安定）
        'k_taga_liang': {'holder': 'taga_zhangxuanjing'},  # 张玄靓（凉州牧，宋混专政）
        'k_taga_qin':   {'holder': NONE, 'note': '前秦境，无考'},
        'e_taga_yi':    {'holder': 'taga_zhouzhou'},    # 周抚（镇成都，在蜀三十余年）
        'k_taga_yi':    {'holder': 'taga_zhouzhou'},    # 周抚（益州刺史，镇成都）
        'k_taga_liang_yi': {'holder': 'taga_simaxun'},  # 司马勋（梁州刺史，镇汉中）
        'k_taga_ning':  {'holder': NONE, 'note': '刺史无考'},
    },

    # ------------------------------------------------------------------
    # 373.1.1 咸安二年（holders_373.md）
    # ------------------------------------------------------------------
    '373.1.1': {
        'e_taga_si':    {'holder': NONE, 'note': '河洛属前秦（370王猛取洛阳）'},
        'k_taga_henan': {'holder': 'taga_wangjian'},    # 王鉴（前秦豫州刺史，盖镇洛阳）
        'k_taga_hedong': {'holder': 'taga_fupi'},       # 苻丕（前秦雍州刺史镇蒲阪，兼统河东；平阳太守慕容冲）
        'k_taga_henei': {'holder': NONE, 'note': '前秦腹地，郡守无考'},
        'k_taga_sanwei': {'holder': NONE, 'note': '韦钟迁青州后继任无考'},
        'e_taga_ji':    {'holder': 'taga_furong'},      # 苻融（都督关东六州、冀州牧，镇邺）
        'k_taga_ji':    {'holder': 'taga_furong'},      # 苻融（冀州牧）
        'k_taga_ding':  {'holder': NONE, 'note': '前秦无此州建置'},
        'k_taga_xiang': {'holder': NONE, 'note': '湘州已省'},
        'e_taga_yang':  {'holder': 'taga_huanwen'},     # 桓温（扬州牧遥领，镇姑孰）
        'k_taga_yang':  {'holder': 'taga_huanwen'},     # 桓温（扬州牧）
        'k_taga_jiangxi': {'holder': 'taga_huanyi'},    # 桓伊（历阳太守，督豫州十二郡、扬州江西五郡）
        'k_taga_kuaiji': {'holder': 'taga_xiyin'},      # 郗愔（会稽内史）
        'k_taga_jiang': {'holder': 'taga_huanchong'},   # 桓冲（江州刺史，治寻阳）
        'e_taga_yu':    {'holder': NONE, 'note': '袁真370死后豫州都督号绝'},
        'k_taga_yu':    {'holder': 'taga_huanxi'},      # 桓熙（温世子遥领，未莅镇）
        'k_taga_pei':   {'holder': NONE, 'note': '侨郡太守无载'},
        'k_taga_yiyang': {'holder': NONE, 'note': '西阳在桓冲监管内，郡守无载'},
        'e_taga_jing':  {'holder': 'taga_huanhuo'},     # 桓豁（都督荆州，遥领益宁）
        'k_taga_nanyang': {'holder': 'taga_maomuzhi'},  # 毛穆之（冠军将军、都督沔中）
        'k_taga_jing':  {'holder': 'taga_huanhuo'},     # 桓豁（荆州刺史，治江陵）
        'e_taga_jiao':  {'holder': NONE, 'note': '交广都督号阙（宁康元年七月桓豁始进督）'},
        'k_taga_guang': {'holder': NONE, 'note': '庾蕴371.11死后无载'},
        'k_taga_jiao':  {'holder': NONE, 'note': '370-373间交州刺史无载'},
        'e_taga_xv':    {'holder': 'taga_huanwen'},     # 桓温（徐兖二州刺史，姑孰遥领）
        'k_taga_xv':    {'holder': 'taga_huanwen'},     # 桓温（徐州刺史遥领）
        'k_taga_nanxv': {'holder': NONE, 'note': '广陵属徐兖防区，太守无考'},
        'e_taga_qing':  {'holder': NONE, 'note': '前秦青州刺史韦钟当方面，无都督号'},
        'k_taga_qing':  {'holder': 'taga_weizhong'},    # 韦钟（前秦青州刺史，371.2署）
        'k_taga_jiaodong': {'holder': NONE, 'note': '前秦境，郡守无考'},
        'e_taga_yan':   {'holder': NONE, 'note': '晋侧桓温自领徐兖兼统；实土前秦'},
        'k_taga_puyang': {'holder': NONE, 'note': '淮北前燕→前秦，侨太守无考'},
        'k_taga_gaoping': {'holder': 'taga_liangcheng'},  # 梁成（前秦兖州刺史，371.2署）
        'e_taga_you':   {'holder': 'taga_guoqing'},     # 郭庆（都督幽州诸军事，镇蓟）
        'k_taga_you':   {'holder': 'taga_guoqing'},     # 郭庆（幽州刺史）
        'k_taga_ping':  {'holder': 'taga_guoqing'},     # 郭庆（兼统辽东；平州380年始复置）
        'e_taga_bing':  {'holder': NONE, 'note': '前秦无都督号，徐成当方面'},
        'k_taga_bing':  {'holder': 'taga_xvcheng'},     # 徐成（前秦并州刺史，盖镇晋阳，置信中低）
        'k_taga_shuofang': {'holder': 'taga_liweichen'},  # 铁弗刘卫辰（秦署夏阳公，附秦）
        'e_taga_liang': {'holder': 'taga_zhangtianxi'},  # 张天锡（晋秦两署凉州牧）
        'k_taga_yong':  {'holder': 'taga_fupi'},        # 苻丕（雍州刺史，治蒲阪；长安为司隶校尉王猛部）
        'k_taga_liang': {'holder': 'taga_zhangtianxi'},  # 张天锡（凉州牧，镇姑臧）
        'k_taga_qin':   {'holder': 'taga_fuya'},        # 苻雅（前秦秦州牧，治上邽）
        'e_taga_yi':    {'holder': 'taga_zhouzhongsun'},  # 周仲孙（假节监益梁二州诸军事）
        'k_taga_yi':    {'holder': 'taga_zhouzhongsun'},  # 周仲孙（益州刺史；373底秦入蜀后奔南中）
        'k_taga_liang_yi': {'holder': 'taga_yangliang'},  # 杨亮（梁州刺史，镇汉中）
        'k_taga_ning':  {'holder': NONE, 'note': '周仲孙迁益后无载'},
    },
'377.12.1': {
        'e_taga_yang':  {'holder': 'taga_xiean'},       # 谢安（都督扬豫徐兖青五州）
        'k_taga_yang':  {'holder': 'taga_xiean'},       # 谢安（领扬州刺史）
        'k_taga_jiangxi': {'holder': NONE, 'note': '无州级建置（江西五郡隶桓伊督区；淮南太守刘波）'},
        'k_taga_kuaiji': {'holder': 'taga_xiyin'},      # 郗愔（镇军大将军、都督浙江东五郡、会稽内史）
        'k_taga_jiang': {'holder': 'taga_huansi'},      # 桓嗣（建威将军、江州刺史，377.10）
        'e_taga_yu':    {'holder': 'taga_huanyi'},      # 桓伊（自督豫州；377.7起统于谢安）
        'k_taga_yu':    {'holder': 'taga_huanyi'},      # 桓伊（豫州刺史，至384转江州）
        'k_taga_pei':   {'holder': 'taga_dailu'},       # 戴逯（沛郡太守，戍彭城）
        'k_taga_yiyang': {'holder': NONE, 'note': '盖属晋，守令无考'},
        'e_taga_jing':  {'holder': 'taga_huanchong'},   # 桓冲（377.10.11都督荆江十州?七州起）
        'k_taga_nanyang': {'holder': 'taga_zhengyi'},   # 郑裔（南阳太守，378城陷）
        'k_taga_jing':  {'holder': 'taga_huanchong'},   # 桓冲（桓豁377.7/8卒后领荆州）
        'e_taga_jiao':  {'holder': 'taga_huanchong'},   # 桓冲（都督含交广）
        'k_taga_guang': {'holder': NONE, 'note': '庾蕴后至377无考'},
        'k_taga_jiao':  {'holder': NONE, 'note': '无考（380李逊之乱前阙载）'},
        'e_taga_xv':    {'holder': 'taga_wangyun'},     # 王蕴（徐州刺史，377.10）
        'k_taga_xv':    {'holder': 'taga_wangyun'},     # 王蕴（镇江口）
        'k_taga_nanxv': {'holder': NONE, 'note': '南徐州时未置；广陵为兖州治'},
        'e_taga_qing':  {'holder': NONE, 'note': '谢安都督名单带青为空衔'},
        'k_taga_qing':  {'holder': NONE, 'note': '入秦，无考'},
        'k_taga_jiaodong': {'holder': NONE, 'note': '入秦，郡守无考'},
        'e_taga_yan':   {'holder': 'taga_xiexuan'},     # 谢玄（兖州刺史、监江北诸军事）
        'k_taga_puyang': {'holder': NONE, 'note': '侨置无考'},
        'k_taga_gaoping': {'holder': NONE, 'note': '盖属晋而太守无考'},
        'e_taga_you':   {'holder': NONE, 'note': '晋无实土'},
        'k_taga_you':   {'holder': 'taga_fuluo'},       # 苻洛（前秦幽州刺史，镇和龙）
        'k_taga_ping':  {'holder': NONE, 'note': '平州时未置；辽东属秦幽州'},
        'e_taga_bing':  {'holder': NONE, 'note': '前秦邓羌当方面，无都督号'},
        'k_taga_bing':  {'holder': 'taga_dengqiang'},   # 邓羌（前秦并州刺史，盖镇晋阳）
        'k_taga_shuofang': {'holder': 'taga_liweichen'},  # 铁弗刘卫辰（秦署西单于，屯代来城）
        'e_taga_liang': {'holder': NONE, 'note': '前凉376.9已灭'},
        'k_taga_yong':  {'holder': 'taga_fupi'},        # 苻丕（前秦雍州刺史，治蒲阪，至380）
        'k_taga_liang': {'holder': 'taga_liangxi'},     # 梁熙（前秦凉州刺史，镇姑臧）
        'k_taga_qin':   {'holder': 'taga_gouchi'},      # 苟池（前秦秦州刺史）
        'e_taga_ji':    {'holder': 'taga_furong'},      # 苻融（冀州牧，镇邺）
        'k_taga_ji':    {'holder': 'taga_furong'},      # 苻融（冀州牧）
        'k_taga_ding':  {'holder': NONE, 'note': '前秦无定州建置'},
        'k_taga_xiang': {'holder': NONE, 'note': '湘州已省'},
        'e_taga_si':    {'holder': NONE, 'note': '前秦境'},
        'k_taga_henan': {'holder': NONE, 'note': '前秦境，郡守无考（378苻重镇洛阳）'},
        'k_taga_hedong': {'holder': 'taga_fupi'},       # 苻丕（雍州治蒲阪兼统河东）
        'k_taga_henei': {'holder': NONE, 'note': '前秦境，郡守无考'},
        'k_taga_sanwei': {'holder': 'taga_furong'},     # 苻融（冀州牧镇邺兼统三魏）
        'e_taga_yi':    {'holder': NONE, 'note': '杨安益州牧当方面，无都督号'},
        'k_taga_yi':    {'holder': 'taga_yangan'},      # 杨安（前秦益州牧，镇成都）
        'k_taga_liang_yi': {'holder': 'taga_maodang'},  # 毛当（前秦梁州刺史，镇汉中）
        'k_taga_ning':  {'holder': 'taga_yaochang'},    # 姚苌（前秦宁州刺史遥领，屯垫江）
    },
}

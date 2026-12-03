/* TAGA 区划编辑器 — 字段定义、作用域、词句库、预设
 * 纯静态（file:// 可直接打开），不依赖任何外部资源。
 */
(function () {
  'use strict';

  var S = {};

  S.APP_VERSION = '1.0.0';
  S.PROJECT_FORMAT = 'taga-district-editor';
  S.PROJECT_VERSION = 1;

  S.districtTypes = [
    {
      key: 'regular',
      label: '常规区划 regular',
      slot: '占 1 个常规区划槽',
      hint: '写出 type 或省略（默认 regular）。农业/市集/工官/城墙/军营/宫殿等。'
    },
    {
      key: 'holding',
      label: '领地治所 holding',
      slot: 'holding 固定主区划，不占常规槽',
      hint: '城堡/城市/神庙等 holding 的固定主区划，主建筑 01–04 即 holding 等级。'
    },
    {
      key: 'resource',
      label: '资源区划 resource',
      slot: '占 1 个常规区划槽',
      hint: '按潜力商品过滤子建筑，通常需要 county_potential_trade_goods 支撑。'
    },
    {
      key: 'special',
      label: '特殊区划 special',
      slot: '特殊槽，不占常规槽',
      hint: '矿点、传说、特殊地标。必须用 is_enabled 限定出现范围。'
    },
    {
      key: 'duchy_capital',
      label: '公国都城区划 duchy_capital',
      slot: '共用公国 4 个 duchy_capital 槽',
      hint: '治所/镇所等，门槛通常写 can_have_duchy_capital_building_trigger = yes。'
    },
    {
      key: 'great_district',
      label: '大区划 great_district',
      slot: '大区划槽',
      hint: '大型工程类区划，可被摧毁与重建（can_rebuild / rebuild_cost）。'
    },
    {
      key: 'trade_post',
      label: '贸易站 trade_post',
      slot: '贸易站槽',
      hint: '贸易站专用区划。'
    },
    {
      key: 'entrepot',
      label: '转口港 entrepot',
      slot: '转口港槽',
      hint: '转口贸易专用区划。'
    }
  ];

  S.colors = [
    'district_economy',
    'district_military',
    'district_religious',
    'district_urban',
    'district_rural',
    'district_capital',
    'district_control',
    'district_resource_alcohol',
    'district_resource_comforts',
    'district_resource_cereals',
    'district_resource_meat',
    'district_resource_beasts_of_burden',
    'district_resource_salt',
    'district_resource_clothes',
    'district_resource_fabrics',
    'district_resource_dyes',
    'district_resource_stone',
    'district_resource_carpentry_supplies',
    'district_resource_luxury_items',
    'district_resource_jewelry_materials',
    'district_resource_medicaments',
    'district_resource_incense',
    'district_resource_luxury_consumption',
    'district_legendary'
  ];

  S.holdingTypes = [
    'castle_holding',
    'city_holding',
    'church_holding',
    'tribal_holding',
    'temple_citadel_holding',
    'nomad_holding',
    'herder_holding'
  ];

  // 修正作用域：gate 为该作用域额外接受的限定字段，顺序即输出顺序。
  S.modifierScopes = [
    { key: 'province_modifier', label: '本省 province_modifier', gates: [], hint: '只作用于本男爵领。' },
    {
      key: 'province_terrain_modifier',
      label: '本省·地形/临水 province_terrain_modifier',
      gates: ['terrain', 'is_coastal', 'is_riverside', 'parameter', 'not_parameter'],
      hint: '按地形、临海、临河或文化参数决定是否生效。'
    },
    { key: 'province_culture_modifier', label: '本省·文化参数 province_culture_modifier', gates: ['parameter', 'not_parameter'] },
    { key: 'province_government_modifier', label: '本省·政体参数 province_government_modifier', gates: ['parameter', 'not_parameter'] },
    { key: 'province_rite_modifier', label: '本省·礼仪参数 province_rite_modifier', gates: ['parameter', 'not_parameter'] },
    { key: 'province_dynasty_modifier', label: '本省·王朝天赋 province_dynasty_modifier', gates: ['county_holder_dynasty_perk'] },
    { key: 'province_situation_modifier', label: '本省·局势参数 province_situation_modifier', gates: ['parameter', 'not_parameter'] },
    { key: 'province_potential_trade_good_modifier', label: '本省·潜力商品 province_potential_trade_good_modifier', gates: ['trade_good'] },

    { key: 'county_modifier', label: '全县 county_modifier', gates: [], hint: '县内每个男爵领都会叠加同一修正。' },
    { key: 'county_culture_modifier', label: '全县·文化参数 county_culture_modifier', gates: ['parameter', 'not_parameter'] },
    { key: 'county_rite_modifier', label: '全县·礼仪参数 county_rite_modifier', gates: ['parameter', 'not_parameter'] },
    { key: 'county_dynasty_modifier', label: '全县·王朝天赋 county_dynasty_modifier', gates: ['county_holder_dynasty_perk'] },
    { key: 'county_situation_modifier', label: '全县·局势参数 county_situation_modifier', gates: ['parameter', 'not_parameter'] },
    { key: 'county_holding_modifier', label: '全县·按 holding county_holding_modifier', gates: ['holding'] },
    { key: 'county_potential_trade_good_modifier', label: '全县·潜力商品 county_potential_trade_good_modifier', gates: ['trade_good'] },
    { key: 'county_holder_character_modifier', label: '县持有者 county_holder_character_modifier', gates: [] },

    { key: 'character_modifier', label: '持有者 character_modifier', gates: [] },
    { key: 'character_culture_modifier', label: '持有者·文化参数 character_culture_modifier', gates: ['parameter', 'not_parameter'] },
    { key: 'character_government_modifier', label: '持有者·政体参数 character_government_modifier', gates: ['parameter', 'not_parameter'] },
    { key: 'character_rite_modifier', label: '持有者·礼仪参数 character_rite_modifier', gates: ['parameter', 'not_parameter'] },
    { key: 'character_dynasty_modifier', label: '持有者·王朝天赋 character_dynasty_modifier', gates: ['county_holder_dynasty_perk'] },
    { key: 'character_situation_modifier', label: '持有者·局势参数 character_situation_modifier', gates: ['parameter', 'not_parameter'] },
    { key: 'character_potential_trade_good_modifier', label: '持有者·潜力商品 character_potential_trade_good_modifier', gates: ['trade_good'] },

    { key: 'market_modifier', label: '市场 market_modifier', gates: [], hint: '改整个市场区的买卖价。' },
    { key: 'market_rite_modifier', label: '市场·礼仪参数 market_rite_modifier', gates: ['parameter', 'not_parameter'] },
    { key: 'market_culture_modifier', label: '市场·文化参数 market_culture_modifier', gates: ['parameter', 'not_parameter'] },
    { key: 'market_government_modifier', label: '市场·政体参数 market_government_modifier', gates: ['parameter', 'not_parameter'] },
    { key: 'market_faith_modifier', label: '市场·信仰参数 market_faith_modifier', gates: ['parameter', 'not_parameter'] },
    { key: 'market_dynasty_modifier', label: '市场·王朝天赋 market_dynasty_modifier', gates: ['county_holder_dynasty_perk'] },
    {
      key: 'market_terrain_modifier',
      label: '市场·地形/临水 market_terrain_modifier',
      gates: ['terrain', 'is_coastal', 'is_riverside', 'parameter', 'not_parameter']
    },
    { key: 'market_size_modifier', label: '市场·省规模等级 market_size_modifier', gates: ['province_size'] },
    { key: 'market_situation_modifier', label: '市场·局势参数 market_situation_modifier', gates: ['parameter', 'not_parameter'] },

    { key: 'duchy_capital_county_modifier', label: '公国领 duchy_capital_county_modifier', gates: [], hint: '仅 duchy_capital 建筑有效，作用于公国领内每县。' },
    { key: 'duchy_capital_county_culture_modifier', label: '公国领·文化参数', gates: ['parameter', 'not_parameter'] },
    { key: 'duchy_capital_county_rite_modifier', label: '公国领·礼仪参数', gates: ['parameter', 'not_parameter'] },
    { key: 'duchy_capital_county_dynasty_modifier', label: '公国领·王朝天赋', gates: ['county_holder_dynasty_perk'] },
    { key: 'duchy_capital_county_situation_modifier', label: '公国领·局势参数', gates: ['parameter', 'not_parameter'] }
  ];

  S.gateFields = {
    parameter: { label: '参数 parameter', type: 'text', placeholder: '例如 government_is_tribal / some_culture_parameter' },
    not_parameter: { label: '无参数 not_parameter', type: 'text', placeholder: '参数不存在时生效' },
    terrain: { label: '地形 terrain', type: 'text', list: 'terrains', placeholder: '例如 TAGA_CT_PLT' },
    is_coastal: { label: '临海 is_coastal', type: 'bool' },
    is_riverside: { label: '临河 is_riverside', type: 'bool' },
    trade_good: { label: '商品 trade_good', type: 'text', list: 'tradeGoods', placeholder: 'trade_good_copper' },
    trade_good_category: { label: '商品类 trade_good_category', type: 'text', list: 'tradeCategories', placeholder: 'trade_category_base_metals' },
    province_size: { label: '省规模等级 province_size', type: 'number', placeholder: '1–10' },
    county_holder_dynasty_perk: { label: '王朝天赋 county_holder_dynasty_perk', type: 'text' },
    holding: { label: 'holding 类型', type: 'text', list: 'holdings' },
    requires_dlc_flag: { label: 'DLC 标记 requires_dlc_flag', type: 'text' },
    culture_parameter: { label: '文化参数 culture_parameter', type: 'text' },
    not_culture_parameter: { label: '无文化参数 not_culture_parameter', type: 'text' },
    rite_parameter: { label: '礼仪参数 rite_parameter', type: 'text' },
    not_rite_parameter: { label: '无礼仪参数 not_rite_parameter', type: 'text' },
    government_flag: { label: '政体标记 government_flag', type: 'text' },
    situation_parameter: { label: '局势参数 situation_parameter', type: 'text' },
    dynasty_perk: { label: '王朝天赋 dynasty_perk', type: 'text' },
    potential_trade_good: { label: '潜力商品 potential_trade_good', type: 'text', list: 'tradeGoods' }
  };

  S.conditions = [
    {
      key: 'isEnabled',
      scriptKey: 'is_enabled',
      label: '启用条件 is_enabled',
      hint: '不满足时建筑/区划不产生效果且不可建造。留空表示始终启用。',
      targets: ['district', 'level']
    },
    {
      key: 'canConstructPotential',
      scriptKey: 'can_construct_potential',
      label: '可建造前提 can_construct_potential',
      hint: '不满足时连建造菜单都不会出现。用于地形、资源、政体等硬门槛。',
      targets: ['district', 'level']
    },
    {
      key: 'canConstructShowingFailuresOnly',
      scriptKey: 'can_construct_showing_failures_only',
      label: '临时门槛 can_construct_showing_failures_only',
      hint: '只显示未满足项，适合“需要某前置建筑/等级”这类可克服条件。',
      targets: ['district', 'level']
    },
    {
      key: 'canConstruct',
      scriptKey: 'can_construct',
      label: '建造条件 can_construct',
      hint: '显示全部要求与完成情况。',
      targets: ['district', 'level']
    },
    {
      key: 'canRebuild',
      scriptKey: 'can_rebuild',
      label: '重建条件 can_rebuild',
      hint: '仅大区划 great_district 支持被摧毁后重建。',
      targets: ['district']
    }
  ];

  S.costPresets = [
    { value: 'normal_building_tier_1_cost', label: '普通建筑 I 档成本' },
    { value: 'normal_building_tier_2_cost', label: '普通建筑 II 档成本' },
    { value: 'normal_building_tier_3_cost', label: '普通建筑 III 档成本' },
    { value: 'normal_building_tier_4_cost', label: '普通建筑 IV 档成本' },
    { value: 'regular_building_cost_tier_1', label: '常规区划建筑 I 档' },
    { value: 'regular_building_cost_tier_2', label: '常规区划建筑 II 档' },
    { value: 'regular_building_cost_tier_3', label: '常规区划建筑 III 档' },
    { value: 'regular_building_cost_tier_4', label: '常规区划建筑 IV 档' },
    { value: 'resource_district_normal_tier_1_cost', label: '资源区划 I 档' },
    { value: 'resource_district_normal_tier_2_cost', label: '资源区划 II 档' },
    { value: 'resource_district_normal_tier_3_cost', label: '资源区划 III 档' },
    { value: 'district_tier_1_cost', label: '区划主建筑 I 档' },
    { value: 'district_tier_2_cost', label: '区划主建筑 II 档' },
    { value: 'district_tier_3_cost', label: '区划主建筑 III 档' },
    { value: 'district_tier_4_cost', label: '区划主建筑 IV 档' }
  ];

  S.timePresets = [
    { value: 'construction_time_3_months', label: '3 个月' },
    { value: 'construction_time_6_months', label: '6 个月' },
    { value: 'construction_time_9_months', label: '9 个月' },
    { value: 'construction_time_1_year', label: '1 年' },
    { value: 'construction_time_12_months', label: '12 个月' },
    { value: 'construction_time_2_years', label: '2 年' },
    { value: 'construction_time_3_years', label: '3 年' }
  ];

  S.aiPresets = [
    {
      label: '经济通用',
      base: '10',
      lines: [
        'ai_general_building_modifier = yes',
        'ai_economical_building_preference_modifier = yes',
        'ai_income_building_modifier = yes',
        'ai_capital_preference_modifier = yes',
        'ai_regular_new_building_modifier = yes'
      ]
    },
    {
      label: '资源产出建筑',
      base: '10',
      lines: [
        'ai_resource_building_need_modifier = { GOOD = trade_good_copper }',
        'directive_to_build_economy_modifier = yes',
        'ai_market_shortage_modifier = { GOOD = trade_good_copper }',
        'ai_resource_new_building_modifier = yes'
      ]
    },
    {
      label: '军事建筑',
      base: '10',
      lines: [
        'ai_general_building_modifier = yes',
        'ai_military_building_modifier = yes',
        'ai_capital_preference_modifier = yes'
      ]
    },
    {
      label: '公国都城',
      base: '10',
      lines: [
        'ai_general_building_modifier = yes',
        'ai_capital_preference_modifier = yes',
        'ai_duchy_capital_building_modifier = yes'
      ]
    }
  ];

  S.snippets = [
    {
      cat: '建筑与区划',
      label: '地形条件',
      code: 'terrain = TAGA_CT_PLT',
      desc: 'root 为省。多个地形请用 OR 包起来。'
    },
    {
      cat: '建筑与区划',
      label: '地形 OR 组',
      code: 'OR = {\n\tterrain = TAGA_CT_PLT\n\tterrain = TAGA_CT_HIL\n}',
      desc: '满足任一地形即可。'
    },
    {
      cat: '建筑与区划',
      label: '沿海',
      code: 'is_coastal = yes',
      desc: '省份临海时成立。'
    },
    {
      cat: '建筑与区划',
      label: '县治',
      code: 'is_county_capital = yes',
      desc: '本省为县首府时成立。'
    },
    {
      cat: '建筑与区划',
      label: '公国都城门槛',
      code: 'can_have_duchy_capital_building_trigger = yes',
      desc: 'duchy_capital 区划的标准门槛。'
    },
    {
      cat: '建筑与区划',
      label: '省规模等级',
      code: 'province_size_level >= 2',
      desc: '省规模达到 2 级；可改比较符与数值。'
    },
    {
      cat: '建筑与区划',
      label: '禁止同链重复',
      code: 'NOT = {\n\thas_building_or_higher = taga_example_01\n}',
      desc: 'I 级建筑常用，防止同一条链在同一区划占多个槽。'
    },
    {
      cat: '建筑与区划',
      label: '需要前置建筑',
      code: 'has_building_or_higher = taga_example_01',
      desc: '升级或附属建筑依赖前一条链。'
    },
    {
      cat: '建筑与区划',
      label: '始终成立',
      code: 'always = yes',
      desc: '占位用，避免空触发器语义不明。'
    },
    {
      cat: '建筑与区划',
      label: '自定义提示',
      code: 'custom_tooltip = {\n\ttext = taga_some_requirement_tt\n\ttrigger = {\n\t\talways = yes\n\t}\n}',
      desc: '在建造界面显示自定义条件说明。'
    },

    {
      cat: '商品与市场',
      label: '县有某潜力商品',
      code: 'county = {\n\thas_potential_for_trade_good = trade_good_type:trade_good_tea\n}',
      desc: '资源区划/经济子建筑的最常见门槛。'
    },
    {
      cat: '商品与市场',
      label: '县有任一潜力商品',
      code: 'county = {\n\tOR = {\n\t\thas_potential_for_trade_good = trade_good_type:trade_good_silk\n\t\thas_potential_for_trade_good = trade_good_type:trade_good_hemp\n\t}\n}',
      desc: '一次列多个商品。'
    },
    {
      cat: '商品与市场',
      label: '商品产量大于 0',
      code: 'production_of_trade_good_type = {\n\ttarget = trade_good_type:trade_good_copper\n\tvalue > 0\n}',
      desc: '按当前产量判断，用于二产建筑。'
    },
    {
      cat: '商品与市场',
      label: '市场商品类修正',
      code: 'trade_category_base_metals_sell_price_mult = 0.01',
      desc: '写在 market_modifier 内。'
    },

    {
      cat: '政体与头衔',
      label: '部落政体',
      code: 'scope:holder = {\n\tgovernment_has_flag = government_is_tribal\n}',
      desc: 'scope:holder 为男爵领持有者。'
    },
    {
      cat: '政体与头衔',
      label: '非部落政体',
      code: 'scope:holder = {\n\tNOT = {\n\t\tgovernment_has_flag = government_is_tribal\n\t}\n}',
      desc: '与部落分支互斥。'
    },
    {
      cat: '政体与头衔',
      label: '公国及以上',
      code: 'scope:holder = {\n\thighest_held_title_tier >= tier_duchy\n}',
      desc: '宫殿类区划门槛。'
    },
    {
      cat: '政体与头衔',
      label: '独立统治者',
      code: 'scope:holder = {\n\tis_independent_ruler = yes\n}',
      desc: '只允许独立君主建造。'
    },
    {
      cat: '政体与头衔',
      label: '文化参数',
      code: 'scope:county = {\n\tculture = {\n\t\thas_cultural_parameter = some_parameter\n\t}\n}',
      desc: '按县文化参数限定。'
    },
    {
      cat: '政体与头衔',
      label: '文化传承',
      code: 'scope:county = {\n\tculture = {\n\t\thas_cultural_pillar = heritage_chinese\n\t}\n}',
      desc: '按文化传承限定。'
    },
    {
      cat: '政体与头衔',
      label: 'DLC 功能',
      code: 'has_dlc_feature = all_under_heaven',
      desc: '按 DLC 功能开关内容。'
    },

    {
      cat: '脚本语法',
      label: 'OR 组',
      code: 'OR = {\n\talways = yes\n\talways = no\n}',
      desc: '任一成立。把内部条件替换掉即可。'
    },
    {
      cat: '脚本语法',
      label: 'NOT 组',
      code: 'NOT = {\n\talways = yes\n}',
      desc: '内部条件不成立时成立。'
    },
    {
      cat: '脚本语法',
      label: 'AND 组',
      code: 'AND = {\n\talways = yes\n\talways = yes\n}',
      desc: '全部成立（默认顺序写法已是 AND）。'
    },
    {
      cat: '脚本语法',
      label: '自定义脚本值',
      code: 'taga_example_value = {\n\tvalue = 0\n\tadd = 1\n}',
      desc: '在修正值位置可直接引用已定义的 script value。'
    },
    {
      cat: '脚本语法',
      label: '效果 if',
      code: 'if = {\n\tlimit = {\n\t\talways = yes\n\t}\n\tadd_prestige = 10\n}',
      desc: '用于 on_start / on_complete / on_cancelled。'
    },
    {
      cat: '脚本语法',
      label: 'AI 条件权重',
      code: 'modifier = {\n\tfactor = 0.3\n\tprovince_size_level < 4\n}',
      desc: '写在 ai_value 内，按条件缩放权重。'
    }
  ];

  S.scriptKeywords = [
    { key: 'trigger = { }', desc: '触发条件块（background.trigger 等）' },
    { key: 'OR = { }', desc: '任一成立' },
    { key: 'AND = { }', desc: '全部成立' },
    { key: 'NOT = { }', desc: '取反' },
    { key: 'NOR = { }', desc: '全部不成立' },
    { key: 'limit = { }', desc: '效果块内的筛选条件' },
    { key: 'if = { }', desc: '条件分支' },
    { key: 'else_if = { }', desc: '否则如果' },
    { key: 'else = { }', desc: '否则' },
    { key: 'scope:holder', desc: '男爵领持有者' },
    { key: 'scope:county', desc: '所属县头衔' },
    { key: 'scope:character', desc: '支付建造的角色（效果块）' },
    { key: 'root', desc: '当前根作用域（省）' },
    { key: 'yes', desc: '布尔真' },
    { key: 'no', desc: '布尔假' }
  ];

  S.categoryOrder = ['税收与经济', '发展/贸易', '军事', '治理/关系', '角色属性', '其他'];

  window.TAGA_SCHEMA = S;
})();

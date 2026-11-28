import os
import re
import sys
from typing import Dict, List, Optional

# 确保可以导入 tools.utils.get_title
# 假设脚本运行在项目根目录，将根目录添加到 sys.path
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(current_dir) if os.path.basename(current_dir) == 'tools' else current_dir
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from tools.utils.get_title import TAGA_Parser


class ProvinceAppender:
    """
    从领地文件中提取省份列表，并将每个省份以符合 Structure 规范的格式
    追加到指定历史省份文件中。

    Structure 要点（见 # === Structure ===.txt）：
      - 省份历史块内使用 culture / faith / rite，而非旧版的 religion。
      - rite 可选，且优先于 faith；建议同时定义，以便回退到主信仰礼仪。
      - holding 可为具体 holding 类型、none 或 auto。
      - 可附加 buildings / districts / trade_post / special_building_slot /
        duchy_capital_building / effect / province_size 等字段。
    """

    # 默认路径（相对于项目根目录）——保持不变
    DEFAULT_LANDED_TITLES = os.path.join(
        "TheAshenGoldenAge", "common", "landed_titles", "TAGA_china.txt"
    )
    DEFAULT_TARGET_FILE = os.path.join(
        "TheAshenGoldenAge", "history", "provinces", "taga_k_jiangzuo.txt"
    )

    # 默认省份历史字段（可按需覆盖）
    DEFAULT_CULTURE = "TAGA_jin"
    DEFAULT_FAITH = "jingxue"
    DEFAULT_RITE = None          # 可选：如 "roman_rite"；定义后优先于 faith
    DEFAULT_HOLDING = "taga_xian_holding"
    DEFAULT_TERRAIN = None       # 可选：如 "arctic"
    DEFAULT_PROVINCE_SIZE = None # 可选：起始省份规模，默认游戏内为 1

    def __init__(
        self,
        landed_titles_path: str = None,
        target_file_path: str = None,
        *,
        culture: Optional[str] = None,
        faith: Optional[str] = None,
        rite: Optional[str] = None,
        holding: Optional[str] = None,
        terrain: Optional[str] = None,
        province_size: Optional[int] = None,
        extra_fields: Optional[Dict[str, str]] = None,
        extra_blocks: Optional[List[str]] = None,
        skip_existing: bool = True,
    ):
        """
        初始化追加器。

        Args:
            landed_titles_path: 领地文件路径，默认使用 DEFAULT_LANDED_TITLES。
            target_file_path: 目标历史省份文件路径，默认使用 DEFAULT_TARGET_FILE。
            culture: 省份文化，默认 DEFAULT_CULTURE。
            faith: 省份信仰，默认 DEFAULT_FAITH。
            rite: 省份礼仪（可选），定义后优先于 faith。
            holding: 首府 holding 类型，默认 DEFAULT_HOLDING；也可为 "none"/"auto"。
            terrain: 省份地形（可选），如 "arctic"。
            province_size: 省份起始规模（可选），对应 Structure 中 province_size。
            extra_fields: 额外单行字段，如 {"special_building_slot": "xxx"}。
            extra_blocks: 额外多行块（原样插入，调用方负责块内相对缩进），
                          如 buildings / districts / trade_post / effect 等。
            skip_existing: 若目标文件中已存在该 province_id，则跳过（默认 True）。
        """
        self.landed_titles_path = (
            landed_titles_path or self.DEFAULT_LANDED_TITLES
        )
        self.target_file_path = (
            target_file_path or self.DEFAULT_TARGET_FILE
        )
        # 确保路径基于项目根目录
        if not os.path.isabs(self.landed_titles_path):
            self.landed_titles_path = os.path.join(project_root, self.landed_titles_path)
        if not os.path.isabs(self.target_file_path):
            self.target_file_path = os.path.join(project_root, self.target_file_path)

        self.culture = culture if culture is not None else self.DEFAULT_CULTURE
        self.faith = faith if faith is not None else self.DEFAULT_FAITH
        self.rite = rite if rite is not None else self.DEFAULT_RITE
        self.holding = holding if holding is not None else self.DEFAULT_HOLDING
        self.terrain = terrain if terrain is not None else self.DEFAULT_TERRAIN
        self.province_size = (
            province_size if province_size is not None else self.DEFAULT_PROVINCE_SIZE
        )
        self.extra_fields = dict(extra_fields or {})
        self.extra_blocks = list(extra_blocks or [])
        self.skip_existing = skip_existing

        self._parser = None
        self._province_list = None

    def _get_parser(self) -> TAGA_Parser:
        """获取（或创建）解析器实例。"""
        if self._parser is None:
            self._parser = TAGA_Parser(self.landed_titles_path)
        return self._parser

    def fetch_provinces(self) -> List[int]:
        """
        从领地文件中提取所有省份编号。

        Returns:
            List[int]: 省份编号列表。
        """
        if self._province_list is None:
            parser = self._get_parser()
            self._province_list = parser.get_all_provinces()
        return self._province_list

    def format_province_entry(self, province_id: int) -> str:
        """
        根据省份编号生成符合 Structure 规范的条目字符串。

        生成顺序遵循 Structure 建议：
          culture -> faith -> rite -> terrain -> province_size -> holding
          -> extra_fields（单行） -> extra_blocks（多行块）

        Args:
            province_id: 省份编号。

        Returns:
            str: 格式化后的条目（包含结尾换行）。
        """
        lines: List[str] = [f"{province_id} = {{"]

        if self.culture:
            lines.append(f"\tculture = {self.culture}")
        if self.faith:
            lines.append(f"\tfaith = {self.faith}")
        if self.rite:
            # Structure: rite 优先于 faith；建议两者都定义以便回退
            lines.append(f"\trite = {self.rite}")
        if self.terrain:
            lines.append(f"\tterrain = {self.terrain}")
        if self.province_size is not None:
            lines.append(f"\tprovince_size = {self.province_size}")
        if self.holding:
            lines.append(f"\tholding = {self.holding}")

        # 额外单行字段（如 special_building_slot / duchy_capital_building）
        for key, value in self.extra_fields.items():
            lines.append(f"\t{key} = {value}")

        # 额外多行块（如 buildings / districts / trade_post / effect）
        for block in self.extra_blocks:
            for block_line in block.splitlines():
                if block_line.strip() == "":
                    lines.append("")
                else:
                    # 块内相对缩进由调用方提供，这里统一加一层 tab
                    lines.append(f"\t{block_line}")

        lines.append("}")
        return "\n".join(lines) + "\n"

    @staticmethod
    def _find_existing_ids(content: str) -> set:
        """从已有文件内容中提取已存在的 province_id 集合。"""
        return {int(m) for m in re.findall(r"^\s*(\d+)\s*=\s*\{", content, re.MULTILINE)}

    def append_to_file(self, province_list: List[int] = None) -> None:
        """
        将省份条目追加到目标文件末尾。

        Args:
            province_list: 省份编号列表，若为 None 则自动调用 fetch_provinces()。
        """
        if province_list is None:
            province_list = self.fetch_provinces()

        if not province_list:
            print("警告：未获取到任何省份，操作中止。")
            return

        # 确保目标目录存在
        os.makedirs(os.path.dirname(self.target_file_path), exist_ok=True)

        # 读取原文件内容（若文件不存在则创建）
        content = ""
        if os.path.exists(self.target_file_path):
            with open(self.target_file_path, 'r', encoding='utf-8-sig') as f:
                content = f.read()
        else:
            print(f"目标文件不存在，将创建：{self.target_file_path}")

        # 可选：跳过已存在的省份，避免重复追加
        if self.skip_existing and content:
            existing_ids = self._find_existing_ids(content)
            filtered = [pid for pid in province_list if pid not in existing_ids]
            skipped = len(province_list) - len(filtered)
            if skipped:
                print(f"跳过 {skipped} 个已存在的省份条目。")
            province_list = filtered
            if not province_list:
                print("所有省份均已存在，无需追加。")
                return

        # 如果原内容不为空且结尾没有换行，先补一个换行，避免粘连
        if content and not content.endswith('\n'):
            content += '\n'

        # 生成所有省份条目
        entries = [self.format_province_entry(pid) for pid in province_list]

        # 合并并写入
        new_content = content + ''.join(entries)

        with open(self.target_file_path, 'w', encoding='utf-8-sig') as f:
            f.write(new_content)

        print(f"成功追加 {len(province_list)} 个省份到 {self.target_file_path}")

    def run(self) -> None:
        """执行完整流程：获取省份并追加。"""
        provinces = self.fetch_provinces()
        print(f"从领地文件中提取到 {len(provinces)} 个省份。")
        self.append_to_file(provinces)


def main():
    """命令行入口。"""
    appender = ProvinceAppender()
    appender.run()


if __name__ == "__main__":
    main()
from __future__ import annotations

from collections import defaultdict

from PIL import Image, ImageDraw, ImageFont

from ...config import maiconfig
from ...constants import LEVEL_LIST
from ...resources import FOTNEWRODIN, SIYUAN, TBFONT
from ..merge.models import PlayedResult, ServiceName, Song
from ..service import mai
from .assets import AssetsImage
from .plate_table import (
    DrawPlateTable,
    PlateChartProgress,
    PlateGridConfig,
    PlateProgressData,
    PlateSongProgress,
)
from .tools import (
    DrawText,
    generate_frosted_card,
    image_to_base64,
    song_chart,
    tricolor_gradient_prism_plus,
)

# 分类标准名称与别名（兼容简中 / 日文 / 常见叫法）
GENRE_CANONICAL: dict[str, tuple[str, ...]] = {
    "东方Project": (
        "东方project", "東方project", "东方", "東方",
        "touhou", "车万", "とうほう",
    ),
    "niconico&VOCALOID": (
        "niconico&vocaloid", "niconico & vocaloid", "niconico＆vocaloid",
        "niconico＆ボーカロイド", "nico", "niconico", "vocaloid",
        "v家", "术力口", "术", "ボカロ", "vocalo",
    ),
    "舞萌": (
        "舞萌", "maimai", "原创", "舞萌原创", "maimai原创", "maimaiオリジナル",
    ),
    "流行&动漫": (
        "流行&动漫", "流行&动画", "pops&anime", "pops & anime", "pops＆アニメ",
        "流行", "动漫", "流行动漫", "pops", "anime", "pop",
    ),
    "其他游戏": (
        "其他游戏", "其他遊戲", "其他", "音游",
        "game&variety", "game & variety", "ゲーム＆バラエティ", "game", "variety",
    ),
    "音击&中二节奏": (
        "音击&中二节奏", "音擊&中二節奏", "音击", "中二", "中二节奏", "中二節奏",
        "音击中二", "ongeki&chunithm", "ongeki", "chunithm",
        "オンゲキ＆チュウニズム", "击中",
    ),
    "宴会場": (
        "宴会場", "宴会场", "宴会", "宴", "utage",
    ),
}

GENRE_ALIAS_MAP: dict[str, str] = {
    alias.lower(): canonical
    for canonical, aliases in GENRE_CANONICAL.items()
    for alias in aliases
}

# 计划别名 -> 完成表内部计划名（与原版 PLAN_CRITERIA 保持一致）
GENRE_PLAN_MAP: dict[str, str] = {
    "fc": "極",
    "fc+": "極",
    "极": "極",
    "極": "極",
    "ap": "神",
    "ap+": "神",
    "神": "神",
    "sss": "将",
    "将": "将",
    "將": "将",
    "fdx": "舞舞",
    "fsd": "舞舞",
    "舞": "舞舞",
    "舞舞": "舞舞",
}

GENRE_PLAN_LABEL: dict[str, str] = {
    "極": "極",
    "神": "神",
    "将": "将",
    "舞舞": "舞舞",
    "者": "者",
}

DEFAULT_PLAN = "者"


def resolve_genre(raw: str | None) -> str | None:
    """把用户输入或曲库分类名解析成标准分类名。"""
    if not raw:
        return None
    key = raw.strip().lower()
    if key in GENRE_ALIAS_MAP:
        return GENRE_ALIAS_MAP[key]
    for canonical in GENRE_CANONICAL:
        if canonical.lower() == key:
            return canonical
    return None


def resolve_genre_plan(raw: str | None) -> str | None:
    """把计划字符串解析为 極 / 神 / 将 / 舞舞，未指定返回 None。"""
    if not raw:
        return None
    return GENRE_PLAN_MAP.get(raw.strip().lower())


def supported_genres() -> list[str]:
    """返回全部受支持的分类标准名。"""
    return list(GENRE_CANONICAL)


class DrawGenreTable(DrawPlateTable):
    """按曲目分类绘制完成表。

    数据口径与原版「完成表」一致：每首歌只出现一次（按最高难度归组），
    曲绘下方用小方块标记各难度的达成情况，顶部按难度统计完成数量。
    """

    _font_color = (114, 188, 254, 255)

    def __init__(
        self,
        genre: str,
        *,
        service: ServiceName | None = None,
        play_result: list[PlayedResult] | None = None,
        plan: str | None = None,
    ) -> None:
        """
        Params:
            genre: 分类标准名，例如 东方Project
            service: 数据源
            play_result: 游玩成绩列表
            plan: 極 / 神 / 将 / 舞舞，未指定按「者」（80%）统计
        """
        AssetsImage._load_image()
        # 复用「舞」牌的布局：每首歌 5 个难度槽位、进度条与统计坐标一致
        super().__init__(
            service or ServiceName.LXNS,
            play_result or [],
            plan=plan or DEFAULT_PLAN,
            version="舞",
            version_name="舞",
            page=1,
        )
        self.genre = genre

    # ------------------------------------------------------------ 数据

    def _generate_bg(self, height: int, separator_height: int) -> Image.Image:
        """生成背景（与版本完成表一致）。"""
        im = tricolor_gradient_prism_plus(1400, height)
        im.alpha_composite(self._aurora_bg)
        im.alpha_composite(self._shines_bg, (11, 6))
        im.alpha_composite(self._rainbow_bg, (318, height - 545))
        im.alpha_composite(self._rainbow_bottom_bg, (122, height - 305))
        for h in range((height // 358) + 1):
            im.alpha_composite(self._pattern_bg, (0, (358 + 7) * h))
        im.alpha_composite(self._separator_bg, (100, separator_height))
        return im

    def _genre_songs(self) -> list[Song]:
        """取出当前分类下的全部曲目。"""
        return [
            song
            for song in mai.total_list.root
            if resolve_genre(song.genre) == self.genre
        ]

    @staticmethod
    def _display_difficulty(song: Song):
        """取用于归组的最高难度谱面。"""
        best = None
        for diff in song.difficulties:
            if not diff.level:
                continue
            if best is None or diff.level_index > best.level_index:
                best = diff
        return best

    def process(self) -> PlateProgressData:
        """按分类统计完成情况，产出与版本完成表相同的数据结构。"""
        song_list = self._genre_songs()
        song_id_to_level: dict[int, str] = {}
        songs_by_id: dict[int, Song] = {}
        slot_size_map: dict[int, int] = {}

        for song in song_list:
            diff = self._display_difficulty(song)
            if diff is None:
                continue
            song_id_to_level[song.song_id] = diff.level
            songs_by_id[song.song_id] = song
            slot_size_map[song.song_id] = min(len(song.difficulties), self.slot_num)

        played_map: dict[str, dict[int, list[PlayedResult | None]]] = defaultdict(dict)
        for song in song_list:
            if song.song_id not in song_id_to_level:
                continue
            lv = song_id_to_level[song.song_id]
            played_map[lv][song.song_id] = [None] * slot_size_map[song.song_id]

        for item in self.result:
            lv = song_id_to_level.get(item.song_id)
            if lv is None:
                continue
            slots = played_map[lv].get(item.song_id)
            if slots is None or item.level_index >= len(slots):
                continue
            slots[item.level_index] = item

        def lv_key(lv: str) -> int:
            """宴会场等级形如 13?，排序时按去掉问号后的等级处理。"""
            base = lv.rstrip("?")
            if base in LEVEL_LIST:
                return LEVEL_LIST.index(base)
            return -1

        ordered_levels = sorted(played_map.keys(), key=lv_key, reverse=True)

        levels: dict[str, list[PlateSongProgress]] = {}
        difficulty_results: dict[int, list[PlateChartProgress]] = {
            index: [] for index in range(self.slot_num)
        }
        finished_songs: set[int] = set()

        for lv in ordered_levels:
            level_progress: list[PlateSongProgress] = []
            songs_in_lv = sorted(
                played_map[lv].items(),
                key=lambda kv: -self._display_difficulty(songs_by_id[kv[0]]).level_value,
            )
            for song_id, results in songs_in_lv:
                qualified_slots = [
                    idx
                    for idx, play in enumerate(results)
                    if self._is_qualified(play, self.plan)
                ]
                for slot, result in enumerate(results):
                    chart = songs_by_id[song_id].difficulties[slot]
                    difficulty_results[slot].append(
                        PlateChartProgress(
                            song_id=song_id,
                            level=chart.level,
                            level_value=chart.level_value,
                            result=result,
                            qualified=slot in qualified_slots,
                        )
                    )
                # 分类完成表以每首歌的最高难度为准判定「完成」
                top_slot = len(results) - 1
                if top_slot in qualified_slots:
                    finished_songs.add(song_id)
                level_progress.append(
                    PlateSongProgress(
                        song_id=song_id,
                        results=results,
                        qualified_slots=qualified_slots,
                        completed=len(qualified_slots) == len(results),
                    )
                )
            levels[lv] = level_progress

        for charts in difficulty_results.values():
            charts.sort(key=lambda chart: chart.level_value, reverse=True)

        return PlateProgressData(
            total_count=len(songs_by_id),
            remaster_count=sum(1 for s in slot_size_map.values() if s >= 5),
            levels=levels,
            difficulty_results=difficulty_results,
            display_levels=list(levels.keys()),
            slot_counts=[
                sum(chart.qualified for chart in difficulty_results[index])
                for index in range(self.slot_num)
            ],
            completed_count=len(finished_songs),
        )

    # ------------------------------------------------------------ 绘制

    def _genre_banner(self) -> Image.Image:
        """顶部横幅：用渐变底 + 分类名替代版本牌子图。"""
        banner = tricolor_gradient_prism_plus(1000, 161)
        mask = Image.new("L", (1000, 161), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, 1000, 161), radius=18, fill=255)
        banner.putalpha(mask)
        draw = ImageDraw.Draw(banner)
        sy = DrawText(draw, SIYUAN)
        fot = DrawText(draw, FOTNEWRODIN)
        sy.draw(
            500,
            72,
            62,
            self.genre,
            (255, 255, 255, 255),
            "mm",
            8,
            (90, 130, 190, 255),
        )
        sy.draw(
            500,
            128,
            24,
            GENRE_PLAN_LABEL.get(self.plan, self.plan),
            (255, 255, 255, 255),
            "mm",
            4,
            (90, 130, 190, 255),
        )
        return banner

    # 等级标签区域：左边界与右边界（右对齐到曲绘左侧留白处）
    LABEL_LEFT = 64
    LABEL_RIGHT_MARGIN = 26

    def _label_right(self) -> int:
        """等级标签右对齐位置，始终落在曲绘左侧留白内。"""
        return PlateGridConfig.start_x - self.LABEL_RIGHT_MARGIN

    def _level_label_size(self, labels: list[str]) -> int:
        """按最长的等级标签自适应字号，确保不压到曲绘。"""
        max_width = self._label_right() - self.LABEL_LEFT
        for size in (40, 38, 36, 34, 32, 30, 28, 26, 24, 22):
            font = ImageFont.truetype(str(FOTNEWRODIN), size)
            if all(font.getbbox(t)[2] <= max_width for t in labels):
                return size
        return 20

    def _build_base(self, data: PlateProgressData) -> tuple[Image.Image, int]:
        """绘制底图：背景 + 曲绘 + 谱面 ID + 等级标签（对应原版底图 PNG）。"""
        step = PlateGridConfig.gap
        start_x = PlateGridConfig.start_x

        current_y = PlateGridConfig.start_y
        for songs in data.levels.values():
            if not songs:
                continue
            rows = (len(songs) - 1) // PlateGridConfig.row_count + 1
            current_y += rows * step + 30

        height = current_y + 180
        _im = self._generate_bg(height, 400)
        im = generate_frosted_card(_im, (50, 444, 1350, current_y))

        dr = ImageDraw.Draw(im)
        tb = DrawText(dr, TBFONT)
        fot = DrawText(dr, FOTNEWRODIN)

        fot.draw(
            700,
            height - 75,
            30,
            f"Designed by Yuri-YuzuChaN & BlueDeer233. Generated by {maiconfig.bot_name} BOT",
            self._font_color,
            "mm",
        )

        label_size = self._level_label_size(list(data.levels.keys()))

        start_y = PlateGridConfig.start_y
        for lv, songs in data.levels.items():
            if not songs:
                continue
            fot.draw(
                self._label_right(),
                start_y + 40,
                label_size,
                lv,
                self._font_color,
                "rm",
                4,
                (255, 255, 255, 255),
            )

            max_row = 0
            for num, song in enumerate(songs):
                row, col = divmod(num, PlateGridConfig.row_count)
                max_row = max(max_row, row)
                x = start_x + col * step
                y = start_y + row * step
                im.alpha_composite(
                    Image.open(song_chart(song.song_id)).resize((80, 80)), (x, y)
                )
                im.alpha_composite(self._table_id_bg, (x - 5, y - 5))
                tb.draw(x + 56, y + 4, 16, song.song_id, (255, 255, 255, 255), "mm")
            start_y += (max_row + 1) * step + 30

        return im, height

    def draw(self) -> str:
        """绘制分类完成表，返回 base64 图片字符串。"""
        data = self.process()
        im, _height = self._build_base(data)
        draw = ImageDraw.Draw(im)
        fot = DrawText(draw, FOTNEWRODIN)

        im.alpha_composite(self.progress_bg, (175, 20))
        im.alpha_composite(self._genre_banner(), (200, 45))

        current_y = PlateGridConfig.start_y
        for level, songs in data.levels.items():
            rows = (len(songs) - 1) // PlateGridConfig.row_count + 1
            for idx, song in enumerate(songs):
                row, col = divmod(idx, PlateGridConfig.row_count)
                x = PlateGridConfig.start_x + col * PlateGridConfig.gap
                y = current_y + row * PlateGridConfig.gap

                index = len(song.results) - 1
                if index in song.qualified_slots:
                    play = song.results[index]
                    im.alpha_composite(self._plate_complete_bg, (x + 1, y + 1))
                    icon = self._get_plate_icon(play, self.plan)
                    dest = (
                        (x, y + 22) if self.plan in ["将", "者"] else (x + 10, y + 12)
                    )
                    im.alpha_composite(icon, dest)

                for s_idx in song.qualified_slots:
                    if len(song.results) == 5:
                        im.alpha_composite(
                            self._plate_finished_bg[s_idx].resize((14, 14)),
                            (x + 1 + 16 * s_idx, y + 64),
                        )
                    else:
                        im.alpha_composite(
                            self._plate_finished_bg[s_idx], (x + 4 + 19 * s_idx, y + 63)
                        )
            current_y += rows * PlateGridConfig.gap + 30

        complete_sum = data.completed_count
        if complete_sum == data.total_count:
            text = "COMPLETED!!!"
        else:
            text = f"{complete_sum}/{data.total_count}"

        progress = complete_sum / data.total_count if data.total_count else 0
        if progress != 0:
            bar = self._plate_progress_big.crop((0, 0, int(993 * progress), 92))
            im.alpha_composite(bar, (204, 219))

        fot.draw(
            700,
            240,
            30,
            text,
            self._default_text_color,
            "mm",
            3,
            (255, 255, 255, 255),
        )
        fot.draw(
            1190,
            240,
            30,
            f"{round(progress * 100, 2)}%",
            self._default_text_color,
            "rm",
            3,
            (255, 255, 255, 255),
        )

        stats_start_y = 300
        for _l, complete_sum_group in enumerate(data.slot_counts):
            x = self.stats_start_x + _l * self.stats_gap_x
            _progress_text_x = 89
            _progress_x = 88
            plate_count = data.total_count if _l != 4 else data.remaster_count
            if not plate_count:
                continue

            progress_group = complete_sum_group / plate_count
            if progress_group != 0:
                bar_group_rounded = self.progress_small.crop(
                    (0, 0, int(self.progress_width * progress_group), 46)
                )
                im.alpha_composite(bar_group_rounded, (x - _progress_x, 326))

            fot.draw(
                x,
                stats_start_y,
                40,
                complete_sum_group,
                self._id_text_color[_l],
                "mm",
                4,
                (255, 255, 255, 255),
            )
            fot.draw(
                x + _progress_text_x,
                stats_start_y + 20,
                14,
                f"/{plate_count}",
                self._id_text_color[_l],
                "rd",
                3,
                (255, 255, 255, 255),
            )
            fot.draw(
                x + _progress_text_x,
                343,
                20,
                f"{round(progress_group * 100, 2)}%",
                self._default_text_color,
                "rm",
                2,
                (255, 255, 255, 255),
            )

        return image_to_base64(im)

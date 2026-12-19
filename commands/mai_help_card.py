# -*- coding: utf-8 -*-
"""mai帮助 的图片渲染（maimaiDX 成绩上传帮助）。

面向谁
------
给**第一次用**这套上传功能的舞萌玩家看的。所以不按「命令清单」平铺，
而是按**使用顺序**分三块讲：先绑定账号 → 再绑上传平台 → 最后上传。

配色
----
**不使用计价系统的 Doro 粉紫主题**，用白底黑字 + 蓝色主色的默认观感。

降级
----
任何异常都返回 None，调用方退回原来的纯文本，绝不让 mai帮助 挂掉。
"""

import os
from typing import List, Optional, Tuple

try:
    from PIL import Image, ImageDraw, ImageFont
except Exception:  # pragma: no cover
    Image = None
    ImageDraw = None
    ImageFont = None

# ---------------------------------------------------------------- 配色（默认色）
_BG = (255, 255, 255)          # 白底
_CARD = (250, 250, 252)        # 卡片底：极浅灰
_BORDER = (224, 226, 232)      # 边框
_TEXT = (33, 37, 41)           # 主文字：近黑
_TEXT_DIM = (110, 117, 125)    # 说明文字：中灰
_ACCENT = (59, 130, 246)       # 强调：标准蓝
_LINE = (232, 235, 240)        # 行分隔线
_STEP_BG = (238, 244, 255)     # 步骤序号底：淡蓝
_TIP_BG = (255, 249, 235)      # 提示条底：淡黄
_TIP_TEXT = (146, 100, 18)     # 提示条文字：深琥珀

# ---------------------------------------------------------------- 字体
_HERE = os.path.dirname(os.path.abspath(__file__))
_FONT_CANDIDATES_REG = (
    os.path.join(_HERE, "..", "static", "font", "ResourceHanRoundedCN-Bold.ttf"),
    os.path.join(_HERE, "..", "static", "font", "ShangguMonoSC-Regular.otf"),
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
)
_FONT_CANDIDATES_MONO = (
    os.path.join(_HERE, "..", "static", "font", "ShangguMonoSC-Regular.otf"),
    os.path.join(_HERE, "..", "static", "font", "ResourceHanRoundedCN-Bold.ttf"),
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
)

_FONT_CACHE = {}


def _load_font(size: int, mono: bool = False):
    key = (int(size), bool(mono))
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    cands = _FONT_CANDIDATES_MONO if mono else _FONT_CANDIDATES_REG
    font = None
    for p in cands:
        try:
            if os.path.exists(p):
                font = ImageFont.truetype(p, int(size))
                break
        except Exception:
            continue
    if font is None:
        try:
            font = ImageFont.load_default()
        except Exception:
            font = None
    _FONT_CACHE[key] = font
    return font


def _text_size(draw, text: str, font) -> Tuple[int, int]:
    try:
        box = draw.textbbox((0, 0), str(text), font=font)
        return box[2] - box[0], box[3] - box[1]
    except Exception:
        return len(str(text)) * int(getattr(font, "size", 12) or 12), 18


def _wrap_text(draw, text: str, font, max_w: int) -> List[str]:
    """按像素宽度折行（不截断）。空串返回 ['']。"""
    s = str(text or "")
    if not s:
        return [""]
    if max_w <= 0:
        return [s]
    out, cur = [], ""
    for ch in s:
        trial = cur + ch
        w, _ = _text_size(draw, trial, font)
        if w <= max_w or not cur:
            cur = trial
        else:
            out.append(cur)
            cur = ch
    if cur:
        out.append(cur)
    return out or [""]


def _rounded(draw, box, radius: int, fill=None, outline=None, width: int = 1):
    try:
        draw.rounded_rectangle(box, radius=radius, fill=fill,
                               outline=outline, width=width)
    except Exception:
        try:
            draw.rectangle(box, fill=fill, outline=outline, width=width)
        except Exception:
            pass


# ---------------------------------------------------------------- 内容
# 面向新手的三段式：先绑定账号 → 再绑上传平台 → 最后上传/自动上传。
# 每条：命令（原样，方便直接复制）、一句话说明、可选的补充小字。
SECTIONS = [
    {
        "step": "1",
        "title": "绑定账号",
        "lines": [
            "从微信「舞萌」公众号获取账号二维码",
            "把二维码发到群里（或发整段 SGWCMAID 文本）",
            "机器人会自动识别并记下你的账号凭据",
        ],
        "cmds": [
            ("mai绑定", "发二维码 / SGWCMAID 文本"),
            ("mai绑定状态", "查看绑定情况"),
        ],
    },
    {
        "step": "2",
        "title": "绑定上传平台",
        "lines": [
            "想把成绩同步到水鱼或落雪，先按下面发一句完成授权",
        ],
        "cmds": [
            ("dfbind绑定水鱼", "绑定水鱼（DivingFish）"),
            ("lxbind绑定落雪", "绑定落雪（LXNS）"),
        ],
    },
    {
        "step": "3",
        "title": "上传成绩",
        "lines": [
            "绑好之后就能把机台成绩上传到上面绑定的平台",
        ],
        "cmds": [
            ("mai上传", "拉取机台成绩并上传"),
            ("自动上传成绩", "开启自动上传（有变化才传）"),
            ("自动上传成绩 状态", "查看自动上传状态"),
        ],
    },
]

TIP = "提示：绑定二维码请扫完立刻发送，间隔太久会失效；「mai帮助」可随时重新调出本页。"


def build_help_card(text: str = "", footer: str = "") -> Optional[str]:
    """渲染 mai帮助 图片，返回 base64:// 字符串；任何异常返回 None。

    :param text: 兼容参数（旧版 SV_HELP 文本），本实现以内部 SECTIONS 为准。
    :param footer: 页脚文案。
    """
    try:
        import base64
        import io as _io
        if Image is None or ImageDraw is None:
            return None

        W = 900
        pad = 30
        inner_w = W - pad * 2

        f_title = _load_font(30)
        f_sub = _load_font(15)
        f_step = _load_font(20)
        f_sec = _load_font(21)
        f_line = _load_font(16)
        f_cmd = _load_font(17, mono=True)
        f_desc = _load_font(15)

        probe = ImageDraw.Draw(Image.new("RGB", (8, 8)))

        # ---- 命令列宽度：按本页所有命令的最宽值 ----
        cmd_w = 0
        for sec in SECTIONS:
            for cmd, _ in sec["cmds"]:
                w, _ = _text_size(probe, cmd, f_cmd)
                cmd_w = max(cmd_w, w)
        cmd_w = min(max(cmd_w, 120), 300)
        col_gap = 18

        line_h = 24
        cmd_h = 26
        row_pad = 8

        # ---- 每段高度 ----
        sec_blocks = []
        for sec in SECTIONS:
            # 说明行（自动换行）
            notes: List[str] = []
            for ln in sec["lines"]:
                notes.extend(_wrap_text(probe, ln, f_line, inner_w - 96))
            # 命令行
            rows = []
            for cmd, desc in sec["cmds"]:
                c_lines = _wrap_text(probe, cmd, f_cmd, cmd_w)
                d_lines = _wrap_text(probe, desc, f_desc, inner_w - cmd_w - 60 - col_gap)
                rh = max(len(c_lines) * cmd_h, len(d_lines) * line_h) + row_pad * 2
                rows.append((c_lines, d_lines, rh))
            head_h = 44
            notes_h = len(notes) * line_h + 8
            body_h = sum(r[2] for r in rows)
            sec_blocks.append((sec, notes, rows, head_h + notes_h + body_h + 12))

        SEC_GAP = 14    # 段落卡片之间的间距

        H_HEAD = 96
        TIP_H = 46
        H_FOOT = 40
        H = (pad + H_HEAD
             + sum(b[3] for b in sec_blocks) + SEC_GAP * max(0, len(sec_blocks) - 1)
             + 16 + TIP_H + H_FOOT + pad)

        canvas = Image.new("RGB", (W, H), _BG)
        draw = ImageDraw.Draw(canvas)

        # ---- 顶部强调条 ----
        draw.rectangle([0, 0, W, 4], fill=_ACCENT)

        y = pad
        t = "maimaiDX 成绩上传指引"
        tw, th = _text_size(draw, t, f_title)
        draw.text(((W - tw) // 2, y), t, font=f_title, fill=_TEXT)
        sub = "三步就能把机台成绩传上水鱼 / 落雪"
        sw, _ = _text_size(draw, sub, f_sub)
        draw.text(((W - sw) // 2, y + th + 10), sub, font=f_sub, fill=_TEXT_DIM)
        y += H_HEAD

        # ---- 三段 ----
        for sec, notes, rows, block_h in sec_blocks:
            _rounded(draw, [pad, y, pad + inner_w, y + block_h], 12,
                     fill=_CARD, outline=_BORDER, width=1)

            # 步骤序号（圆角方块 + 数字）
            sx, sy = pad + 18, y + 14
            _rounded(draw, [sx, sy, sx + 30, sy + 30], 8, fill=_STEP_BG)
            nw, nh = _text_size(draw, sec["step"], f_step)
            draw.text((sx + (30 - nw) // 2, sy + (30 - nh) // 2 - 1),
                      sec["step"], font=f_step, fill=_ACCENT)

            # 段标题
            _, sh = _text_size(draw, sec["title"], f_sec)
            draw.text((sx + 42, sy + (30 - sh) // 2 - 1), sec["title"],
                      font=f_sec, fill=_TEXT)

            # 说明与标题左对齐（sx+42），和下方命令行也同一左边界
            tx = sx + 42
            ry = y + 44
            for ln in notes:
                draw.text((tx, ry), ln, font=f_line, fill=_TEXT_DIM)
                ry += line_h
            ry += 8

            # 命令行（左边界与说明一致；命令列宽按 cmd_w 固定）
            for c_lines, d_lines, rh in rows:
                for i, cl in enumerate(c_lines):
                    _, ch = _text_size(draw, cl, f_cmd)
                    draw.text((tx, ry + (rh - len(c_lines) * cmd_h) // 2 + i * cmd_h
                               + (cmd_h - ch) // 2), cl, font=f_cmd, fill=_ACCENT)
                dx = tx + cmd_w + col_gap
                for i, dl in enumerate(d_lines):
                    _, dh = _text_size(draw, dl, f_desc)
                    draw.text((dx, ry + (rh - len(d_lines) * line_h) // 2 + i * line_h
                               + (line_h - dh) // 2), dl, font=f_desc, fill=_TEXT_DIM)
                ry += rh

            y += block_h + SEC_GAP

        # 最后一段多加的间距退回，让提示条位置与高度计算一致
        y -= SEC_GAP

        # ---- 提示条 ----
        y += 16
        _rounded(draw, [pad, y, pad + inner_w, y + TIP_H], 10, fill=_TIP_BG)
        tip_lines = _wrap_text(probe, TIP, f_sub, inner_w - 36)
        ty = y + (TIP_H - len(tip_lines) * 20) // 2
        for tl in tip_lines[:2]:
            draw.text((pad + 18, ty), tl, font=f_sub, fill=_TIP_TEXT)
            ty += 20

        # ---- 页脚 ----
        fy = y + TIP_H + 14
        foot = footer or "以上指令直接在群里发送即可"
        fw, _ = _text_size(draw, foot, f_sub)
        draw.text(((W - fw) // 2, fy), foot, font=f_sub, fill=_TEXT_DIM)

        buf = _io.BytesIO()
        canvas.save(buf, format="PNG", optimize=True)
        return "base64://" + base64.b64encode(buf.getvalue()).decode()

    except Exception:
        return None

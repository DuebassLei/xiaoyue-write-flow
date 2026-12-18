# -*- coding: utf-8 -*-
import pytest
from PIL import Image

import illustrate
from lib import section_art


def _blue_pixels(image, x1=900, x2=1520, y1=110, y2=810):
    count = 0
    for x in range(x1, x2, 3):
        for y in range(y1, y2, 3):
            r, g, b = image.getpixel((x, y))
            if b - r > 80 and b - g > 60:
                count += 1
    return count


@pytest.mark.parametrize("title,points,expected", [
    ("一、声音和画面，不再先转成文字", [], "media"),
    ("二、持续模式，把试错时间也交出去", [], "loop"),
    ("三、从给建议，到接走一整摊活", ["专业工作这块，官方放了九项评测"], "deliver"),
    ("四、脾气变好了，也更会自己往前冲", [], "person"),
    ("五、最后一个新特点，是它更敢自己动手", [], "permission"),
    ("附录：一份没有关键词的标题", [], "generic"),
])
def test_pick_theme_matches_section_keywords(title, points, expected):
    theme_id, label = section_art.pick_theme(title, points)
    assert theme_id == expected
    assert label


def test_title_point_matches_outweigh_body_points():
    theme_id, _label = section_art.pick_theme("声音和画面", ["权限和边界"])
    assert theme_id == "media"


@pytest.mark.parametrize("theme_id,label,_keys", section_art.THEMES)
def test_every_theme_renders_line_art_on_the_right(tmp_path, theme_id, label, _keys):
    path = section_art.render(
        tmp_path / f"{theme_id}.png", f"一、{label}", ["第一点", "第二点"], 1, 1)
    image = Image.open(path).convert("RGB")
    assert image.size == (section_art.W, section_art.H)
    assert _blue_pixels(image) > 120, f"{theme_id} 右侧缺少蓝色线稿"


def test_illustrate_render_includes_drawing_not_only_text(tmp_path):
    path = illustrate._render(
        tmp_path / "s01.png", "一、声音和画面，不再先转成文字",
        ["Astra 把声音直接当 Token 处理"], 1, 2)
    image = Image.open(path).convert("RGB")
    assert image.size == (1600, 900)
    assert _blue_pixels(image) > 500


def test_points_are_shortened_to_fit_without_ellipsis():
    body = [
        "公告一开头就写了，新模型由英伟达和华为昇腾 950DT 联合训练。",
        "9 月 30 日，DeepSeek 给昇腾开源了一整套基础设施组件。",
        "名单里能看到 DeepGEMM、FlashMLA、DeepEP 和 TileLang。",
    ]
    points = illustrate._points(body)
    assert len(points) == 3
    assert all(section_art.point_fits(p) for p in points)
    assert all("…" not in p for p in points)
    assert not any(p.startswith("公告一开头") for p in points)


def test_point_fits_matches_draw_width():
    assert section_art.point_fits("短句")
    assert not section_art.point_fits(
        "现在你给它授权，它自己打开软件，盯着屏幕看，然后动鼠标、敲键盘")

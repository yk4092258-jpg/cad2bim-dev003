# -*- coding: utf-8 -*-
"""R165 · 锁住"完整图框优先于容器切分子块"这条择优规则。

背景(docs/决策日志.md R160-R163):
  005 的 architecture.dxf 在图层 `0` 上有一个 163x947 m 的底图外包络, 内部纵向排着 8 个
  84x42 m 的真图框(`图框` 图层)。六个楼层标题各自都被真图框完整包住(_title_in_frame.py 实测),
  但原择优键 `(_g_total, -_split, _area)` 以"框内轴网特征数"优先, 而容器切出的 163x409 m 子块
  吃下了同列的立面/剖面/节点详图, 特征数天然更高, 于是顶掉了 RF 自己的真图框,
  造成 `frame_layer="0#split"` -> 轴号聚类混入其他图幅 -> alignment gate 报 det=-1.000
  拒建框 -> 005 屋顶层整层无构件。

  修复: 键改为 `(0 if _split else 1, _g_total, _area)`, 即**未经切分的完整图框优先**。
  依据是工程事实: 图框是制图者亲手画的边界, 切分只是他在无框时我们的猜测。

本测试用一张合成图纸把该竞争关系复现出来:
  容器框内含两个真图框, 每个真图框内自带轴网与标题;
  容器内的"其他区域"额外塞入一批轴网特征, 模拟被一起切进子块的立面/详图内容 ——
  这正是让旧键判错的充分条件。断言两个视图都拿到真图框(frame_layer 不含 split)。
"""

import sys

import ezdxf

sys.path.insert(0, "src")

from cad2bim.views.plan_splitter import detect_floor_plan_views  # noqa: E402

FRAME_LAYER = "图框"
CONTAINER_LAYER = "0"
GRID_LAYER = "AXIS"
TEXT_LAYER = "PUB_TEXT"


def _add_frame(msp, x0, y0, x1, y1, layer):
    msp.add_lwpolyline(
        [(x0, y0), (x1, y0), (x1, y1), (x0, y1)],
        close=True,
        dxfattribs={"layer": layer},
    )


def _add_grid(msp, x0, y0, x1, y1, n_v=6, n_h=4):
    """在一个框内画 n_v 条竖轴线 + n_h 条横轴线, 并在竖轴底端挂轴号圆圈。"""
    step_x = (x1 - x0) / (n_v + 1)
    step_y = (y1 - y0) / (n_h + 1)
    for i in range(1, n_v + 1):
        x = x0 + step_x * i
        msp.add_line((x, y0 + step_y), (x, y1 - step_y), dxfattribs={"layer": GRID_LAYER})
        msp.add_circle((x, y0 + step_y * 0.5), radius=400.0, dxfattribs={"layer": GRID_LAYER})
    for j in range(1, n_h + 1):
        y = y0 + step_y * j
        msp.add_line((x0 + step_x, y), (x1 - step_x, y), dxfattribs={"layer": GRID_LAYER})


def _build_doc():
    doc = ezdxf.new("R2010")
    for lay in (FRAME_LAYER, CONTAINER_LAYER, GRID_LAYER, TEXT_LAYER):
        if lay not in doc.layers:
            doc.layers.add(lay)
    msp = doc.modelspace()

    # 容器: 纵向排两张真图框 + 底部一段"立面/详图"区域(塞入额外轴网特征)
    _add_frame(msp, 0.0, 0.0, 90000.0, 300000.0, CONTAINER_LAYER)

    # 真图框 A: 首层平面
    a0, a1 = (1000.0, 200000.0), (85000.0, 242000.0)
    _add_frame(msp, a0[0], a0[1], a1[0], a1[1], FRAME_LAYER)
    _add_grid(msp, a0[0], a0[1], a1[0], a1[1])
    msp.add_text("首层平面布置图", height=800.0, dxfattribs={"layer": TEXT_LAYER, "insert": (40000.0, 202000.0)})

    # 真图框 B: 屋顶层平面
    b0, b1 = (1000.0, 150000.0), (85000.0, 192000.0)
    _add_frame(msp, b0[0], b0[1], b1[0], b1[1], FRAME_LAYER)
    _add_grid(msp, b0[0], b0[1], b1[0], b1[1])
    msp.add_text("屋顶平面布置图", height=800.0, dxfattribs={"layer": TEXT_LAYER, "insert": (40000.0, 152000.0)})

    # 容器内的"其他图幅": 大量轴网特征, 但不带楼层标题。
    # 旧键下, 容器切分出的子块会因为把这些特征一并计入而胜出; 新键下不得顶掉真图框。
    for k in range(6):
        _add_grid(msp, 1000.0 + k * 2000.0, 20000.0, 1000.0 + (k + 1) * 2000.0, 60000.0, n_v=5, n_h=3)

    return doc


def test_complete_frame_beats_container_split():
    views = detect_floor_plan_views(_build_doc(), discipline="arch")
    got = {v["view_id"]: v for v in views}

    assert "F1" in got and "RF" in got, f"两个视图都应被识别, 实际得到 {sorted(got)}"
    for vid in ("F1", "RF"):
        fl = str(got[vid]["frame_layer"])
        assert "split" not in fl.lower(), (
            f"{vid} 的边界应来自完整真图框, 却拿到了容器切分子块 frame_layer={fl!r}; "
            "择优键必须让未切分的完整图框优先于 _split 子块"
        )
        w = got[vid]["width_mm"]
        h = got[vid]["height_mm"]
        assert w <= 100000.0 and h <= 60000.0, (
            f"{vid} 视图 bbox {w:.0f}x{h:.0f} mm 超过单张图框尺度, 说明又并进了其他图幅"
        )

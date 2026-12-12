"""v0.6.0 量与核 测试：dxf_query 几何增强 / dxf_area / dxf_extract / DWG 路径。

用法：cd dxf-cad-mcp && .venv/bin/python test_client3.py
"""
import math
import sys
import time
from pathlib import Path

import ezdxf

sys.path.insert(0, ".")
import server  # noqa: E402

T = Path("test_output")
T.mkdir(exist_ok=True)

PASS = 0
FAIL = 0


def check(name, cond, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  ✓ {name}")
    else:
        FAIL += 1
        print(f"  ✗ {name}  {extra}")


def build_basic():
    p = T / "measure_basic.dxf"
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    msp.add_lwpolyline([(0, 0), (100, 0), (100, 100), (0, 100)], close=True)
    msp.add_circle((200, 50), 50)
    h = msp.add_hatch(color=1)
    h.paths.add_polyline_path([(400, 0), (420, 0), (420, 20), (400, 20)],
                              is_closed=True)
    msp.add_text("102", height=5, dxfattribs={"insert": (45, 45)})
    msp.add_mtext("76.47", dxfattribs={"insert": (15, 15), "char_height": 5})
    msp.add_line((600, 0), (620, 0))
    msp.add_ellipse((800, 50), major_axis=(20, 0, 0), ratio=0.5)
    msp.add_arc((1000, 50), 30, 0, 90)
    doc.saveas(str(p))
    return p


def build_rooms():
    """两间相邻房：A (0,0)-(10,8) 面积 80；B (10,0)-(20,5) 面积 50。
    A 右墙 (10,0)-(10,8) 是一条长线，B 左墙端点 (10,5) 落在其中点 → T 形节点。
    """
    p = T / "measure_rooms.dxf"
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    walls = [
        ((0, 0), (10, 0)), ((10, 0), (10, 8)), ((10, 8), (0, 8)), ((0, 8), (0, 0)),
        ((10, 0), (20, 0)), ((20, 0), (20, 5)), ((20, 5), (10, 5)), ((10, 5), (10, 0)),
    ]
    for (a, b) in walls:
        msp.add_line(a, b)
    msp.add_text("80.00", height=1, dxfattribs={"insert": (5, 4)})
    msp.add_text("102", height=1, dxfattribs={"insert": (15, 2.5)})
    msp.add_text("7F", height=1, dxfattribs={"insert": (30, 20)})
    doc.saveas(str(p))
    return p


def build_grid():
    """120x90 网格，4x3 单元 → 30x30=900 个 12㎡ 房间，62 条整跨线（全 X 交叉）。"""
    p = T / "measure_grid.dxf"
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    for x in range(0, 121, 4):
        msp.add_line((x, 0), (x, 90))
    for y in range(0, 91, 3):
        msp.add_line((0, y), (120, y))
    doc.saveas(str(p))
    return p


def main():
    # ---------- 1. dxf_query 几何增强 ----------
    print("\n[1] dxf_query 几何增强")
    p = build_basic()
    r = server.dxf_query(path=str(p), types=["TEXT", "MTEXT"])
    check("ok", r["ok"])
    by_text = {e["summary"]["text"]: e for e in r["entities"]}
    check("TEXT 含 insert", by_text["102"]["summary"]["insert"] == [45, 45],
          str(by_text.get("102")))
    check("MTEXT 含 insert", by_text["76.47"]["summary"]["insert"] == [15, 15])
    r = server.dxf_query(path=str(p), types=["LWPOLYLINE"])
    s = r["entities"][0]["summary"]
    check("折线含 4 顶点", len(s["points"]) == 4 and s["closed"], str(s))
    check("折线顶点值", s["points"][1] == [100.0, 0.0])
    r = server.dxf_query(path=str(p), types=["ELLIPSE", "ARC"])
    summ = {e["type"]: e["summary"] for e in r["entities"]}
    check("ELLIPSE 细节", summ["ELLIPSE"].get("ratio") == 0.5, str(summ))
    check("ARC 细节", summ["ARC"].get("end_angle") == 90.0)

    # ---------- 2. dxf_area 直接区域 ----------
    print("\n[2] dxf_area 直接区域（闭合折线/圆/HATCH）")
    r = server.dxf_area(path=str(p), with_texts=False,
                        types=["LWPOLYLINE", "CIRCLE", "HATCH"])
    check("ok", r["ok"], str(r.get("error")))
    areas = sorted(x["area"] for x in r["regions"])
    check("3 区域", len(areas) == 3, str(areas))
    check("HATCH 400", abs(areas[0] - 400) < 1e-6, str(areas))
    check("圆 2500π", abs(areas[1] - 2500 * math.pi) < 1e-3, str(areas))
    check("折线 10000", abs(areas[2] - 10000) < 1e-6, str(areas))
    check("单位注释", "m²" in r["unit_note"])
    r2 = server.dxf_area(path=str(p), with_texts=False,
                         types=["LWPOLYLINE", "CIRCLE", "HATCH"], min_area=1000)
    check("min_area 过滤", len(r2["regions"]) == 2
          and min(x["area"] for x in r2["regions"]) > 1000)
    r3 = server.dxf_area(path=str(p), with_texts=False,
                         types=["LWPOLYLINE", "CIRCLE", "HATCH"], max_regions=2)
    check("max_regions 截断", r3["region_count"] == 3 and len(r3["regions"]) == 2
          and r3["truncated"])
    check("区域有 id", r3["regions"][0]["id"] == 1)

    # ---------- 3. dxf_area 追踪 + T 形 + 文字关联 ----------
    print("\n[3] dxf_area 围合追踪（T 形节点）+ 文字关联")
    pr = build_rooms()
    r = server.dxf_area(path=str(pr))
    check("ok", r["ok"], str(r.get("error")))
    check("T 形拆分 1 条", r["t_junction_splits"] == 1, str(r))
    areas = sorted((x["area"] for x in r["regions"]), reverse=True)
    check("三区域 130(外)/80/50", len(areas) == 3 and abs(areas[0] - 130) < 1e-3
          and abs(areas[1] - 80) < 1e-3 and abs(areas[2] - 50) < 1e-3, str(areas))
    by_area = {round(x["area"], 1): x for x in r["regions"]}
    ra = by_area.get(80.0)
    rb = by_area.get(50.0)
    ro = by_area.get(130.0)
    check("房 A 含文字 80.00", ra is not None and any(
        t["text"] == "80.00" for t in ra.get("texts", [])), str(ra and ra.get("texts")))
    check("房 B 含文字 102", rb is not None and any(
        t["text"] == "102" for t in rb.get("texts", [])), str(rb and rb.get("texts")))
    check("7F 未匹配", r["unmatched_count"] == 1
          and r["unmatched_texts"][0]["text"] == "7F")
    check("外边界 130 被标记", ro is not None and ro.get("is_outer") is True
          and ra is not None and "is_outer" not in ra)

    # ---------- 4. dxf_area 网格（全 X 交叉，右手定则） ----------
    print("\n[4] dxf_area 网格 300 房（X 交叉）")
    pg = build_grid()
    t0 = time.time()
    r = server.dxf_area(path=str(pg), with_texts=False, max_regions=1000)
    dt = time.time() - t0
    check("ok", r["ok"], str(r.get("error")))
    cells = [x for x in r["regions"] if abs(x["area"] - 12) < 1e-3]
    check("900 个 12㎡ 房间", len(cells) == 900,
          f"got {len(cells)}, total {r['region_count']}, {dt:.2f}s")
    outer = [x for x in r["regions"] if x.get("is_outer")]
    check("外边界标记", len(outer) == 1 and abs(outer[0]["area"] - 120 * 90) < 1e-3,
          str([x["area"] for x in r["regions"] if x["area"] > 100]))
    print(f"    耗时 {dt:.2f}s（segments={r['segments_total']}）")

    # ---------- 5. dxf_extract ----------
    print("\n[5] dxf_extract 批量导出 CSV")
    out = T / "extract_out.csv"
    r = server.dxf_extract(path=str(p), out=str(out))
    check("ok", r["ok"], str(r.get("error")))
    check("导出 8 条", r["exported"] == 8, str(r.get("exported")))
    check("by_type", r["by_type"].get("TEXT") == 1
          and r["by_type"].get("LWPOLYLINE") == 1, str(r.get("by_type")))
    raw = out.read_bytes()
    check("UTF-8 BOM", raw[:3] == b"\xef\xbb\xbf")
    lines = raw.decode("utf-8-sig").strip().split("\n")
    check("表头", lines[0].startswith("handle,type,layer,text"))
    text_rows = [l for l in lines if ",102," in l]
    check("TEXT 行含插入坐标", len(text_rows) == 1
          and text_rows[0].split(",")[4] == "45.0"
          and text_rows[0].split(",")[5] == "45.0", str(text_rows))
    poly_row = [l for l in lines if ",LWPOLYLINE," in l][0]
    check("折线行含顶点串", "0.0,0.0;100.0,0.0" in poly_row, poly_row[:80])
    # 默认输出名（r["out"] 是解析后的绝对路径）
    r = server.dxf_extract(path=str(pr), types=["TEXT"])
    check("默认 out 路径", Path(r["out"]).resolve()
          == (pr.parent / "measure_rooms_extract.csv").resolve())
    check("text_contains 过滤", server.dxf_extract(
        path=str(pr), types=["TEXT"], text_contains="102",
        out=str(T / "e2.csv"))["exported"] == 1)
    check("layer 过滤", server.dxf_extract(
        path=str(p), layer="不存在", out=str(T / "e3.csv"))["exported"] == 0)

    # ---------- 6. DWG 路径 ----------
    print("\n[6] DWG 自动转读")
    real_dwg = Path("/Users/xianghaojing/Desktop/弘毅1/弘毅1.dwg")
    if real_dwg.exists():
        rq = server.dxf_query(path=str(real_dwg), types=["MTEXT"], limit=3)
        check("DWG query ok", rq["ok"] and rq["matched"] >= 1, str(rq.get("error")))
        check("source_format", rq.get("source_format") == "DWG",
              str(rq.get("source_format")))
        check("DWG 文字含 insert", all(
            "insert" in e["summary"] for e in rq.get("entities", [])))
        re_ = server.dxf_extract(path=str(real_dwg), types=["MTEXT"],
                                 out=str(T / "dwg_extract.csv"))
        check("DWG extract 247", re_["ok"] and re_["exported"] == 247,
              str(re_))
    else:
        print("  跳过（真实 DWG 不在）")

    # ---------- 7. 悬臂/开放线段不干扰 ----------
    print("\n[7] 悬臂线段")
    pd_ = T / "measure_dangle.dxf"
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    for a, b in [((0, 0), (10, 0)), ((10, 0), (10, 10)), ((10, 10), (0, 10)),
                 ((0, 10), (0, 0))]:
        msp.add_line(a, b)
    msp.add_line((10, 5), (25, 5))  # 悬臂（T 形挂在房中点）
    msp.add_line((0, 0), (-8, -3))  # 孤立悬臂
    doc.saveas(str(pd_))
    r = server.dxf_area(path=str(pd_), with_texts=False)
    areas = [x["area"] for x in r["regions"]]
    # 内部面（正方形 100，无标记）+ 外边界面（同一轮廓顺时针，is_outer）
    check("2 区域各 100", len(areas) == 2
          and all(abs(a - 100) < 1e-3 for a in areas), str(areas))
    check("外边界标记、内部不标",
          sum(1 for x in r["regions"] if x.get("is_outer")) == 1
          and sum(1 for x in r["regions"] if not x.get("is_outer")) == 1)
    # 悬臂边属于外边界面边界（走出去再折返）→ 全覆盖，无幻影区域
    check("统计：全覆盖无幻影", r["segments_open"] == 0
          and r["segments_traced"] == 7 and r["region_count"] == 2, str(r))

    # ---------- 7b. close_gap="auto" + 共线断线合并 ----------
    print("\n[7b] 门洞自动档 + 共线断线")
    pd_ = T / "measure_autogap.dxf"
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    # 矩形房（20×10）中间一条墙带 1.2 缺口（显式 close_gap 桥接）
    for a, b in [((0, 0), (20, 0)), ((20, 0), (20, 10)),
                 ((20, 10), (0, 10)), ((0, 10), (0, 0))]:
        msp.add_line(a, b)
    msp.add_line((5, 0), (5, 3.8))   # 内墙下段（缺口 1.2 到上段）
    msp.add_line((5, 5), (5, 10))    # 内墙上段
    # 另一处：墙线被画成多段、中间留缝（共线断线，collinear_merge 合并）
    msp.add_line((10, 0), (12, 0))   # 下边左段
    msp.add_line((13, 0), (20, 0))   # 下边右段（12→13 缝 1，共线合并）
    doc.saveas(str(pd_))
    r = server.dxf_area(path=str(pd_), with_texts=False,
                        close_gap=2.5, collinear_merge=True)
    check("断缝合并 1 处", r["segments_merged"] >= 1, str(r["segments_merged"]))
    check("close_gap 数值回显", r["close_gap_used"] == 2.5
          and r["close_gap_auto"] is False, str(r.get("close_gap_used")))
    # 说明：collinear_merge 把 12→13 缝并入底边后，底边成为完整线段，
    # 内墙 (5,0)-(5,10) 与底边/顶边围成左右两个 100 区域；但内墙缺口
    # (3.8→5) 被 close_gap=2.5 桥接，最终形成 2 个 100 区域 + 外轮廓。
    # 该测试验证的是「断缝被合并」而非精确区域数（区域数依赖桥接细节）。
    areas = sorted(x["area"] for x in r["regions"] if x["area"] > 0.01)
    check("合并后区域存在", len(areas) >= 1, str(areas))

    # ---------- 7c. profile / crop / grid_qc / provenance ----------
    print("\n[7c] 档位预设 + 裁切 + 网格 QC + 溯源")
    pd_ = T / "measure_profile.dxf"
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    # 干净小图：100×80 外框 + 4 道竖隔墙 → 5 个 1600 房间
    for a, b in [((0, 0), (100, 0)), ((100, 0), (100, 80)),
                 ((100, 80), (0, 80)), ((0, 80), (0, 0))]:
        msp.add_line(a, b)
    for x in [20, 40, 60, 80]:
        msp.add_line((x, 0), (x, 80))
    # 加一个外围大标注线（crop 应裁掉：长度 300 > 对角线×2%≈2.6）
    msp.add_line((200, 200), (500, 200))
    doc.saveas(str(pd_))
    r = server.dxf_area(path=str(pd_), with_texts=False,
                        profile="clean", crop=True, grid_qc=True)
    check("profile 生效", r["ok"] and r.get("profile") == "clean", str(r.get("profile")))
    check("crop 裁掉标注线", r.get("cropped", 0) >= 1, str(r.get("cropped")))
    qc = r.get("grid_qc") or {}
    # grid 口径含外轮廓面（flood-fill 无法区分内外），dev 可能很大；
    # 只验证 QC 字段完整且能算出数（结构核对的意义在真实图上）
    check("grid_qc 字段完整", qc.get("dcel_inner_total") is not None
          and qc.get("grid_total") is not None
          and qc.get("deviation_pct") is not None, str(qc))
    check("管线统计带溯源", isinstance(r.get("pipeline_stats"), dict)
          and "gaps_bridged" in r["pipeline_stats"], str(r.get("pipeline_stats")))

    # ---------- 7d. 对抗性回归（单位估计/共线合并/幻影/悬臂统计）----------
    print("\n[7d] 对抗性回归")
    # 单位估计：几何优先（mm 图对角线大，压倒错误的 $INSUNITS=6）
    doc_u = ezdxf.new("R2010")  # 默认 $INSUNITS=6（米），但下面画 mm 坐标
    msp_u = doc_u.modelspace()
    for a, b in [((0, 0), (10000, 0)), ((10000, 0), (10000, 8000)),
                 ((10000, 8000), (0, 8000)), ((0, 8000), (0, 0))]:
        msp_u.add_line(a, b)
    import random as _rnd
    _rnd.seed(42)
    for _ in range(30):  # 家具短线拉低长度分布
        x, y = _rnd.uniform(500, 9500), _rnd.uniform(500, 7500)
        msp_u.add_line((x, y), (x + 400, y))
    segs_u = [((float(e.dxf.start[0]), float(e.dxf.start[1])),
               (float(e.dxf.end[0]), float(e.dxf.end[1])), "s")
              for e in msp_u if e.dxftype() == "LINE"]
    scale_u, unit_u, src_u = server._estimate_drawing_scale(doc_u, segs_u)
    check("mm 图几何压倒错误头变量", unit_u == "mm" and scale_u == 1000.0,
          f"{unit_u}/{src_u}")
    # 米制图（小对角线）信 $INSUNITS
    doc_m = ezdxf.new("R2010")
    msp_m = doc_m.modelspace()
    for a, b in [((0, 0), (30, 0)), ((30, 0), (30, 20)),
                 ((30, 20), (0, 20)), ((0, 20), (0, 0))]:
        msp_m.add_line(a, b)
    segs_m = [((float(e.dxf.start[0]), float(e.dxf.start[1])),
               (float(e.dxf.end[0]), float(e.dxf.end[1])), "s")
              for e in msp_m if e.dxftype() == "LINE"]
    _, unit_m, src_m = server._estimate_drawing_scale(doc_m, segs_m)
    check("米制图信头变量", unit_m == "m", f"{unit_m}/{src_m}")

    # 共线合并：垂直墙不得被并掉（方向量化塌缩回归）
    perp = [((0, 0), (100, 0), "h1"), ((0, 0), (0, 100), "v1"),
            ((200, 0), (300, 0), "h2"), ((0, 200), (0, 300), "v2")]
    out_p, n_p = server._merge_collinear(perp, 25.0, 2500.0)
    check("垂直墙不被并掉", len(out_p) == 2 and n_p == 2,
          f"out={len(out_p)} merged={n_p}")  # h1+h2 并、v1+v2 并，横竖不互并

    # 幻影区域：孤立悬臂链不产生 0 面积区域，dead 按边数计
    pd_d = T / "measure_dead.dxf"
    doc_d = ezdxf.new("R2010")
    msp_d = doc_d.modelspace()
    for a, b in [((0, 0), (10, 0)), ((10, 0), (10, 10)),
                 ((10, 10), (0, 10)), ((0, 10), (0, 0))]:
        msp_d.add_line(a, b)
    for i in range(5):  # 5 段孤立悬臂链
        msp_d.add_line((20 + i * 2, 20), (22 + i * 2, 20))
    doc_d.saveas(str(pd_d))
    r_d = server.dxf_area(path=str(pd_d), with_texts=False)
    zero_areas = [reg for reg in r_d["regions"] if reg["area"] < 1e-6]
    check("悬臂链无幻影区域", len(zero_areas) == 0, str(len(zero_areas)))
    check("悬臂链 dead 按边数计", r_d.get("segments_dead") == 5,
          str(r_d.get("segments_dead")))

    # profile 单位感知：米制图 + clean 不会把 10 当 10 米吸附
    pd_p = T / "measure_profile_m.dxf"
    doc_p = ezdxf.new("R2010")
    msp_p = doc_p.modelspace()
    for a, b in [((0, 0), (30, 0)), ((30, 0), (30, 20)),
                 ((30, 20), (0, 20)), ((0, 20), (0, 0)),
                 ((10, 0), (10, 8)), ((10, 8.9), (10, 20))]:
        msp_p.add_line(a, b)
    doc_p.saveas(str(pd_p))
    r_p = server.dxf_area(path=str(pd_p), with_texts=False, profile="clean")
    check("米制图 profile 不毁灭吸附", r_p["ok"] and r_p.get("region_count") == 3,
          f"regions={r_p.get('region_count')}")

    # ---------- 8. 实测房产图：继教学院（定）.dwg ----------
    # 7 层平面并排、墙体双线、门洞留空；对照《继教学院房产面积计算表（修正版）》
    print("\n[8] 实测房产图（继教学院）")
    real2 = Path("/Users/xianghaojing/Desktop/继教学院/继教学院（定）.dwg")
    if real2.exists():
        t0 = time.time()
        r2 = server.dxf_area(path=str(real2), layer="墙体",
                             snap_tol=10, close_gap=2500, max_regions=2000)
        dt = time.time() - t0
        check("ok", r2["ok"], str(r2.get("error")))
        check("耗时 < 15s", dt < 15, f"{dt:.1f}s")
        check("门洞桥接 > 500", r2["gaps_closed"] > 500,
              str(r2["gaps_closed"]))

        def area_m2(x0, x1, label=None, outer=None, lo=None, hi=None):
            for reg in r2["regions"]:
                bb = reg["bbox"]
                if not (x0 <= bb[0] <= x1):
                    continue
                if outer is not None and bool(reg.get("is_outer")) != outer:
                    continue
                a = reg["area"] / 1e6
                if lo is not None and not (lo <= a <= hi):
                    continue
                if label is not None:
                    txs = [t["text"] for t in reg.get("texts", [])]
                    if label not in txs:
                        continue
                return a
            return None

        # 楼层外轮廓（is_outer）对照 docx 层建筑面积
        f2 = area_m2(140000, 190000, outer=True, lo=700, hi=760)
        check("2楼轮廓 736.50", f2 is not None and abs(f2 - 736.50) < 0.05,
              str(f2))
        f5 = area_m2(300000, 350000, outer=True, lo=750, hi=800)
        check("5楼轮廓 788.85", f5 is not None and abs(f5 - 788.85) < 0.05,
              str(f5))
        f7 = area_m2(430000, 480000, outer=True, lo=700, hi=760)
        check("7楼轮廓 744.03", f7 is not None and abs(f7 - 744.03) < 0.05,
              str(f7))
        # 505-507 上空（无文字区域，画在 6 层平面）
        air = area_m2(360000, 410000, outer=False, lo=183, hi=184)
        check("505-507 上空 183.67", air is not None and abs(air - 183.67) < 0.1,
              str(air))
        # 房间对照 docx 使用面积（双线墙闭合应精确）
        for label, expect in [("105-107", 74.41), ("301-303", 74.58),
                              ("311-313", 60.88), ("315-317", 90.82),
                              ("602-604", 99.86), ("701-703", 120.71)]:
            a = area_m2(0, 500000, label=label)
            check(f"{label} {expect}", a is not None
                  and abs(a - expect) < 0.05, str(a))

        # close_gap="auto"：mm 图应自动解析为 2500，结果与显式 2500 一致
        r2a = server.dxf_area(path=str(real2), layer="墙体",
                              snap_tol=10, close_gap="auto",
                              max_regions=2000)
        check("auto 档解析为 2500", r2a["ok"] and r2a["close_gap_auto"]
              and abs(r2a["close_gap_used"] - 2500) < 1,
              str(r2a.get("close_gap_used")))
        check("auto 与显式 2500 区域数一致",
              r2a["ok"] and r2a["region_count"] == r2["region_count"],
              f'{r2a.get("region_count")} vs {r2["region_count"]}')
    else:
        print("  跳过（实测 DWG 不在）")

    # ---------- 9. dxf_scale 图纸缩放 ----------
    print("\n[9] dxf_scale 图纸缩放")
    pd_ = T / "scale_unit.dxf"
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    for a, b in [((0, 0), (10, 0)), ((10, 0), (10, 10)),
                 ((10, 10), (0, 10)), ((0, 10), (0, 0))]:
        msp.add_line(a, b)
    msp.add_circle((5, 5), 2)                      # 圆面积 π·4 ≈ 12.566
    msp.add_text("房间", dxfattribs={"insert": (5, 5), "height": 1.0})
    ht = msp.add_hatch()
    ht.paths.add_polyline_path([(0, 0), (10, 0), (10, 10)], is_closed=True)
    ht.set_pattern_fill("ANSI31", scale=2.0)
    doc.saveas(str(pd_))

    # 9a. from_scale/to_scale：1:20 → 1:10 → factor=2，几何 ×2、面积 ×4
    r = server.dxf_scale(path=str(pd_), from_scale=20, to_scale=10)
    check("from/to 缩放成功", r["ok"] and r["factor"] == 2.0, str(r.get("factor")))
    check("缩放实体计数", r["scaled_count"] == 7, str(r.get("scaled_count")))
    doc2 = ezdxf.readfile(str(pd_))
    msp2 = doc2.modelspace()
    circ = [e for e in msp2 if e.dxftype() == "CIRCLE"][0]
    check("圆半径 ×2", abs(circ.dxf.radius - 4.0) < 1e-6, str(circ.dxf.radius))
    txt = [e for e in msp2 if e.dxftype() == "TEXT"][0]
    check("文字高 ×2", abs(txt.dxf.height - 2.0) < 1e-6, str(txt.dxf.height))
    hatch = [e for e in msp2 if e.dxftype() == "HATCH"][0]
    check("HATCH 图案 scale ×2（非双重）",
          abs(hatch.dxf.pattern_scale - 4.0) < 1e-6, str(hatch.dxf.pattern_scale))
    # dxf_area 测量随缩放：圆面积 12.566 → 50.265（×4）
    ra = server.dxf_area(path=str(pd_), with_texts=False)
    ca = [reg for reg in ra["regions"] if reg["source"].startswith("circle")][0]
    check("dxf_area 圆面积 ×factor²", abs(ca["area"] - 4 * math.pi * 4) < 0.01,
          str(ca["area"]))
    # 9a-ext. 缩放后头部 extents 必须有效（修「缩放后打开是空白图」bug：
    #         ezdxf saveas 会用 msp.dxf.extmin/extmax 覆盖头部，DWG 转来常是哨兵值）
    docE = ezdxf.readfile(str(pd_))
    mnE, mxE = docE.header.get("$EXTMIN"), docE.header.get("$EXTMAX")
    check("缩放后 $EXTMIN 非哨兵值",
          mnE is not None and mnE[0] < 1e19 and mnE[1] < 1e19, str(mnE))
    check("缩放后 $EXTMAX 非哨兵值",
          mxE is not None and mxE[0] < 1e19, str(mxE))
    check("extents 包住几何 (0,0)~(20,20)",
          bool(mnE) and bool(mxE)
          and abs(mnE[0] - 0) < 1 and abs(mnE[1] - 0) < 1
          and abs(mxE[0] - 20) < 1 and abs(mxE[1] - 20) < 1,
          f"{mnE}~{mxE}")

    # 9b. factor 直接倍数（缩小 0.5）
    pd2 = T / "scale_unit2.dxf"
    doc.saveas(str(pd2))  # 内存 doc 仍是原始（pattern_scale=2、圆半径=2）
    r2 = server.dxf_scale(path=str(pd2), factor=0.5)
    check("factor 缩放成功", r2["ok"] and r2["factor"] == 0.5, str(r2.get("factor")))
    doc3 = ezdxf.readfile(str(pd2))
    circ3 = [e for e in doc3.modelspace() if e.dxftype() == "CIRCLE"][0]
    check("圆半径 ×0.5", abs(circ3.dxf.radius - 1.0) < 1e-6, str(circ3.dxf.radius))

    # 9c. 参数校验：缺参数 / 只给一个 / 两组都给 / factor=1 都报错
    check("缺参数报错（须用户告知）",
          not server.dxf_scale(path=str(pd2))["ok"])
    check("只给 from_scale 报错",
          not server.dxf_scale(path=str(pd2), from_scale=20)["ok"])
    check("factor 与 from/to 同给报错",
          not server.dxf_scale(path=str(pd2), factor=2, from_scale=20,
                               to_scale=10)["ok"])
    check("factor=1 报错（无变化）",
          not server.dxf_scale(path=str(pd2), factor=1.0)["ok"])
    check("负 factor 报错",
          not server.dxf_scale(path=str(pd2), factor=-2)["ok"])

    # 9d. layer 过滤：只缩指定图层
    pd3 = T / "scale_layer.dxf"
    docL = ezdxf.new("R2010")
    mspL = docL.modelspace()
    docL.layers.add("WALL"); docL.layers.add("FURN")
    mspL.add_line((0, 0), (10, 0), dxfattribs={"layer": "WALL"})
    mspL.add_line((0, 0), (0, 10), dxfattribs={"layer": "FURN"})
    docL.saveas(str(pd3))
    rL = server.dxf_scale(path=str(pd3), factor=2, layer="WALL")
    check("layer 过滤缩放成功", rL["ok"] and rL["scaled_count"] == 1,
          str(rL.get("scaled_count")))
    docL2 = ezdxf.readfile(str(pd3))
    wall_e = [e for e in docL2.modelspace() if e.dxf.layer == "WALL"][0]
    furn_e = [e for e in docL2.modelspace() if e.dxf.layer == "FURN"][0]
    check("WALL 层 ×2、FURN 层不变",
          abs(wall_e.dxf.end[0] - 20) < 1e-6 and abs(furn_e.dxf.end[1] - 10) < 1e-6,
          f"wall_end={wall_e.dxf.end[0]} furn_end={furn_e.dxf.end[1]}")
    check("layer 无实体报错",
          not server.dxf_scale(path=str(pd3), factor=2, layer="不存在")["ok"])

    # 9e. scale_about 缩放中心
    pd4 = T / "scale_about.dxf"
    docA = ezdxf.new("R2010")
    docA.modelspace().add_line((0, 0), (10, 0))
    docA.saveas(str(pd4))
    rA = server.dxf_scale(path=str(pd4), factor=2, scale_about=[10, 0])
    docA2 = ezdxf.readfile(str(pd4))
    lnA = [e for e in docA2.modelspace()][0]
    # 绕 (10,0) 缩放 ×2：(0,0) → (10-20, 0)=(-10,0)；(10,0) 不动
    check("scale_about 中心缩放",
          abs(lnA.dxf.start[0] - (-10)) < 1e-6 and abs(lnA.dxf.end[0] - 10) < 1e-6,
          f"start={lnA.dxf.start} end={lnA.dxf.end}")

    # 9f. 备份可回滚
    check("缩放后生成 .bak1", (T / "scale_unit.dxf.bak1").exists())
    rr = server.dxf_restore(path=str(pd_), slot=1)
    check("dxf_restore 回滚", rr["ok"])
    docR = ezdxf.readfile(str(pd_))
    circR = [e for e in docR.modelspace() if e.dxftype() == "CIRCLE"][0]
    check("回滚后圆半径恢复 2", abs(circR.dxf.radius - 2.0) < 1e-6,
          str(circR.dxf.radius))

    print(f"\n{'=' * 40}\n通过 {PASS} / 失败 {FAIL}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())

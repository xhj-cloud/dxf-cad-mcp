#!/usr/bin/env python3
"""把图纸重建成干净的 ezdxf.new R2010 文档（不复用 LibreDWG/ezdxf 二次保存的容器），
复制图层/文字样式/块定义/模型空间几何，对齐 extents/limits，供 AutoCAD 稳定打开。"""
import sys
import ezdxf
from ezdxf import bbox

SKIP_REPORT = {}

def _attribs(e):
    at = {"layer": e.dxf.layer}
    try:
        if e.dxf.color != 256:
            at["color"] = e.dxf.color
        if e.dxf.linetype != "BYLAYER":
            at["linetype"] = e.dxf.linetype
    except Exception:
        pass
    return at

def copy_entity(se, dst):
    t = se.dxftype()
    at = _attribs(se)
    try:
        if t == "LINE":
            return dst.add_line(se.dxf.start, se.dxf.end, dxfattribs=at)
        if t == "LWPOLYLINE":
            pts = [(p[0], p[1]) for p in se.get_points("xy")]
            ne = dst.add_lwpolyline(pts, dxfattribs=at)
            ne.closed = se.closed
            try:
                if se.dxf.const_width:
                    ne.dxf.const_width = se.dxf.const_width
            except Exception:
                pass
            return ne
        if t == "CIRCLE":
            return dst.add_circle(se.dxf.center, se.dxf.radius, dxfattribs=at)
        if t == "ARC":
            return dst.add_arc(se.dxf.center, se.dxf.radius,
                               se.dxf.start_angle, se.dxf.end_angle, dxfattribs=at)
        if t == "POINT":
            return dst.add_point(se.dxf.location, dxfattribs=at)
        if t == "TEXT":
            at.update(height=se.dxf.height, style=se.dxf.style,
                      insert=se.dxf.insert, rotation=se.dxf.rotation)
            return dst.add_text(se.dxf.text, dxfattribs=at)
        if t == "MTEXT":
            at.update(char_height=se.dxf.char_height, style=se.dxf.style,
                      insert=se.dxf.insert, rotation=se.dxf.rotation)
            ne = dst.add_mtext(se.text, dxfattribs=at)
            try:
                if se.dxf.width:
                    ne.dxf.width = se.dxf.width
            except Exception:
                pass
            return ne
        if t == "INSERT":
            at.update(xscale=se.dxf.xscale, yscale=se.dxf.yscale,
                      rotation=se.dxf.rotation)
            return dst.add_blockref(se.dxf.name, se.dxf.insert, dxfattribs=at)
        if t == "SPLINE":
            try:
                fp = [(p[0], p[1]) for p in se.fit_points]
            except Exception:
                fp = []
            if len(fp) >= 2:
                return dst.add_spline(fit_points=fp, dxfattribs=at)
            try:
                cp = [(p[0], p[1]) for p in se.control_points]
            except Exception:
                cp = []
            if len(cp) >= 2:
                ne = dst.add_spline(degree=getattr(se.dxf, "degree", 3) or 3,
                                    dxfattribs=at)
                ne.control_points = [(p[0], p[1], 0.0) for p in cp]
                return ne
            return None
        if t == "ATTDEF":
            at.update(height=se.dxf.height, style=se.dxf.style,
                      insert=se.dxf.insert)
            return dst.add_attdef(se.dxf.text, insert=se.dxf.insert, dxfattribs=at)
        if t == "HATCH":
            ne = dst.add_hatch(dxfattribs=at)
            for path in se.paths:
                try:
                    verts = [(v[0], v[1]) for v in path.vertices]
                    if len(verts) >= 2:
                        ne.paths.add_polyline_path(verts, is_closed=getattr(path, "is_closed", True))
                except Exception:
                    pass
            try:
                if se.pattern_name and se.pattern_name != "SOLID":
                    ne.set_pattern_fill(se.pattern_name, scale=se.dxf.pattern_scale or 1.0,
                                        angle=se.dxf.pattern_angle or 0.0)
                else:
                    ne.set_solid_fill(color=se.dxf.color if se.dxf.color != 256 else 7)
            except Exception:
                pass
            return ne
    except Exception as ex:
        SKIP_REPORT[t] = SKIP_REPORT.get(t, 0) + 1
        return None
    SKIP_REPORT[t] = SKIP_REPORT.get(t, 0) + 1
    return None

def rebuild(src_path, dst_path, version="AC1024"):
    src = ezdxf.readfile(src_path)
    nd = ezdxf.new(version)
    # 图层
    for l in src.layers:
        if l.dxf.name in nd.layers:
            continue
        try:
            nd.layers.add(l.dxf.name, dxfattribs={"color": l.dxf.color})
        except Exception:
            nd.layers.add(l.dxf.name)
    # 文字样式（中文字体关键）
    for s in src.styles:
        if s.dxf.name in nd.styles:
            continue
        try:
            nd.styles.add(s.dxf.name, font=s.dxf.font)
        except Exception:
            try:
                nd.styles.add(s.dxf.name, font="simsun.ttc")
            except Exception:
                pass
    # 块定义
    for b in src.blocks:
        if b.name.startswith("*"):
            continue
        try:
            nb = nd.blocks.new(b.name)
            for se in b:
                copy_entity(se, nb)
        except Exception:
            SKIP_REPORT["BLOCK:" + b.name] = 1
    # 模型空间
    nmsp = nd.modelspace()
    for se in src.modelspace():
        copy_entity(se, nmsp)
    # extents / limits 对齐
    bb = bbox.extents(nmsp, fast=True)
    if bb is not None:
        lo = (bb.extmin.x, bb.extmin.y, 0.0); hi = (bb.extmax.x, bb.extmax.y, 0.0)
        nmsp.dxf.extmin, nmsp.dxf.extmax = lo, hi
        nd.header["$EXTMIN"], nd.header["$EXTMAX"] = lo, hi
        nmsp.dxf.limmin = (bb.extmin.x, bb.extmin.y); nmsp.dxf.limmax = (bb.extmax.x, bb.extmax.y)
        nd.header["$LIMMIN"] = (bb.extmin.x, bb.extmin.y); nd.header["$LIMMAX"] = (bb.extmax.x, bb.extmax.y)
    nd.saveas(dst_path)
    return nd

if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    ver = sys.argv[3] if len(sys.argv) > 3 else "AC1024"
    nd = rebuild(src, dst, ver)
    n = len(list(nd.modelspace()))
    print(f"重建完成: {dst} 版本={nd.dxfversion} 模型空间实体={n}")
    if SKIP_REPORT:
        print("跳过/失败类型:", SKIP_REPORT)
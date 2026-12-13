#!/usr/bin/env python3
"""DXF → DWG 带中文（GBK/ANSI_936）转换，附回读校验。

背景：LibreDWG 的 `dxf2dwg` 不做代码页转换、直接字节拷贝 DXF 文本进 DWG。
喂 UTF-8 的 DXF 会得到"字节是 UTF-8、声明却是 GBK 代码页"的 DWG，
AutoCAD 按 GBK 读 → `呼高` 变 `鍛奸珮` 式乱码。

配方（让输入代码页 == DWG 目标代码页）：
  1. ezdxf 读入中文正确的 DXF；
  2. `dxfversion="AC1015"`(R2000) + `$DWGCODEPAGE="ANSI_936"`；
  3. `saveas(tmp.dxf, encoding="cp936")` 写 GBK 字节；
  4. `dxf2dwg --as r2000` → 中文正确的 DWG。

LibreDWG 真正可写的 DWG 版本只有 r12/r14/r2000/r2004
（r2010/r2018 在 planned 列表、产出损坏缺 EOF；r12 转不动现代 DXF），默认 r2000。

校验：转换后用 `dwg2dxf` 回读，对比源/回读的模型空间实体数与中文 TEXT 条数。

用法：
    python dxf2dwg_cn.py 图纸.dxf [图纸2.dxf ...] -o 输出目录 [--as r2000] [--no-verify]
    python dxf2dwg_cn.py 目录/ -o 输出目录        # 目录=转换其中全部 .dxf（不递归）
依赖：ezdxf（本仓库 venv）、PATH 上的 LibreDWG 命令 dxf2dwg / dwg2dxf。
"""
import argparse
import glob
import os
import shutil
import subprocess
import sys
import tempfile
from collections import Counter

import ezdxf

# LibreDWG 实际可写的 DWG 版本
DWG_VERSIONS = ("r12", "r14", "r2000", "r2004")


def gbk_intermediate(src: str, dst: str) -> None:
    """把源 DXF 重存为 R2000 + ANSI_936 代码页 + cp936 字节的中间 DXF。"""
    d = ezdxf.readfile(src)
    d.dxfversion = "AC1015"
    d.header["$DWGCODEPAGE"] = "ANSI_936"
    d.saveas(dst, encoding="cp936")


def stats(path: str):
    """模型空间实体总数 + 含中文的 TEXT 条数。"""
    m = ezdxf.readfile(path).modelspace()
    c = Counter(e.dxftype() for e in m)
    cjk = sum(1 for e in m if e.dxftype() == "TEXT"
              and any("一" <= ch <= "鿿" for ch in e.dxf.text))
    return sum(c.values()), cjk


def convert_one(src: str, outdir: str, as_ver: str, verify: bool, tmpdir: str) -> bool:
    name = os.path.splitext(os.path.basename(src))[0]
    gbk = os.path.join(tmpdir, name + ".gbk.dxf")
    dwg = os.path.join(outdir, name + ".dwg")
    gbk_intermediate(src, gbk)
    # -y 必需：dxf2dwg 默认不覆盖已存在的输出文件（exit 1 且不写）
    r = subprocess.run(["dxf2dwg", "-y", "--as", as_ver, "-o", dwg, gbk],
                       capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(dwg):
        print(f"  [失败] {name}: dxf2dwg exit={r.returncode} {r.stderr.strip()[:200]}")
        return False
    if verify:
        rt = os.path.join(tmpdir, name + ".rt.dxf")
        subprocess.run(["dwg2dxf", "-o", rt, dwg], capture_output=True, text=True)
        s, t = stats(src), stats(rt)
        if s == t:
            print(f"  [OK ] {name}: 源{s} 回读{t} -> {os.path.basename(dwg)}")
            return True
        print(f"  [BAD] {name}: 源{s} 回读{t} -> {os.path.basename(dwg)}")
        return False
    print(f"  [ok ] {name} -> {dwg}")
    return True


def main():
    ap = argparse.ArgumentParser(description="DXF→DWG 带中文(GBK)转换 + 回读校验")
    ap.add_argument("inputs", nargs="+", help="DXF 文件或目录（目录=其中全部 .dxf，不递归）")
    ap.add_argument("-o", "--outdir", required=True, help="DWG 输出目录")
    ap.add_argument("--as", dest="as_ver", default="r2000", choices=DWG_VERSIONS,
                    help="目标 DWG 版本（默认 r2000）")
    ap.add_argument("--no-verify", action="store_true", help="跳过回读校验")
    a = ap.parse_args()

    files = []
    for p in a.inputs:
        if os.path.isdir(p):
            files += sorted(glob.glob(os.path.join(p, "*.dxf")))
        else:
            files.append(p)
    if not files:
        print("没有找到 DXF 文件")
        return 1

    os.makedirs(a.outdir, exist_ok=True)
    tmpdir = tempfile.mkdtemp(prefix="dxf2dwg_cn_")
    try:
        bad = 0
        for f in files:
            if not convert_one(f, a.outdir, a.as_ver, not a.no_verify, tmpdir):
                bad += 1
        print(f"完成: {len(files) - bad}/{len(files)} 成功 -> {a.outdir}")
        return 1 if bad else 0
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())

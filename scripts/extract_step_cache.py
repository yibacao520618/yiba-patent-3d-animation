# -*- coding: utf-8 -*-
"""一次性解析 STEP/XCAF 装配树，缓存唯一零件三角网格与实例索引。

用法：
  python extract_step_cache.py --src model.step --out work_dir [--deflection 2.5] [--angular 0.55]

产物：
  <out>/index.jsonl      每个装配实例的 path/name/bbox/体积/世界变换/唯一零件键
  <out>/parts_cache/*.npz  每个唯一零件的局部坐标 v 与三角索引 t

依赖：OCP (conda-forge occt / cadquery-ocp)、numpy。
"""
import argparse
import hashlib
import io
import json
import os
import sys
import time

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
import numpy as np
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.TDocStd import TDocStd_Document
from OCP.TCollection import TCollection_ExtendedString
from OCP.XCAFDoc import XCAFDoc_DocumentTool
from OCP.collections import Sequence_TDF_Label as Seq
from OCP.TDF import TDF_Label
from OCP.TDataStd import TDataStd_Name
from OCP.TopLoc import TopLoc_Location
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.TopExp import TopExp_Explorer
from OCP.TopAbs import TopAbs_FACE
from OCP.TopoDS import TopoDS
from OCP.BRep import BRep_Tool
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps

DEFAULT_SKIP_KW = (
    "螺钉", "螺栓", "螺母", "垫圈", "挡圈", "销轴", "圆柱销", "锥形销", "平键", "开口销",
    "弹簧", "扎带", "堵头", "接头", "传感器", "光电", "开关", "相机", "摄像头",
    "贴纸", "贴膜", "滤网", "防尘网", "线槽", "拖链", "线缆", "插头", "接口", "风扇",
    "LED", "磁铁", "垫片", "惰轮", "同步轮", "皮带", "DETAIL", "SOCKET_HEAD",
)


def nm(label):
    a = TDataStd_Name()
    if label.FindAttribute(TDataStd_Name.GetID_s(), a):
        return a.Get().ToExtString()
    return ""


def bbox(shape, acc):
    sh2 = shape.Moved(acc)
    b = Bnd_Box()
    BRepBndLib.Add_s(sh2, b, False)
    if b.IsVoid():
        return None
    return [round(b.GetXMin(), 1), round(b.GetYMin(), 1), round(b.GetZMin(), 1),
            round(b.GetXMax(), 1), round(b.GetYMax(), 1), round(b.GetZMax(), 1)]


def vol_of(shape):
    gp = GProp_GProps()
    try:
        BRepGProp.VolumeProperties_s(shape, gp)
        return round(gp.Mass(), 1)
    except Exception:
        return 0.0


def triangulate(shape):
    ex = TopExp_Explorer(shape, TopAbs_FACE)
    verts, idx = [], []
    while ex.More():
        face = TopoDS.Face(ex.Current())
        loc = TopLoc_Location()
        tri = BRep_Tool.Triangulation_s(face, loc)
        if tri is not None:
            M = loc.Transformation()
            base = len(verts)
            for k in range(1, tri.NbNodes() + 1):
                p = tri.Node(k).Transformed(M)
                verts.append((p.X(), p.Y(), p.Z()))
            rev = (face.Orientation() == 1)
            for k in range(1, tri.NbTriangles() + 1):
                a, b, c = tri.Triangle(k).Get()
                idx.append((base + c - 1, base + b - 1, base + a - 1) if rev
                           else (base + a - 1, base + b - 1, base + c - 1))
        ex.Next()
    return np.array(verts, dtype=np.float32), np.array(idx, dtype=np.uint32)


def tf(acc):
    T = acc.Transformation()
    M = np.array([[T.Value(i, j) for j in range(1, 4)] for i in range(1, 4)], dtype=np.float64)
    tv = np.array([T.Value(1, 4), T.Value(2, 4), T.Value(3, 4)], dtype=np.float64)
    return M, tv


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, help="输入 STEP 文件路径")
    ap.add_argument("--out", required=True, help="工作目录（存放 parts_cache 与 index.jsonl）")
    ap.add_argument("--deflection", type=float, default=2.5, help="三角化弦高公差 mm")
    ap.add_argument("--angular", type=float, default=0.55, help="三角化角度公差 rad")
    ap.add_argument("--skip-file", default="", help="可选：额外排除关键词文件（每行一个）")
    ap.add_argument("--no-skip", action="store_true", help="关闭默认小件过滤")
    args = ap.parse_args()

    skip_kw = [] if args.no_skip else list(DEFAULT_SKIP_KW)
    if args.skip_file and os.path.isfile(args.skip_file):
        skip_kw += [l.strip() for l in open(args.skip_file, encoding="utf-8") if l.strip()]

    cache = os.path.join(args.out, "parts_cache")
    os.makedirs(cache, exist_ok=True)
    t0 = time.time()
    print("Reading STEP...", flush=True)
    doc = TDocStd_Document(TCollection_ExtendedString("x"))
    r = STEPCAFControl_Reader()
    r.SetNameMode(True)
    r.SetColorMode(False)
    print("ReadFile", r.ReadFile(args.src), round(time.time() - t0, 1), flush=True)
    r.Transfer(doc)
    print("Transfer", round(time.time() - t0, 1), flush=True)
    ST = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    seq = Seq()
    ST.GetFreeShapes(seq)

    idx_out = open(os.path.join(args.out, "index.jsonl"), "w", encoding="utf-8")
    cache_map = {}
    n = 0

    def walk(label, acc, path):
        nonlocal n
        name = nm(label)
        c = Seq()
        ST.GetComponents_s(label, c)
        if ST.IsAssembly_s(label) and c.Length() > 0:
            for i in range(1, c.Length() + 1):
                ci = c.Value(i)
                ref = TDF_Label()
                ST.GetReferredShape_s(ci, ref)
                walk(ref, acc.Multiplied(ST.GetLocation_s(ci)), path + [name])
            return
        shape = ST.GetShape_s(label)
        if shape.IsNull():
            return
        n += 1
        bb = bbox(shape, acc)
        M, tv = tf(acc)
        flag = any(k in name for k in skip_kw)
        Tl = shape.Location().Transformation()
        lockey = tuple(round(Tl.Value(i, j), 2) for i in range(1, 4) for j in range(1, 5))
        key = hashlib.md5((name + "|" + str(lockey)).encode("utf-8")).hexdigest()[:12]
        pid = None
        rec = {
            "i": n, "n": name, "p": path, "bb": bb, "vol": 0.0, "skip": flag,
            "M": [[round(x, 5) for x in row] for row in M],
            "tv": [round(x, 3) for x in tv], "pid": None, "ntri": 0,
        }
        if not flag and bb is not None:
            rec["vol"] = vol_of(shape)
            diag = sum((bb[k + 3] - bb[k]) ** 2 for k in range(3)) ** 0.5
            if rec["vol"] < 800 and diag < 120:
                rec["skip"] = True
                flag = True
        if not flag and bb is not None:
            if key not in cache_map:
                try:
                    BRepMesh_IncrementalMesh(shape, args.deflection, False, args.angular, True)
                    v, t = triangulate(shape)
                    if len(v) > 0 and len(t) > 0:
                        np.savez_compressed(os.path.join(cache, key + ".npz"), v=v, t=t)
                        cache_map[key] = (key, len(t))
                    else:
                        rec["skip"] = True
                except Exception as e:
                    print("  mesh err", name, str(e)[:80], flush=True)
                    rec["skip"] = True
            if key in cache_map:
                pid, ntri = cache_map[key]
                rec["pid"] = pid
                rec["ntri"] = ntri
        idx_out.write(json.dumps(rec, ensure_ascii=False) + "\n")
        if n % 150 == 0:
            print("leaves", n, "cached", len(cache_map), "sec", round(time.time() - t0, 1), flush=True)

    for i in range(1, seq.Length() + 1):
        walk(seq.Value(i), TopLoc_Location(), [])
    idx_out.close()
    print("DONE leaves", n, "cached", len(cache_map), "sec", round(time.time() - t0, 1), flush=True)


if __name__ == "__main__":
    main()

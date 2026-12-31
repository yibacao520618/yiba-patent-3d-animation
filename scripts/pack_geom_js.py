# -*- coding: utf-8 -*-
"""按机构语义分组，把缓存零件变换到世界坐标并打包为 geom.js。

用法：
  python pack_geom_js.py --dir work_dir --rules rules.json [--quant 20] [--out geom.js]

rules.json 格式（按顺序匹配，先匹配者优先）：
{
  "rules": [
    ["canister", ["TP300-生物样本转运罐"], null],
    ["lift", ["B79升降托板", "中转罐顶升组件"], null],
    ["shell", ["A91常温舱", "A91设备顶罩"], null]
  ],
  "small": {"max_vol": 120000, "z_max": 1580, "fallback": "other"}
}
"""
import argparse
import base64
import gzip
import io
import json
import os
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
import numpy as np


def make_classifier(rules, small):
    def classify(rec):
        s = rec["n"]
        p = "/".join(rec["p"])
        for g, kws, pathkw in rules:
            if pathkw and pathkw not in p:
                continue
            if any(k in s for k in kws):
                return g
        bb = rec.get("bb")
        if rec.get("vol", 0) < small.get("max_vol", 120000) and (bb is None or bb[5] < small.get("z_max", 1580)):
            return "skip"
        return small.get("fallback", "other")
    return classify


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True, help="包含 index.jsonl 与 parts_cache 的目录")
    ap.add_argument("--rules", required=True, help="分组规则 JSON")
    ap.add_argument("--quant", type=float, default=20.0, help="量化系数（20 = 0.05 mm）")
    ap.add_argument("--out", default="geom.js", help="输出文件名（相对 --dir 或绝对路径）")
    args = ap.parse_args()

    cfg = json.load(open(args.rules, encoding="utf-8"))
    classify = make_classifier(cfg["rules"], cfg.get("small", {}))
    recs = [json.loads(l) for l in open(os.path.join(args.dir, "index.jsonl"), encoding="utf-8")]
    groups, counts = {}, {}
    for rec in recs:
        if rec["skip"] or not rec["pid"]:
            continue
        g = classify(rec)
        if g == "skip":
            continue
        f = os.path.join(args.dir, "parts_cache", rec["pid"] + ".npz")
        if not os.path.isfile(f):
            continue
        d = np.load(f)
        v = d["v"].astype(np.float64)
        t = d["t"].astype(np.int64)
        M = np.array(rec["M"], dtype=np.float64)
        tv = np.array(rec["tv"], dtype=np.float64)
        v = v @ M.T + tv
        V, I = groups.setdefault(g, ([], []))
        # 索引偏移 = 之前所有组的顶点总数 + 本组已追加的顶点数
        off = sum(len(x) for x in V)
        V.append(v)
        I.append(t + off)
        counts[g] = counts.get(g, 0) + 1

    print("groups:", {k: (counts[k], sum(len(x) for x in groups[k][0]),
                          sum(x.size for x in groups[k][1]) // 3) for k in groups})
    packed_v = bytearray()
    packed_i = bytearray()
    vo = io_ = 0
    meta = {}
    for g, (V, I) in groups.items():
        v = np.concatenate(V, axis=0)
        t = np.concatenate(I, axis=0)
        # 补齐偶数顶点，保证 int16 段字节数是 4 的倍数（Uint32Array 对齐）
        if len(v) % 2:
            v = np.vstack([v, np.zeros((1, 3), dtype=np.float64)])
        q = np.clip(np.rint(v * args.quant), -32767, 32767).astype("<i2")
        packed_v += q.tobytes()
        packed_i += t.astype("<u4").tobytes()
        meta[g] = {"vo": int(vo), "vn": int(len(v)), "io": int(io_), "inn": int(t.size),
                   "bb": [round(float(v[:, k].min()), 1) for k in range(3)] +
                         [round(float(v[:, k].max()), 1) for k in range(3)]}
        vo += len(v)
        io_ += int(t.size)
    raw = bytes(packed_v) + bytes(packed_i)
    gz = gzip.compress(raw, 9)
    b64 = base64.b64encode(gz).decode()
    print("verts %d tris %d raw %.2fMB gz %.2fMB b64 %.2fMB" %
          (vo, io_ // 3, len(raw) / 1048576, len(gz) / 1048576, len(b64) / 1048576))
    payload = {
        "scale": 1.0 / args.quant,
        "posBytes": len(packed_v),
        "groups": meta,
        "counts": counts,
        "b64": b64,
    }
    dest = args.out if os.path.isabs(args.out) else os.path.join(args.dir, args.out)
    open(dest, "w", encoding="utf-8").write("window.MODEL_PACK=" + json.dumps(payload, separators=(",", ":")) + ";\n")
    print("WROTE", dest, round(os.path.getsize(dest) / 1048576, 2), "MB")


if __name__ == "__main__":
    main()

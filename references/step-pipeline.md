# STEP 解析、缓存与几何打包

## 1. 为什么必须「一次解析 + 缓存」

大型装配 STEP（数百 MB、上万实体）用 OCP 直接读取 + Transfer 可能耗时数分钟并占用数 GB 内存。若每调整一次分组或视角都重读原文件，迭代成本极高。正确做法是：

```
原 STEP ──(一次 extract_step_cache.py)──> index.jsonl + parts_cache/<pid>.npz
                                                  │
                         反复运行 pack_geom_js.py ─┴─> geom.js
```

`index.jsonl` 每行是一个**装配实例**（不是唯一零件），包含：
- `i` 序号、`n` 零件名、`p` 装配路径列表、`bb` 世界包围盒、`vol` 体积、`skip` 小件标记；
- `M`(3×3) 与 `tv`(3) 世界旋转与平移；
- `pid` 唯一零件缓存键、`ntri` 三角面数。

唯一零件键 = `md5(零件名 + 局部形状 Location 矩阵)` 前 12 位，避免同一标准件重复三角化。

## 2. 三角化与索引方向

- `BRepMesh_IncrementalMesh(shape, 2.5, False, 0.55, True)`：线性弦高 2.5 mm、角度 0.55 rad，对整机演示足够精细。
- 遍历 `TopAbs_FACE`，取 `BRep_Tool.Triangulation_s(face, loc)`；顶点需乘面局部 `loc.Transformation()`。
- **面朝向**：`face.Orientation() == 1` 时翻转三角绕序 `(a,b,c) -> (c,b,a)`，否则法线反向、背面剔除会露出空洞。
- 缓存用 `np.savez_compressed(path, v=v, t=t)`，`v` 为局部坐标 float32、`t` 为 uint32 索引。

## 3. 语义分组规则示例（rules.json）

```json
{
  "rules": [
    ["lid_flat", ["TP300-罐盖组件-1-5"], null],
    ["chamber_door", ["A91翻盖密封盖", "A91内盖密封条"], null],
    ["canister", ["TP300-生物样本转运罐"], null],
    ["lift", ["中转罐顶升组件", "B79升降托板", "B79连杆板B"], null],
    ["transfer", ["B79底座装配体", "B79底固定板", "B79链"], null],
    ["gripper", ["A91抓手", "A91关节座"], null],
    ["flip", ["A91翻盖运动板", "A91翻转连杆"], null],
    ["dehumid", ["内循环除湿机构", "A91导冷紫铜条"], null],
    ["vent", ["工作舱泄压组件", "泄压盖"], null],
    ["shell", ["A91常温舱", "A91低温舱", "A91设备顶罩"], null],
    ["storage", ["A91旋转筒", "A91提篮"], null]
  ],
  "small": {"max_vol": 120000, "z_max": 1580, "fallback": "other"}
}
```

- 规则**按顺序匹配，先命中者优先**，因此更精细的动件规则必须放在外壳/背景规则之前。
- 每项 `[组名, 名称关键词列表, 路径必含词或 null]`。
- 未命中规则且体积小于 `max_vol`、包围盒顶高低于 `z_max` 的零件归入 `skip`；其余归入 `fallback`。

## 4. 世界变换合并与量化打包

- 合并：`v_world = v_local @ M.T + tv`，三角索引加上此前累计顶点偏移 `off`。
- 量化：int16 × 20（0.05 mm 精度），把 float32 顶点体积压缩一半。
- **偶顶点补齐**：若顶点数为奇数，追加一个 `(0,0,0)` 顶点，使 `posBytes` 为 4 的倍数；前端解压后 `Uint32Array(ab, (posBytes+3)&~3)` 才能正确对齐。
- 索引必须写入全部 `t.size` 个 uint32，**常见错误是只写 `t.size//3` 导致画面空白**。
- 打包顺序：全部 int16 顶点段 + 全部 uint32 索引段 → `gzip.compress(raw, 9)` → base64 → `window.MODEL_PACK={...}`。
- 前端用 `DecompressionStream('gzip')` 解压，按 `meta[g].vo / vn / io / inn` 切片还原各分组 `BufferGeometry`；`posBytes` 与 `scale` 必须一并写入元数据。

## 5. 包围盒自测

先绘制 `X-Z` 与 `Y-Z` 投影的包围盒图（matplotlib Rectangle + 编号），用肉眼核对关键机构的世界坐标位置与轴心，再写动画参数。不要凭装配树顺序猜测部件中心。

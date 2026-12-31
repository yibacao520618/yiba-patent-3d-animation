# CATIA / SolidWorks 兼容 STEP 导出

## 1. 常见导入失败原因与对策

| 原因 | 表现 | 对策 |
|---|---|---|
| schema 不匹配（原件 AP203，输出 AP214） | 旧版 CATIA V5 拒绝导入或报格式错误 | 显式初始化 STEP 控制器后写 AP203 |
| 中文零件名 `\X2\` 转义 | 名称乱码或解析失败 | 全部改为纯 ASCII 名称，另附对照表 |
| 单件面数过高（> 30 万面） | 导入极慢、内存溢出、无响应 | 剔除该件或单独分块 |
| 装配体积过大（> 200 MB） | 超时或失败 | 按面数均衡拆分 ≤ 50 MB 的小文件 |
| XCAF 未调用 `UpdateAssemblies()` | 写出空装配或只有几何无层级 | 写完组件后调用再 `Perform` |
| `AddShape(shape)` 默认展开 Compound | 产生成百上千冗余 PRODUCT | 用 `AddShape(shape, False, False)` 保留复合体 |
| 输出三角面片 STEP（FACETED_BREP） | CATIA 编辑困难、体积大 | 保留原 B-Rep 曲面，不做三角化写出 |

## 2. AP203 正确设置方式

OCCT 的 `write.step.schema` 在 STEP 控制器未初始化时设置无效，会静默写默认 AP214。**必须先初始化**：

```python
from OCP.STEPControl import STEPControl_Controller
from OCP.Interface import Interface_Static
STEPControl_Controller.Init_s()
assert Interface_Static.SetCVal_s("write.step.schema", "AP203")
assert Interface_Static.CVal_s("write.step.schema") == "AP203"
```

写出文件头应包含 `FILE_SCHEMA(('CONFIG_CONTROL_DESIGN'))`。用 `AP214` 时为 `AUTOMOTIVE_DESIGN`。

## 3. 纯 ASCII 命名

```python
import re
def safe(s, prefix="P"):
    t = re.sub(r"[^A-Za-z0-9_\-]+", "_", s or "").strip("_-")
    t = re.sub(r"_+", "_", t)
    if not t or t[0].isdigit():
        t = prefix + t
    return t[:60] or prefix
```

给每个零件加三位序号前缀 `%03d_%s`，并输出 `序号_ASCII名 -> 原中文名` 对照表，方便在 CATIA 装配树中定位机构。写出后检查文件中 `\\X2\\` 计数为 0、非 ASCII 字节为 0。

## 4. XCAF 装配写出骨架

```python
d = TDocStd_Document(TCollection_ExtendedString("x"))
s2 = XCAFDoc_DocumentTool.ShapeTool_s(d.Main())
asm = s2.NewShape()
TDataStd_Name.Set_s(asm, TCollection_ExtendedString("BSE86KT_FULL_AP203"))
submap = {}
for lf in leaves:
    grp = safe(lf["path"][1] if len(lf["path"]) > 1 else "Parts", "G")
    if grp not in submap:
        sub = s2.NewShape()
        s2.AddComponent(asm, sub, TopLoc_Location())
        TDataStd_Name.Set_s(sub, TCollection_ExtendedString(grp))
        submap[grp] = sub
    pl = s2.AddShape(lf["shape"], False, False)   # 不展开 Compound
    TDataStd_Name.Set_s(pl, TCollection_ExtendedString(lf["ascii"]))
    s2.AddComponent(submap[grp], pl, lf["loc"])
s2.UpdateAssemblies()                              # 必须
w = STEPCAFControl_Writer()
w.SetNameMode(True)
w.SetColorMode(False)
ok = w.Perform(d, out_path)
```

## 5. 均衡分块

按每个零件的 `TopAbs_FACE` 面数降序贪心分配到 N 个桶（每次放入当前累计面数最少的桶），比按实例数或体积更接近最终文件体积均衡。各分块沿用**同一世界坐标系**，用户导入同一 Part/Product 即可拼回完整装配。

## 6. 回读验证

用 `STEPCAFControl_Reader` 回读输出文件，检查：
- `IFSelect_RetDone`；
- `PRODUCT` / `NEXT_ASSEMBLY_USAGE_OCCURRENCE` 数量与预期一致；
- `ADVANCED_FACE` 数量；
- 世界包围盒与原件一致；
- 无缺失引用（正则提取所有 `#id` 与定义的 `#id =` 集合做差集）。

## 7. 中文名称解码坑

OCCT 读回 `\X2\` 转义名称时，可能把中文 UTF-8 字节按 latin-1 映射为字符串（如 `A91éæ¿`）。还原方法：

```python
try:
    name = raw.encode("latin-1").decode("utf-8")
except (UnicodeEncodeError, UnicodeDecodeError):
    name = raw
```

若不做此还原，按中文关键词分类会全部失准。

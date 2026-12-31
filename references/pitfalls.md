# 实战踩坑清单与排查顺序

按「渲染空白 → 位置偏移 → 性能/缓存 → CAD 兼容 → 交付」顺序排查。

## 1. 渲染空白（看不到任何几何）

1. **索引数量写错**：每个三角 3 个索引，打包时索引数组总长度必须是 `3 × 三角数`，不能只写三角数。
2. **Uint32Array 字节对齐**：int16 顶点段字节数必须是 4 的倍数；顶点数奇数时补一个零顶点，前端偏移用 `(posBytes+3)&~3`。
3. **Offset 累加错误**：每组索引偏移必须是「之前所有组顶点总数 + 本组已追加顶点数」，不是三角数。
4. **面朝向翻转**：`face.Orientation()==1` 时翻转三角绕序，否则 `DoubleSide` 未开时全黑/消失。
5. **分组查询大小写与关键词**：`classify()` 按「先匹配者优先」，外壳关键词若放在动件前面会吞掉核心件。
6. **无头浏览器截图全白**：检查 `ren.info.render.calls / triangles`、`geometry.attributes.position.count`、`index.count`、相机位置与 `boundingSphere`；必要时用 `ren.render(scene,cam)` 显式强制渲染一帧并等待若干帧。

## 2. 运动偏移（零件飞走或错位）

1. **pivot 世界锚点被覆盖**：外层 pivot 的 `position` 每帧必须基于锚点计算，内层用 `-anchor` 抵消；直接 `outer.position.set(0,dy,dz)` 会丢掉锚点。
2. **二次枢轴坐标未转换**：嵌套铰链的内层 pivot 位置要用世界锚点差值，不能相对父级局部坐标直接填。
3. **轴心凭感觉设定**：先用包围盒投影图量出轴心、密封面高度 `SEAL_Y`、罐中心 `CX/CZ`，再写常量。
4. **辅助机构未跟随**：密封环、导向杆、气流粒子、样本架必须同步叠加 `liftY` 与 `zOff`。

## 3. 性能、内存与缓存

1. 大 STEP 必须「一次解析 + 唯一零件缓存」，重复解析 567 MB 文件耗时 10 分钟以上且易内存溢出。
2. `BRepMesh_IncrementalMesh` 弦高 2.5 mm 对整机足够；单个零件超 30 万面时优先剔除或单独分块。
3. `--user-data-dir` 放系统临时目录，**绝不可放项目目录**，否则后续部署/打包遇到 EBUSY 文件占用。
4. 单文件 HTML 内联 base64 gzip 几何时，注意替换占位符用函数形式 `str.replace(ph, ()=>content)`，避免内容中的 `$&` / `\1` 被解释。
5. 嵌入展厅 iframe 时，Service Worker 的 stale-while-revalidate 会让访客命中旧演示；改 demo 后必须升级构建号 `BUILD`，且 iframe 与「新窗口打开」URL 都要带 `&v=<BUILD>`。

## 4. CAD 兼容

1. 未调用 `STEPControl_Controller.Init_s()` 时 `write.step.schema='AP203'` 静默失效，实际输出 AP214。
2. 部分 CATIA 版本不接受 `\X2\` 中文转义，改纯 ASCII 名并附对照表。
3. `AddShape(shape)` 默认展开 Compound，导致 PRODUCT 数量暴涨；使用 `AddShape(shape, False, False)`。
4. 必须 `UpdateAssemblies()` 后再 `Perform()`，否则装配层级丢失。
5. 中文名回读可能出现 latin-1/UTF-8 错位，需 `raw.encode('latin-1').decode('utf-8')` 还原后再分类。
6. 切勿用三角面片 STEP 冒充实体模型给 CATIA；保留 B-Rep 曲面。

## 5. 交付

1. 缓存目录、中间候选文件、截图与校验脚本不进交付 zip。
2. 每次形成新产物后打带时间戳的新包，旧包保留不覆盖。
3. 说明中明确区分「真实装配几何」与「原理示意参数」（行程、湿度、工艺曲线），避免被当作工程实测值对外引用。

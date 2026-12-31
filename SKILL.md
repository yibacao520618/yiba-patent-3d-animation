---
name: yiba-patent-3d-animation
description: 面向专利与装备原理展示的 3D 交互演示制作技能。当用户提供 STEP/STP/IGES 装配模型或专利附图，要求制作可在浏览器离线打开的单文件 3D 交互动画（入舱、顶升、密封、除湿、开盖、取放、循环动作等），或要求将大型 STEP 简化为 CATIA 可导入的 AP203/分块文件时，使用本技能。涵盖 OCP 装配树解析与唯一零件缓存、按机构分组与 int16 量化打包、Three.js 时间轴驱动与枢轴运动、剖切/透视/标注/HUD 交互、CDP 无头逐阶段截图验证、以及 CAD 兼容导出。免费开源（MIT），附自愿打赏说明。
agent_created: true
license: MIT
---

# yiba-patent-3d-animation · 专利装备 3D 交互演示制作

## 概述

把真实 CAD 装配（STEP）或专利机构原理图，转化为**单文件、离线可开、可交互**的 WebGL 3D 原理演示，并在需要时导出供 CATIA 读取的简化 STEP。本技能沉淀自 BSE-86KT 第二代总装（567 MB STEP）、蜂巢展示机 48 支循环挑管、隔液井等工程实践，包含可直接复用的脚本与踩坑清单。

## 触发条件

- 用户提供 `.STEP` / `.STP` / `.IGES` / `.igs` 装配文件，要求制作 3D 交互模型或机构动作演示。
- 用户描述专利动作流程（入舱、顶升、密封、除湿、开盖、翻转、取盖、循环存取等），要求可视化。
- 用户反馈「CATIA 打不开 STEP」「文件太大，需要降到 300 MB 以内」「STEP 简化/分块/改 AP203」。
- 用户需要把多个 3D 演示打包、挂入展厅页面或做无头浏览器验证。

## 工作流决策树

1. **有 STEP 装配 + 需要浏览器 3D 演示** → 走「路线 A：真实几何驱动」，执行步骤 1–5。
2. **无 STEP 或 STEP 过于庞大/ defective，只需表达机构原理** → 走「路线 B：程序化机构建模」，用 Three.js 基础几何 + 关键帧运动学构建，参考 `references/motion-and-ui.md`。
3. **要求 CATIA / SolidWorks 可导入的简化 STEP** → 走「路线 C：CAD 兼容导出」，执行 `references/cad-compatibility.md`。
4. **已完成演示，需要验证或交付** → 执行步骤 6 与 `scripts/verify_3d.cdp.py`。

## 标准工作流（路线 A）

### 步骤 1：先做一次性解析与缓存，禁止反复重读大 STEP
运行 `scripts/extract_step_cache.py --src <模型.step> --out <工作目录>`：
- 用 `STEPCAFControl_Reader` + `XCAFDoc_DocumentTool.ShapeTool_s` 遍历装配树，累乘 `TopLoc_Location` 得到世界变换。
- 按「零件名 + 局部形状位置」生成 MD5 唯一键，每个唯一零件只调用一次 `BRepMesh_IncrementalMesh(sh, 2.5, False, 0.55, True)`，缓存为 `parts_cache/<pid>.npz`（局部坐标 v / 索引 t）。
- 逐实例写 `index.jsonl`：`i / n / p / bb / vol / skip / M / tv / pid / ntri`。
- 用关键词过滤标准紧固件（螺钉、垫圈、销轴、线缆、传感器等），按体积与包围盒剔除微小件。
- **一次性解析后，所有后续分组调整、打包、视角修改都只读缓存，不再重读数百 MB 的 STEP。**

### 步骤 2：按机构语义分组，而非按装配树原层级
在 `scripts/pack_geom_js.py` 的 `RULES` 中按「先匹配者优先」写关键词规则，把实例归入语义组：
- 动件组（转运罐、罐盖、顶升托板、抓手、翻转连杆、除湿机构）——后续分别挂枢轴；
- 固定组（输送底座、外壳面板、密封座、泄压口）；
- 背景组（内部存储机构、整机外壳，透明度 0.06–0.12）。
- 每组用世界变换 `v @ M.T + tv` 合并，int16 量化（0.05 mm 精度）后 gzip + base64 输出 `geom.js`。
- **必须先按偶数补齐顶点数**，保证 int16 顶点段字节数为 4 的倍数，才能与 `Uint32Array` 索引段对齐。
- 索引必须完整写入 `t.size` 个整数（每个三角 3 个索引）；只写 1/3 会导致渲染空白。

### 步骤 3：时间轴驱动与枢轴运动
参考 `references/motion-and-ui.md` 与 `assets/demo_template.html`：
- 用 `smoothstep` + `seg(t,a,b)` 构造各阶段插值，单一 `computeState(t)` 输出所有位移/角度/密封/湿度状态，保证任意拖拽时间点都可复现。
- 运动枢轴必须建立在**世界坐标锚点**上：创建外层 `pivot.position.set(anchor)`、内层 `inner.position.set(-anchor)`，再把分组 Mesh 挂到内层；每帧只改外层 pivot 的位移/旋转，绝不覆盖内层世界坐标。
- 用真实包围盒实测关键轴心/密封面坐标（例如 `CX, CZ, SEAL_Y`），不要凭视觉猜测。
- 补充程序化辅助元素表达不可见工艺：密封发光环、密闭腔半透明体、气流/湿气粒子、随行程伸长的导向杆、开盖后显露的样本架。

### 步骤 4：合成单文件离线 HTML
运行 `scripts/build_single_html.py --dir <工作目录> --out <产物.html>`，按占位符内联 `three.umd.min.js`、`geom.js`、`app.js` 与 CSS。产物不依赖外网 CDN 与外部资源，可直接双击打开或嵌入 iframe。

### 步骤 5：无头验证（必做）
运行 `scripts/verify_3d.cdp.py`：
- 用本地临时 HTTP 服务 + Edge `--headless=new --use-angle=swiftshader --enable-unsafe-swiftshader` + CDP；
- `--user-data-dir` 必须放**系统临时目录**，不可放项目目录（否则部署时 EBUSY）；
- 等待 `window.__READY` / `window.__BSE_READY`，暴露 `window.__STATE()` 便于断言；
- 逐阶段设置时间轴、截图、打印状态与 JS 异常；必须确认 `READY True`、JS 异常 0、各阶段位移与角度符合预期。

### 步骤 6：交付与打包
- 几何缓存与中间脚本放工程子目录，不进入交付 zip；
- 按项目约定把最终 HTML / STEP 与交付包放在工作区根目录；
- 对演示文件做了任何修改并需同步线上时，升级构建号并用 `?v=<BUILD>` 绕过 Service Worker 缓存。

## 路线 C：CATIA 兼容 STEP 要点

简版原则（详见 `references/cad-compatibility.md`）：
1. 保留真实 B-Rep 曲面与装配层级，**不要输出三角面片 STEP**；
2. 必须与原件 schema 一致：显式调用 `STEPControl_Controller.Init_s()` 后再设 `write.step.schema = 'AP203'`（否则 OCCT 默认写 AP214，旧版 CATIA 会拒收）；
3. 零件名全部转为**纯 ASCII**（无中文、无 `\X2\` 转义），并保留 ASCII→中文对照表；
4. 先剔除单个超高面数零件与标准件，再按面数均衡分块（每块 ≤ 50 MB）；
5. 构造 XCAF 装配时必须 `s2.UpdateAssemblies()` 后再 `w.Perform(d, path)`，否则写出空装配。

## 合规与授权（重要）

- 本技能及全部脚本、模板、文档以 **MIT License** 开源，**完全免费**，任何人可免费使用、修改、分发，无付费门槛、无功能阉割。
- 仓库内支付宝二维码（若包含）仅为作者接受的**自愿打赏**渠道：扫码与否完全自愿，不构成购买、订阅、会员、商业授权或技术服务对价；打赏不换取额外功能、技术支持或交付承诺，不打赏不影响任何免费使用权利。
- 完整合规措辞见 `SUPPORT.md`；分发或转载本技能时请保留 `LICENSE` 与 `SUPPORT.md`，不得篡改收款码或冒用收款信息。

## 资源索引

| 路径 | 用途 |
|---|---|
| `scripts/extract_step_cache.py` | STEP 装配树解析、唯一零件三角化缓存与索引 |
| `scripts/pack_geom_js.py` | 语义分组、世界变换合并、int16 量化与 gzip/base64 打包 |
| `scripts/build_single_html.py` | 模板 + Three.js + 几何 + 交互脚本合成单文件 HTML |
| `scripts/verify_3d.cdp.py` | 无头 Edge CDP 逐阶段状态断言与截图 |
| `assets/demo_template.html` | 单文件演示 UI / HUD / 视角切换模板占位文件（需配 three.umd.min.js） |
| `references/step-pipeline.md` | STEP 解析、缓存、量化与索引字段详解 |
| `references/motion-and-ui.md` | 时间轴、枢轴、相机、标注、HUD 与程序化辅助机构 |
| `references/cad-compatibility.md` | CATIA 兼容 STEP 导出、AP203 初始化、ASCII 命名与分块 |
| `references/pitfalls.md` | 实战踩坑清单与排查顺序 |
| `SUPPORT.md` | 免费授权与自愿打赏合规说明 |
| `LICENSE` | MIT 许可证 |

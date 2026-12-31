# yiba-patent-3d-animation

> 面向专利与装备原理展示的 3D 交互演示制作 Skill · **完全免费开源（MIT）**

把 CAD 装配（STEP/STP）或专利机构原理图，转化为**单文件、离线可开、可交互**的 WebGL 3D 原理演示，并支持导出 CATIA 可读取的简化 AP203 STEP。

沉淀自 BSE-86KT 第二代总装（567 MB STEP）、蜂巢展示机 48 支循环挑管、隔液井等真实工程实践，包含可复用的 Python 脚本、UI 模板与踩坑清单。

---

## 免费与授权声明

**本 Skill 完全免费，任何人都可以免费使用、修改、学习和分发，无需付费、无需授权、不设会员或功能限制。**

依据 [MIT License](LICENSE) 发布，可用于个人、教学、科研及商业用途（保留版权与许可声明即可）。

---

## 支持作者（可选 · 自愿打赏）

如果觉得这个 Skill 帮到了您，欢迎**自愿**打赏一杯咖啡；不打赏完全不影响任何使用权利。

![作者支付宝收款码 - 仅限自愿打赏](assets/alipay-qrcode.jpg)

### 合规说明（请务必阅读）

- 上述二维码为作者本人支付宝收款码，仅作**自愿打赏 / 自愿赠与**渠道，**不是收费入口**。
- 扫码与打赏**完全自愿**，金额自定；**不扫码、不打赏同样可以免费、完整地使用该 Skill 的全部功能**。
- 打赏**不构成**软件购买、订阅、会员、商业授权、定制开发、售后服务或任何交易对价；**不换取**额外功能、技术支持或交付承诺。
- 本 Skill 按「现状（AS IS）」提供，无明示或暗示担保；请勿通过本二维码进行与自愿打赏无关的款项往来，并遵守支付宝规则及所在地法律法规。
- 转载本 Skill 时请完整保留 `LICENSE` 与 [SUPPORT.md](SUPPORT.md)，不得篡改、替换二维码或冒用作者收款信息。

完整法律与合规措辞见 **[SUPPORT.md](SUPPORT.md)**。

---

## 适用场景

| 场景 | 能力 |
|---|---|
| 有 STEP 装配，要做浏览器 3D 演示 | XCAF 装配树解析 → 唯一零件三角化缓存 → 按机构语义分组 → 单文件 HTML |
| 专利动作流程可视化 | 入舱、顶升、密封、除湿、开盖、翻转取盖、循环存取等时间轴驱动 |
| CATIA 打不开大 STEP | 剔除超高面数件与标准件、AP203 + 纯 ASCII 名称 + 均衡分块导出 |
| 演示质量验收 | 无头 Edge + CDP 逐阶段断言、状态打印与截图 |

## 目录结构

```text
yiba-patent-3d-animation/
├── SKILL.md                        # Skill 主入口（WorkBuddy 自动识别）
├── README.md                       # 本说明
├── LICENSE                         # MIT 开源许可
├── SUPPORT.md                      # 免费授权与自愿打赏合规声明
├── assets/
│   ├── alipay-qrcode.jpg           # 自愿打赏二维码（非收费）
│   └── demo_template.html          # 单文件演示 UI / HUD 模板占位文件
├── scripts/
│   ├── extract_step_cache.py       # STEP 解析 + 唯一零件缓存 + 实例索引
│   ├── pack_geom_js.py             # 语义分组 + int16 量化 + gzip/base64 打包
│   ├── build_single_html.py        # 模板 + Three.js + 几何 + 交互脚本合成
│   └── verify_3d.cdp.py            # 无头 CDP 逐阶段验证与截图
└── references/
    ├── step-pipeline.md            # STEP 解析、缓存与打包细节
    ├── motion-and-ui.md            # 时间轴、枢轴、相机与 HUD 规范
    ├── cad-compatibility.md        # CATIA 兼容 STEP 导出要点
    └── pitfalls.md                 # 实战踩坑清单
```

## 安装（WorkBuddy）

将本仓库克隆或下载到用户级技能目录：

```bash
git clone https://github.com/yibacao520618/yiba-patent-3d-animation.git \
  ~/.workbuddy/skills/yiba-patent-3d-animation
```

重启或刷新 WorkBuddy 后，直接提出需求即可触发，例如：

> 「用这个 STEP 做一个转运罐入舱、顶升、密封、除湿、开盖的 3D 交互演示」

## 快速开始

依赖：`python` + `OCP`（`cadquery-ocp` / `conda-forge occt`）、`numpy`、`websocket-client`，前端使用 `three.umd.min.js`。

```bash
# 1. 一次性解析 STEP 并缓存唯一零件（后续调整不再重读大文件）
python scripts/extract_step_cache.py --src model.step --out work_dir

# 2. 按机构语义分组并打包为几何数据（rules.json 示例见 references/step-pipeline.md）
python scripts/pack_geom_js.py --dir work_dir --rules rules.json

# 3. 合成单文件离线 HTML
python scripts/build_single_html.py --template assets/demo_template.html \
  --three three.umd.min.js --geom work_dir/geom.js --app work_dir/app.js --out demo.html

# 4. 无头浏览器逐阶段验证
python scripts/verify_3d.cdp.py --dir . --file demo.html --out shots
```

## 免责声明

演示中的行程、密封界面、湿度与工艺曲线等参数可能仅为原理示意值；实际工程设计与对外技术主张，应以正式图纸、检测报告及技术/法务复核为准。使用本 Skill 生成的模型或演示请自行验证。详见 [SUPPORT.md](SUPPORT.md)。

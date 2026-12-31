# 时间轴、运动枢轴与交互 UI 规范

## 1. 单一状态函数

所有动画量由 `computeState(t)` 一次算出，严禁在多个事件回调里累加位移（否则拖拽时间轴后状态错乱）：

```js
const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
const smooth=t=>{t=clamp(t,0,1);return t*t*(3-2*t);};
const seg=(t,a,b)=>smooth((t-a)/(b-a));

function computeState(t){
  return {
    zOff: IN_Z*(1-seg(t,3,9)) + IN_Z*seg(t,33,38),
    lift: seg(t,9,15)*(1-seg(t,34,37)),
    seal: seg(t,15,19)*(1-seg(t,32.5,34.5)),
    hum:  lerp(68,4,seg(t,19,27)) + (68-lerp(68,4,seg(t,19,27)))*seg(t,33,38),
    lidAng: 105*seg(t,27,32.5)*(1-seg(t,33,35.5))
  };
}
```

阶段列表 `PHASES` 同时驱动：阶段按钮高亮、步骤说明卡、HUD 阶段号、自动播放跳转点。

## 2. 世界坐标枢轴（关键）

几何分组合并时已经把零件变换到**世界坐标**。要围绕某个锚点旋转/平移，正确结构为：

```js
function pivotFor(keys, ax, ay, az){
  const outer = new THREE.Group();
  const inner = new THREE.Group();
  inner.position.set(-ax, -ay, -az);
  outer.add(inner);
  keys.forEach(k=>{
    const m = groups[k];
    m.parent.remove(m);
    inner.add(m);
  });
  outer.position.set(ax, ay, az);
  root.add(outer);
  return outer;
}
```

每帧只修改 `outer.position` 与 `outer.rotation`；**不要重新给 `outer.position.set(...)` 一个脱离锚点的值**，否则整组零件会大幅偏移。若 pivot 下还要挂二级铰链（如抓手抬升 + 盖绕边翻转），二级 pivot 必须挂在 `inner` 内部并使用世界坐标锚点偏移。

## 3. 相机与交互

- 用球坐标平滑插值：`camS` 当前值 + `camT` 目标值，`k = 1 - Math.exp(-dt*4.2)`，`az/el/dist/tx/ty/tz` 全插值，避免机位硬切。
- 预设视角建议 4 个：整机 `full`、半剖 `cut`、对接机构 `stage`、开盖特写 `lid`；每个视角从包围盒中心与目标机构中心实测得出。
- 剖切用 `renderer.localClippingEnabled = true` + `THREE.Plane`，通过改变 `plane.constant` 开启/关闭；材质列表 `clippingPlanes` 在剖切开关时整体切换。
- 标注用 `Vector3.project(camera)` 投影到屏幕，隐藏 `v.z > 1` 的标签；标签数量控制在 6–10 个，附条件显示 `on()`。
- 背景组（外壳/内部存储）用低不透明度 `0.06–0.12` + `depthWrite:false`，核心动件保持 `0.94–1.0`；提供「外壳透视」开关。

## 4. 程序化辅助机构（表达不可见工艺）

真实 STEP 零件只能表达结构，工艺过程需叠加少量程序化元素：
- 密封发光环：`TorusGeometry` + emissive，按 `seal` 控制 opacity 与 scale；
- 密闭腔：`CylinderGeometry(..., openEnded=true)` 半透明青色；
- 气流/湿气粒子：`THREE.Points` 每帧更新螺旋/上升轨迹，按 `dry` 与湿度因子调 opacity；
- 顶升导向杆：`CylinderGeometry` 高度 1、按行程 `scale.y` 伸长；
- 样本架：开盖后可见性 + 上升位移。
- `renderOrder` 统一规划（背景 4、密封 5–7），避免半透明体排序闪烁。

## 5. 验证用钩子

在 `app.js` 末尾暴露：

```js
window.__READY = true;
window.__ERR = null;
window.onerror = (m)=>{ window.__ERR = String(m); };
window.__STATE = ()=>({...st, t: state.t, phase: st.phase});
```

便于 `verify_3d.cdp.py` 自动断言各阶段位移、密封、湿度、角度与 JS 异常数。

## 6. UI 布局要点

- 顶部左上标题与阶段徽标、右上工况 HUD、右侧纵向视角按钮、底部阶段条 + 播放/时间轴/功能开关，中部留给 3D 舞台。
- 移动端（≤720px）收窄 HUD 与视角条，避免遮挡核心机构；控件 `flex-wrap:wrap`。
- 若演示要嵌入展厅 iframe，注意 iframe 宽度与舞台宽度可能不同，按钮区需做换行自适应，防止被侧栏遮挡。

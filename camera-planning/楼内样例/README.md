# 社区小学的楼内监控选址样例

在项目根目录运行 `npm ci` 和 `npm run dev`。从首页选择「3D 楼内选址」，也可打开 `/building-study/index.html`。本例与永联校区的室外沙盘分开，不对两页的覆盖率求和。没有接入学校摄像头。

![教室与走廊](../../public/building-study/cut.jpg)

1. 在「社区鸟瞰」中点击「进入 1F 教室」，查看两间教室和一段走廊。按 A 区、一层、走廊西端或东端、邻近门牌和朝向区分机位。
2. 点击 A、B 或双机组合，比较可见范围和重叠区域。右侧的平面图固定为左西右东，主图上的覆盖层随视角变化。点击镜头缩略图放大。
3. 「正俯视」可核对门洞和柜体。「自由 3D」支持旋转、平移和缩放，需要 WebGL 2。无 WebGL 时仍可用预渲染剖视图。导出图片时，剖视图导出完整构图，自由 3D 导出当前相机视角。
4. 下载面板提供模型源文件、处理后的两个 Blender 场景与可在三维查看器中打开的室内 GLB。

## 下载了什么

原始资料由 Alliance for Sustainable Energy, LLC 提供，原项目为 OpenStudio(R)。固定使用 [openstudio-standards 的 83b1e64 版](https://github.com/NatLabRockies/openstudio-standards/tree/83b1e64c6f130f02b48c8b3ad4eeb3eb4da41663/data/geometry)。两个原文件和[完整许可](../../public/building-study/sources/LICENSE.md)保留在 `public/building-study/sources/`。分发衍生模型时请一并附上该许可。此处的 .osm 文件是建筑能耗模型。

- [小学](../../public/building-study/sources/ASHRAEPrimarySchool.osm)有 25 个空间。依据各空间原点和地板边界还原布局。取 Corner_Class_1_Pod_1 和 Corner_Class_2_Pod_1，各 11 × 9 米。两间教室之间是 Corridor_Pod_1，宽 3 米，完整长 64 米，样例只取西端 11 米。原点设在南侧教室的西南角，X 向东，Y 向北，Z 向上。
- [住宅楼](../../public/building-study/sources/ASHRAEMidriseApartment.osm)用底层、中间层和顶层表达建筑。演示时将中间层复制到缺省标高，再把住宅楼放置三次。住宅楼仅作环境参考，不分析住户或住宅室内。
- 两者是独立的参考建筑。道路、相对位置、树木、材质、教室门洞、延伸走廊、门牌、所有家具及相机位置均为演示补充。社区总图不代表实际街区。源文件不是现场建筑施工图。

## 怎么验证数字

两个假设机位高 2.85 米，水平视角为 94°，画幅为 16:9，朝向相反。剖视图故意切低了墙面。计算时恢复原来的墙高，在离地 1.2 米处按 0.1 米间隔采样。去掉走廊两侧各 0.1 米的边缘与柜体占地，保留 3,000 点。只有落在相机成像范围内、从镜头到采样点的线段没有先碰到物体的点才标为可见。教室和住宅内均不设采样点。两个模拟门洞按开门情形展示。

[计算结果](../../public/building-study/interior.json)中的 mask 按从西到东、由南到北排列，共 110 列 × 30 行。0 表示不可见，1 仅 A，2 仅 B，3 两者都可见，4 不参与计算。双机可见数等于 A 加 B 减去两者重叠的点。此处只做几何检查，没有训练新 AI 模型，也未实测识别效果。

| 方案 | 可见点 | 几何可见比例 |
| --- | ---: | ---: |
| A | 2,464 | 82.1% |
| B | 2,436 | 81.2% |
| A 与 B | 2,942 | 98.1% |

此结果只用于比较本例中的两个方案。要替换为具体学校，先取得授权的带比例尺楼层平面图或 BIM 模型，核对各楼层标高、墙柱、门洞、设备安装高度、镜头参数和必须遮挡的区域。优先现场复核出入口和视野边缘。房间尺寸、门洞或遮挡与假设不符时应重新计算。即使教室不参与计分，开门时也可能入镜，仍需现场检查隐私遮罩。

## 复现

在本目录执行。检查脚本只用 Python 标准库。重新建模与渲染使用 Python 3.11 和 bpy 4.3.0，渲染会替换同名输出。浏览器直接使用已提交的结果，无需本地安装 Blender。

```sh
python3 check.py
python3.11 -m venv /tmp/campus-model
/tmp/campus-model/bin/python -m pip install bpy==4.3.0
/tmp/campus-model/bin/python render.py interior
WIDTH=1080 SAMPLES=4 /tmp/campus-model/bin/python render.py community
/tmp/campus-model/bin/python export.py
python3 check.py
```

`model.py` 对两个固定源文件校验 SHA-256，并按本例的轴对齐、无旋转空间读取。它不适用于任意其他建筑。更换模型时应核对坐标系与房间命名，调整剖切边界、门洞与相机，再按新的测量条件重做视野检查。

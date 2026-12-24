# 工程复验

在 macOS 27.2.1（arm64）的独立目录里，仅放入本件的 `GT_23843.blend` 和 `verify.py`。使用 Blender 5.3.1 的出厂设置，关闭工程内自动执行，单线程启动。以下是实际运行的命令和脚本写出的 CHECK 原始输出。验收脚本正常退出，退出码为 0。脚本只在内存中改参数，不保存文件。

```sh
/Applications/Blender.app/Contents/MacOS/Blender --background --factory-startup --disable-autoexec --threads 1 --python-exit-code 1 --python verify.py --
```

其他系统请将可执行文件路径换成本机的 Blender。运行目录应是解压后的工程目录。在查看代码后按需手动运行，不需要在 Blender 首选项中放开自动执行。

```text
CHECK Blender 5.3.1 Python 3.13.13 Darwin arm64
CHECK source GT_23843.blend db7aa6bf78a055433923f2527b73c6fadcfa76db4081ce937ca42a8c4d7cca52
CHECK missing external files = 0; external dependencies = 0; executable text blocks = 0
CHECK node groups 8 nodes 241 links 331 materials 61 cameras 5
CHECK units METRIC 1.0 engine CYCLES device CPU threads 1
CHECK scenes 1 editable tree species 3 sites 239 Bezier path, separate trunks and foliage, material outputs: PASS
CHECK static scene: Geometry Nodes active, no animation, armature, simulation or baked nodes
CHECK woodland live tree instances 107 Abies 86 Populus 16 Acer 5
CHECK root projection max error m 8e-06 trail distance max error m 3e-06
CHECK survey radius m 2.0 roots 88 removed 33
CHECK survey radius m 0.0 roots 110 removed 11
CHECK survey radius m 1.99 roots 110 removed 11
CHECK survey radius m 4.0 roots 66 removed 55
CHECK survey radius m 10.0 roots 0 removed 121
CHECK unchanged retained sites 88 new sites in two columns 22
CHECK live translation, rotation and scale checked against site data: PASS
CHECK plan marks 121 removed crosses 33
CHECK plan marks 121 removed crosses 11
CHECK negative control: scale-only change remains 88 and fails 110-tree target
CHECK understory instances 14638
CHECK seed change / restore, density, slope, mix, scale, jitter and ground cover isolation: PASS
CHECK curve translated +3.5 m, valid trees 109 distance error m 3e-06
CHECK restored original transforms and species; source hash unchanged: PASS
```

工程采用 Blender 兼容的分段 Zstandard 无损压缩。渲染时的工程和交付工程解压后逐字节相同。解压后的数据为 58,251,430 字节，SHA-256 为 `b21b2b112c5c28b3bb1ef7dabaf560213ad4d5d8a1c6870063cce09c5db8746e`。上方 CHECK source 为直接下载所得文件的摘要。五张图仅调整了 PNG 存储压缩率，像素、尺寸和色彩信息不变。

## 如何看结果

- 107 株来自主林地的 239 个候选点，其中冷杉 86 株，白杨 16 株，赤槭 5 株。林下的 14638 个实例单独计数。远山和对岸林线是其他场景对象。
- 按点号从实例的实际 4 × 4 变换矩阵复核平移、旋转和缩放，使用原地形三角面及步道折线做独立距离计算。贴地最大误差 0.008 mm，水平距离最大误差 0.003 mm。
- 半宽从 2 m 改为 0 m，新增的 22 株位于 X 为 −2 m、2 m 两列。原有 88 株的点号、种类、坐标、缩放和朝向全都保持原值。
- 校准模式下将半宽改为 1.99、4 和 10 m，又分别得到 110、66 和 0 株。阈值等于 2 时边界列被剔除。
- 实景中将整条曲线沿 X 正向平移 3.5 m，保留树木变为 109 株。改回后对比全部实景记录和源文件摘要。

## 对保存后的答卷做交叉检查

在工作副本里打开校准模式，关闭根点图和仅保留根点，种子保持 127。将下表各状态分别另存，按 [README.md](README.md) 的答卷命令读取。表中是 Blender 5.3.1 对四份副本的实测结果。随包只交一份原始工程，复验者可自行另存这些状态。

| 步道半宽 | 树高系数 | 实际结果 | 退出码 |
|---:|---:|---|---:|
| 0 m | 1 | 110 株，原有 88 株不变，通过 | 0 |
| 1.99 m | 1 | 110 株，原有 88 株不变，等效解通过 | 0 |
| 2 m | 0.9 | 只有 88 株，正确拒绝 | 1 |
| 0 m | 0.9 | 有 110 株，但原有树木的变换不同，正确拒绝 | 1 |

脚本不覆盖原件，也不调整答卷。检查对象和字段的约定见操作说明。实际几何、原型质量与材质编辑体验仍可在 Blender 中人工查看。

## 图像对照条件

1. [01_Trail.png](images/01_Trail.png) 为 01 林缘机位的 Cycles 森林实景。展图采用 CPU 单线程、1600 × 900、最高 8 次采样、2 次光线反弹和降噪。工程内保留 1920 × 1080、16 次采样的复渲染设置。
2. [02_Nodes.png](images/02_Nodes.png) 为 Blender 的几何节点编辑器截屏。总控与子组都可在原文件中检查。
3. [03_Map.png](images/03_Map.png) 为实景根点图。04 正射机位位于 (0, 6.5, 65) m，正交缩放 64 m，俯视。光照和远景不参与计数。
4. [04_Grid88.png](images/04_Grid88.png) 与 [05_Grid110.png](images/05_Grid110.png) 为同一校准样方。04 正射机位恢复 (0, 0, 65) m 和 24.4 m 正交缩放。开启校准模式与根点图，仅改变半宽。
5. 三张检查图直接取自节点结果，保持图形和坐标。为避免阴影遮盖符号，临时只取检查材质的自发光颜色，隐藏远山等背景，用标准色彩变换和透明底。这些图像设置未写回主工程。默认实体模式用于检查几何，材质颜色和边界需在渲染视图中查看。

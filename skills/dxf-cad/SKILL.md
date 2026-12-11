---
name: dxf-cad
description: 用 dxf-cad MCP 的 21 个工具测量、核对、编辑 DXF/DWG 图纸：房产平面图面积量算（墙体层 + 门洞桥接 + 房间号文字关联）、闭合区域面积计算、实体查询与 CSV 导出、同坡屋面交线/三面投影、画图与标注。只要用户提到「量 CAD 图面积」「平面图房间面积」「DWG 量房」「核对图纸和测绘表」「DWG 转 CSV/PDF」「屋面交线」「画平面图」这类任务，即使没点名 dxf/dwg，也应使用此 skill。触发词：CAD 面积、平面图面积、DWG 量房、房产图测量、墙体面积、房间面积计算、dxf、dwg、ezdxf、量房。
---

# CAD 图纸量算与编辑（dxf-cad MCP）

前提：dxf-cad MCP 已连接（21 个 dxf_* 工具，参数细节看工具自身描述）。DWG 文件另需 LibreDWG（`brew install libredwg`），缺失时工具会返回安装提示。

## 第一步：摸清图纸（任何任务前先做）

1. `dxf_read(path)` → 版本、实体类型分布、图层列表、包围盒。
2. 判断单位（决定面积换算，错则全盘错）：
   - 图中墙厚/门窗宽在几百（200/240）量级 → **mm 单位**，面积 ÷1e6 得 m²
   - 坐标量级 ~1e5–1e6（测绘坐标）→ **米单位**，面积直接是 m²
   - 拿 `dxf_query` 查一个已知尺寸交叉验证（轴线间距通常 3600–4200mm）。
3. 识别墙体图层：房产图通常有专门「墙体」层（双线，内外皮相距约 200mm）；否则在图层列表里找 WALL/墙 字样。

## 房产平面图面积量算（已验证配方）

核心调用：

```
dxf_area(path, layer="墙体", snap_tol=10, close_gap="auto", max_regions=2000)
```

为什么每个参数都要（省掉任何一个都会量错）：

- **layer**：轴线、楼梯踏步、家具、标注等干扰线横穿房间，会把不同房间并成一个大区域；必须只留墙线。
- **close_gap**：门洞会断开内外两道墙皮，不桥接时门两侧房间会合并成一面。传 `"auto"` 时按图纸单位自动选档（mm 图 2500 / m 图 2.5 / cm 图 250）——**几何对角线优先**（mm 图对角线 ≥ 数千，压倒可能错误的 `$INSUNITS`），小对角线（米/厘米模糊区）才信 `$INSUNITS` 头变量；返回值带 `close_gap_used`/`close_gap_auto`/`unit_guess`/`unit_source` 供核对。桥接用 snap cell 均值代表点算对齐方向（不是原始端点——双线墙的窗洞处两皮也共线、间距也在门洞量级，原始端点会把两皮都桥了、窗洞两侧房间被并成一个面，继教学院 701-703 实测回归）。
- **snap_tol**：自动值 = 0.5–5 随图幅缩放；测绘坐标大图纸显式设 10。
- **min_area**：过滤门垛/填充碎面（按单位折算，如 0.5 m² 对应值）。
- **profile**（可选）：识别档位预设 `"clean"`/`"messy"`/`"scanned"`，打包 snap_tol/close_gap/min_area 默认值（**毫米基准，按图纸单位自动缩放**——米制图 snap_tol=10mm 是 0.01 不是 10 米）；显式传入的参数优先。返回值带 `profile` 注明用了哪档。
- **crop**（可选）：自动裁掉图框/指北针/远距离标注线，只保留主体绘图区（线段中点空间聚类取最大簇，不是长度阈值——长标注线不会被误判为结构线）。返回值带 `cropped`/`crop_bbox`。
- **grid_qc**（可选）：用独立的栅格 flood-fill 算法交叉核对总面积，返回 `grid_qc={dcel_inner_total, grid_total, deviation_pct, ...}`。栅格化用「墙线段 + 直接区域（闭合多段线/圆/填充）边界段」（否则直接区域被漏算 → 负偏差误报）。grid 口径含外轮廓面（flood-fill 无法区分内外），dev 为正属正常；|dev|>100% 提示墙线缺口、20~100% 提示粘连/栅格化误差。
- **collinear_merge**（可选）：墙线被画成多段、中间留小缝时开启，合并共线断线段防漏区域。共线判定是**真共线**（端点到参考线垂直距离 ≤ tol 且方向夹角 ≤ 10°，并查集聚类）——不是方向量化（量化塌缩会把横竖墙并进同组、整条墙线消失）。**只配合小 gap 使用**（close_gap 大时会误并跨门洞的平行墙段、破坏房间拓扑）。
- **pipeline_stats**：返回值带**全局**管线统计 `{segments_total, t_junction_splits, segments_merged, gaps_bridged, note}`——是全图级计数（不是单区域属性，故不放在每个区域上）。0 面积幻影环（悬臂链往返退化环）自动丢弃、不计入区域；孤立悬臂链的 dead 边按边数计（`segments_dead`），`segments_open` 公式守恒。

结果怎么用：

- `regions[{id, vertices, area, perimeter, centroid, bbox, is_outer, texts}]`：`texts` 是按「插入点所在最小区域」（嵌套取最内层）关联的房间号/面积文字——这就是「房间号 ↔ 实测面积」对照表。
- **is_outer**：建筑外轮廓面（外皮）。楼层「建筑面积」≈ 含本层文字的那个外皮面；内部房间面之和 ≈ 使用面积。
- `unmatched_texts`：没落进任何区域的文字（多为轮廓外标注），逐条检查。
- **多楼层图纸**：多张平面图在文件里横向并排。先按各 region 的 bbox x 范围把面归到各层（不同层的平面图 x 范围不重叠），再逐层汇总；跨层混算是量算事故的头号来源。
- 区域数量自查：某层房间数明显偏少 → 门洞没桥接或墙体层不全；区域多到离谱 → 有干扰线（换 `exclude_layers` 或 `layer`）。

## 与权威表（docx/xlsx）对照

- 容差：楼层轮廓 ±0.05 m²，房间 ±0.05–0.5%。
- 出现偏差时**先怀疑图纸，不怀疑表**（用户声明表为基准时）：
  - 图纸没画隔断 → 两房间合并成一个面；
  - 同号双拼房（如「505-507上空」的面实际位于 6F 平面图）→ 到正确楼层的 x 范围里找面，`is_outer` 是 `None` 不是 `False`，比较用 `bool()`；
  - 图纸与实测数据本身不一致（如某段墙在图上画偏了几米）；
  - 外皮面外漏（+2–6%）→ 外皮口径 vs 墙中/内皮口径。
- 每个偏差给出具体解释（哪个房间、差多少、什么原因），不要只报偏差率。

## 其他高频任务速查

- **查实体**：`dxf_query`（types/layer/text_contains 过滤）→ handle + 完整几何摘要；任何删除/修改的前置步骤。
- **批量导出**：`dxf_extract`（types/layer/text_contains 过滤）→ utf-8-sig CSV，Excel/WPS 直开；实体多时用它，别塞 MCP 响应。
- **画图**：`dxf_draw`（line/polyline/rectangle/circle/arc/ellipse/point/text/mtext，文件不存在自动创建）→ 需要时 `dxf_dimensions` 加标注、`dxf_hatch` 填充、`dxf_splines` 样条、`dxf_blocks` 图块。
- **中文文字**：先 `dxf_styles` 建中文样式（宋体/黑体等 TTF 预设），text/mtext 传 `style`；默认 Standard 挂 txt.shx 无中文字形，CAD 里必乱码。
- **屋面**：`dxf_roof_solve`（同坡屋面交线）/ `dxf_roof_three_view`（三面投影纸面坐标，输出可直接喂 `dxf_draw`）。
- **预览/交付**：`dxf_render` → PNG；`dxf_export_pdf` → 矢量 PDF；`dxf_convert_dwg` 转 DWG（推荐 r2000，r2004 回读不完整）；`dxf_open_in_autocad` 本机打开。
- **回滚**：`dxf_delete`/`dxf_modify`/`dxf_layers` 落盘前自动滚动备份（5 槽），`dxf_restore(slot=1)` 回最近一次修改前。

## 已知陷阱

- `dxf_area`：θ 形（两节点间三条边）只追踪到部分区域；自交区域返回带符号净面积并标 `self_intersecting=true`；8 字形自动拆成两个区域。
- 文字关联按**插入点**而非视觉中心：靠近区域边界的文字可能落进相邻区域——对照表对不上时先查这个。
- 面积单位 = 绘图单位²，工具不做单位换算，量级判断后自行折算。
- 尺寸标注的预览渲染是 ezdxf 简化实现，与 AutoCAD 终显可能有差异（如 angular 可能显示补角），以 CAD 打开为准。
- 修改类工具改的是实体属性；坐标/几何重画优先 `dxf_draw` 新实体 + `dxf_delete` 旧实体。

## 与 building-area-report 的分工

本 skill 管「图纸量算 → 数字」；`building-area-report` 管「测绘 Excel → Word 面积计算表」（K 值分摊、分层汇总）。典型完整流程：`dxf_area` 量算 → `dxf_extract` 导出 CSV → 与测绘表逐层/逐房对照并解释偏差 → 需要出报告时交给 building-area-report。

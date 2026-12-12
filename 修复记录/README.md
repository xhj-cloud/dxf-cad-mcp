# 修复记录索引

每次修复/更改单独一个带日期前缀的 md 文件。

| 日期 | 文件 | 摘要 |
|------|------|------|
| 2026-12-12 | [2026-12-12-缩放后空白图extents修复.md](2026-12-12-缩放后空白图extents修复.md) | 缩放/编辑后 DXF 打开空白：ezdxf saveas 的 update_extents 把 msp.dxf.extmin/extmax（DWG 转来常为哨兵值 ±1e20）抄进头部 $EXTMIN/$EXTMAX → CAD 取景非法空白；新增 _sync_modelspace_extents 助手接入 8 个改几何工具，连带修掉 dxf_draw/dxf_dimensions 静默失效的 msp.zoom_extents()；test +3 断言 75/75；桌面 9 张缩放图就地修复 |
| 2026-12-12 | [2026-12-12-图纸缩放.md](2026-12-12-图纸缩放.md) | 新增第 22 个工具 `dxf_scale`：按用户告知比例整体/按图层缩放几何（factor 倍数 或 from_scale/to_scale 即 1:N 的 N）；半径/字高/块引用/填充图案/标注测量值自动等比更新；HATCH 图案靠 transform 自动缩放（修掉手动双重缩放）；参数缺失硬报错提示先问用户；skill 加「参数须用户告知」专节；test_client3 新增 [9] 20 项断言，72/72 全绿 |
| 2026-12-11 | [2026-12-11-对抗性修复.md](2026-12-11-对抗性修复.md) | dxf_area 对抗性修复：单位估计改几何对角线优先（家具密集图/错误 INSUNITS 不再误判）、_merge_collinear 真共线判定（横竖墙不互并、端点投影选对）、_close_gaps 回退 snap 代表点（原始端点误并窗洞两侧房间）、grid_qc 含直接区域边界、悬臂链幻影过滤 + dead 边按边数计、profile 毫米基准按单位缩放、provenance 改名 pipeline_stats、>30000 段 preprocess_skipped 标记；dxf_draw/dxf_dimensions 自动 zoom_extents + 几何校验警告；test_client3 新增 [7b][7c][7d] 52/52 全绿，继教学院实测图全对 |
| 2026-11-11 | [2026-11-11-量与核升级.md](2026-11-11-量与核升级.md) | 量与核升级（v0.6.0）：dxf_area（DCEL 面追踪 + 文字关联 + close_gap 门洞桥接 + exclude_layers）、dxf_extract（CSV 核对导出）、dxf_query 几何/DWG 增强；收录 dxf_styles 与屋面交线两工具；继教学院 7 层实测图对照修正版面积表验证（楼层轮廓 8/9 精确，房间 19 精确+16 接近） |
| 2026-09-30 | [2026-09-30-图层状态控制.md](2026-09-30-图层状态控制.md) | dxf_layers 增加 关闭/冻结/锁定 状态控制；dxf_read 图层列表带状态与颜色；发现并规避 ezdxf 图层 off 编码与 *D 标注预览颜色问题（v0.5.0） |

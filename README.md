# dxf-cad-mcp

轻量级 **DXF CAD MCP 服务器**：让任何 AI agent（Claude / dsh / Cursor …）通过 MCP 协议
画工程图，不依赖 CAD 图形界面。

```
创建 DXF → 绘制实体/标注/填充/图块 → 图层管理 → 检查图纸
        → 面积测量 / 数据导出 → 屋面交线求解 → PNG 预览 / PDF 导出
        → 一键打开到 CAD
```

- **跨平台**：macOS / Windows / Linux 均可运行（DXF 是 Autodesk 公开规范的交换格式）
- **纯本地**：ezdxf + matplotlib，不需要网络，不需要 CAD 授权即可生成图纸
- **DWG 输出**：`dxf_convert_dwg` 一键 DXF→DWG（LibreDWG，DWG 是专有格式，ezdxf 写不了）
- **macOS + AutoCAD 友好**：内置中文字体（.ttc）与 "白/黑" 双色（ACI 7）渲染修复

## 为什么走 DXF 路线

- AutoCAD for Mac **没有** AppleScript / COM / .NET 接口，直接操控 UI 不可行
  （Windows 上的 CAD MCP 项目大多依赖 COM，难以移植）
- DXF 是公开交换格式：ezdxf 纯本地读写，生成的图纸任何 CAD 软件都能打开
  （AutoCAD / LibreCAD / QCAD / FreeCAD …）
- **"以文件为中心"** 的架构：稳定、可验证、可回放——PNG/PDF 预览与 CAD 终显互相对照

## 特性

- 22 个 MCP 工具，覆盖完整 2D 绘图 + 编辑 + 测量/核对工作流（见下表）
- **量与核**：`dxf_area` 识别闭合区域算面积并把区域内文字关联到区域
  （支持 DWG、墙体双线+门洞桥接、楼层/房间级核对）；`dxf_extract` 把
  实体批量导出 CSV 供 Excel 核对；`close_gap="auto"` 按图纸单位自动选档，
  `collinear_merge` 合并共线断线段（墙线画成多段留缝时防漏区域）
- **图纸缩放**：`dxf_scale` 按用户告知的比例（1:20→1:10 或直接倍数）整体/
  按图层缩放几何，半径/字高/块引用/填充图案/标注测量值自动等比更新
- **屋面交线**：`dxf_roof_solve` / `dxf_roof_three_view` 同坡屋面交线求解与
  三面投影（第一角法），纸面坐标可直接喂 `dxf_draw`
- **图层状态控制**：关闭（不显示不打印）/ 冻结（不显示且不参与重生成）/
  锁定（显示但不能编辑），渲染预览与 AutoCAD 行为一致
- **编辑闭环**：`dxf_query` 定位 → `dxf_modify`/`dxf_delete` 修改 →
  自动滚动备份（.bak1~.bak5）→ `dxf_restore` 一键回滚，所有改文件的
  工具（含绘制类）落盘前自动备份
- 9 种基础实体 + 5 种尺寸标注 + 27 种标准填充图案 + 样条 + 图块
- 颜色三种写法：ACI 数字 / 颜色名（`"red"`）/ `#RRGGBB` 真彩色
- 内置标准线型：Dashed / Center / Hidden / Phantom / Dashdot
- PNG 预览 + 矢量 PDF 导出（auto 自适应或 A4/A3/A2 横版）
- 中文渲染：启动时自动注册系统 CJK 字体，中文标注/文字预览不空白

## 工具列表（22 个）

| 工具 | 说明 |
|------|------|
| `dxf_create` | 创建空 DXF（版本 R12~R2018，默认 R2010） |
| `dxf_draw` | 追加实体：line / polyline / rectangle / circle / arc / ellipse / point / text / mtext；文件不存在自动创建，引用的图层自动创建；保存前自动 zoom_extents（新实体不会落在视图外）；批量几何校验（零长度线/自交多段线/重复点给警告） |
| `dxf_dimensions` | 追加尺寸标注：linear / aligned / radius / diameter / angular；返回每个标注的实测值；保存前自动 zoom_extents |
| `dxf_hatch` | 追加填充：solid 实底 / ANSI31 等标准图案；闭合多边形边界 |
| `dxf_splines` | 追加样条线（过拟合点集的 2/3 阶样条） |
| `dxf_blocks` | 定义图块（内含 `dxf_draw` 同款实体）并插入引用（旋转/缩放） |
| `dxf_layers` | 创建/更新/**重命名/删除**图层（颜色：ACI 数字 / 颜色名 / #RRGGBB；线型：Continuous/Dashed/Center/Hidden/Phantom/Dashdot；状态：`on`/`frozen`/`locked`；非空图层删除受保护） |
| `dxf_read` | 检查图纸（**DXF / DWG 均支持**）：版本、实体统计、类型分布、包围盒、图层（含开关/冻结/锁定状态与颜色）；DWG 经 LibreDWG 自动转读 |
| `dxf_query` | 查找实体（按类型/图层/handle/文字子串），返回 handle + 类型 + 图层 + 摘要；编辑类工具的前置定位 |
| `dxf_delete` | 删除实体（handle/类型/图层；删 DIMENSION 时同步清空其 *D 图形块） |
| `dxf_modify` | 修改实体：图层/颜色/线型/文字内容 + 移动/绕点旋转/绕点缩放 |
| `dxf_scale` | **图纸缩放**：按用户告知的比例整体/按图层缩放几何（`factor` 倍数 或 `from_scale`/`to_scale` 即 1:N 的 N，factor=from/to）；半径/字高/块引用/填充图案/标注测量值自动等比更新；缩放参数缺失会报错提示先问用户 |
| `dxf_restore` | 从自动滚动备份（.bak1 最新 ~ .bak5 最旧）恢复文件 |
| `dxf_render` | 渲染 PNG 预览（ezdxf + matplotlib，不需要打开 CAD） |
| `dxf_export_pdf` | 导出矢量 PDF（线条/文字保持矢量，可 auto 自适应或 A4/A3/A2 横版） |
| `dxf_convert_dwg` | DXF → DWG 转换（LibreDWG dxf2dwg，纯本地；版本 r12/r14/r2000/r2004，默认 r2000） |
| `dxf_open_in_autocad` | 用 macOS `open` 打开到本机 AutoCAD（自动找 /Applications/Autodesk 下的实例，完整版优先） |
| `dxf_styles` | 创建/更新/删除文字样式（中文显示正确的关键：挂宋体/黑体/楷体/仿宋/gbcbig 中文 TTF/SHX 字体） |
| `dxf_roof_solve` | 【算图】同坡屋面交线求解（纯计算）：已知檐线 H 面投影 + 坡角 α，返回屋脊/檐沟 3D 交线，自动处理内凹檐线 |
| `dxf_roof_three_view` | 【算图】同坡屋面三面投影（第一角法）：H/V/W 纸面坐标 + 逐段可见性 + 45° 辅助线，可直接喂 `dxf_draw` |
| `dxf_area` | 【量】识别闭合区域算面积 + 文字关联（DXF/DWG）：闭合折线/圆/填充直接算；LINE 墙线走 DCEL 面追踪围合房间，8 字形拆分，`close_gap` 桥接门洞（支持 `"auto"` 按图纸单位自动选档：几何对角线优先、`$INSUNITS` 兜底），`exclude_layers` 排除轴线等干扰层，`is_outer` 标外边界面，`collinear_merge` 合并共线断线段（真共线判定，横竖墙不互并），`profile` 档位预设（clean/messy/scanned，毫米基准按单位缩放），`crop` 主体绘图区自动裁切（中点聚类），`grid_qc` 网格 flood-fill 交叉核对（含直接区域边界），返回值带全局 `pipeline_stats` 溯源统计；0 面积幻影环自动丢弃、悬臂链 dead 边按边数计 |
| `dxf_extract` | 【核】把实体批量导出 CSV（utf-8-sig，Excel 直接打开）：按类型/图层/文字过滤，含几何摘要列，供面积表核对 |

## 快速开始

```bash
git clone <repo-url> dxf-cad-mcp && cd dxf-cad-mcp
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt     # mcp<2, ezdxf, matplotlib
```

> 可选：`dxf_convert_dwg` 依赖系统安装 **LibreDWG**（提供 `dxf2dwg` 命令）：
> `brew install libredwg`（macOS）/ `apt install libredwg`（Debian/Ubuntu）。
> 未安装时该工具返回安装提示，其余 20 个工具不受影响。
> `dxf_read` / `dxf_area` / `dxf_extract` 等**读取 DWG** 的工具同样依赖
> LibreDWG（`dwg2dxf`）。

或者直接作为包安装（附带 `dxf-cad-mcp` 命令）：

```bash
pip install .        # 或 pipx install .
```

**不经 MCP 先试一把**（生成一张带标注/填充/图块的示例图）：

```bash
.venv/bin/python examples/quickstart.py
# 输出 examples/quickstart.dxf / .png / .pdf
```

## 接入 MCP 客户端

服务器使用 **stdio** 传输，在任何支持 MCP 的客户端里配置命令行即可。

dsh（`~/.dsh/profiles/web/cordis.patch.yml`）：

```yaml
- insert:
    - id: mcp-dxf-cad
      name: '@deepseek-ai/dsh-mcp-client'
      config:
        serverName: dxf-cad
        transport: stdio
        command: /path/to/dxf-cad-mcp/.venv/bin/python
        args: ['/path/to/dxf-cad-mcp/server.py']
        cwd: /path/to/dxf-cad-mcp
        toolCallTimeoutMs: 120000
```

通用 MCP 客户端（Claude Desktop / Cursor 等）：

```json
{
  "mcpServers": {
    "dxf-cad": {
      "command": "/path/to/dxf-cad-mcp/.venv/bin/python",
      "args": ["/path/to/dxf-cad-mcp/server.py"]
    }
  }
}
```

## dsh skill

`skills/dxf-cad/SKILL.md` 把本项目的量算配方沉淀成 dsh skill：房产图
`layer=墙体 + close_gap=2500` 参数模板、单位判断（mm vs 测绘米坐标）、
多楼层按 x 范围分层的汇总方法、与测绘权威表对照的偏差归因、21 工具速查
与已知陷阱。在 dsh 里说「量 CAD 图面积 / 核对图纸和测绘表」即会触发。

注册（源码在本仓库，软链到用户级 skill 根，改仓库即生效）：

```bash
ln -s /path/to/dxf-cad-mcp/skills/dxf-cad ~/.agents/skills/dxf-cad
```

## 测试

```bash
.venv/bin/python test_client.py     # 端到端（第一批）：基础实体 + 渲染
.venv/bin/python test_client2.py    # 端到端（第二批）：标注/填充/样条/图块 + PDF
.venv/bin/python test_client3.py    # 端到端（量与核）：面积追踪/文字关联/CSV/DWG/实测房产图
```

`test_client3.py` 含 12 个 section、72 项断言：闭合折线/圆/填充直接面积、
T 形节点房间追踪、120×90 网格 900 格、`dxf_extract` CSV、真实 DWG（弘毅1）、
悬臂线段、门洞自动档+共线断线、profile/crop/grid_qc/溯源、对抗性回归
（单位估计/共线真判定/幻影过滤/悬臂统计）、**继教学院 7 层实测房产图**
（墙体双线+门洞桥接，楼层轮廓与 `继教学院房产面积计算表（修正版）.docx`
逐层对照：2/5/7 楼轮廓与 6 个房间面积精确到 0.01）、以及 **`dxf_scale`
图纸缩放**（from/to 与 factor 两模式、layer 过滤、scale_about 中心、
HATCH 图案非双重缩放、dxf_area 测量随缩放 ×factor²、备份回滚）。
实测 DWG 不在本机时自动跳过该 section。

测试产物输出到 `test_output/`（已 gitignore）。

## 已知限制

- 仅 2D：无参数化实体/约束/动态块（DXF 格式本身不含这些数据）
- DXF 写入版本最高 R2018（AC1032），AutoCAD 2018+ 均可读取
- 标注预览使用 ezdxf 简化渲染器，与 CAD 显示可能有差异（AutoCAD 打开时按
  定义点重新渲染，**以 CAD 显示为准**）
- 标注预览颜色：`*D` 几何块实体默认 ByBlock，预览按块所在图层（0）解析，
  放在彩色标注层的标注预览仍显示白色——给 `*D` 块实体设显式颜色即可让
  预览跟随；AutoCAD 中按 ByLayer 渲染，终显正确
- 填充边界仅支持闭合多边形（圆形/弧线边界暂不支持）
- 仅 model space；布局/图纸空间未实现
- `dxf_convert_dwg` / DWG 读取走 LibreDWG 开源实现，成熟度低于 Autodesk 官方：
  MATERIAL / MLEADERSTYLE 等专有对象自动跳过（不影响几何）；转换前会把 MTEXT
  旋转角归零（绕开 LibreDWG 解析 bug），AutoCAD 打开后标注文字按定义点重渲染，
  显示不受影响
- LibreDWG 0.14 的 **r2004 往返不完整**（转出 DXF 缺 EOF，读回即失败）：
  `dxf_convert_dwg` 会回读验证并标 `verified=false`，`dxf_read` 返回明确错误；
  DWG 转换/读取建议用 r2000
- `dxf_open_in_autocad` 仅 macOS（依赖 `open` 命令）
- mcp SDK 固定 `<2`：2.x 把 FastMCP 改名 MCPServer，与 v1 客户端生态不兼容
- `dxf_area` 墙线追踪假设：线段在端点处相接（T 形/X 形交叉自动拆开、重合边
  自动合并）。**门洞**（墙体双线在门洞处断开、门两侧本应连通）需用
  `close_gap` 桥接，否则相邻房间会合并成一个大面；**轴线/楼梯踏步/尺寸线**
  等非墙体线会切断房间，用 `layer` 或 `exclude_layers` 只留墙体线。
  `close_gap="auto"` 按图纸单位自动选档（mm 图 2500 / m 图 2.5 / cm 图 250）：
  几何对角线优先（mm 图对角线 ≥ 数千，压倒可能错误的 `$INSUNITS`），小对角线
  才信头变量；返回值带 `unit_guess`/`unit_source`。桥接用 snap 代表点算对齐
  （非原始端点——双线墙窗洞处两皮也共线，原始端点会误并窗洞两侧房间）。
  `collinear_merge=True` 合并共线断线段（真共线判定：垂距 ≤ tol 且夹角 ≤ 10°，
  横竖墙不互并），但 close_gap 较大时会误并跨门洞的平行墙段、破坏房间拓扑
  ——只建议配合小 gap（≤ 典型断缝尺度）使用。`profile` 预设值是毫米基准、
  按图纸单位缩放。0 面积幻影环自动丢弃、悬臂链 dead 边按边数计。
  自交区域报带符号净面积并标 `self_intersecting=true`；theta 形（两节点间
  三条边）可能只追踪到部分区域；线段 > 30000 跳过预处理直接追踪
  （`preprocess_skipped=true`）
- `dxf_area` 面积单位 = 绘图单位²：mm 绘图 ÷1e6 = m²；**测绘米坐标**图
  （坐标量级 ~1e6）面积即 m²，无需换算

## 项目结构

```
dxf-cad-mcp/
├── server.py            # MCP 服务器（22 个工具：绘图/编辑/测量/核对/屋面/缩放）
├── examples/
│   └── quickstart.py    # 直调示例（无需 MCP 协议）
├── test_client.py       # 端到端测试（第一批）
├── test_client2.py      # 端到端测试（第二批）
├── test_client3.py      # 端到端测试（量与核 + 实测房产图对照）
├── skills/dxf-cad/      # dsh skill：量算配方（软链注册到 ~/.agents/skills）
├── 修复记录/            # 每次修复/更改的带日期 md 记录（README.md 为索引）
├── requirements.txt
├── pyproject.toml
├── LICENSE              # AGPL-3.0
└── README.md
```

## 修复记录

详见 [修复记录/](修复记录/README.md)（每次修复/更改的带日期记录）。

## License

[AGPL-3.0](./LICENSE)

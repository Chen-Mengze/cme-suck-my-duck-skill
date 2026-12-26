# 字段目标核实规范（不自带已核实条目）

本 Skill **不预置任何已核实字段目标**。每次生成参数前，必须针对当前报错实例的目标类与字段，从以下**指定来源**之一现场核实：

1. 目标 MOD 或 MC 的公开代码仓库
2. 用户 jar 的 `javap`
3. linkie
4. mappings.dev

禁止凭记忆、历史案例或本仓库示例推断 SRG / intermediary / official 名。写错时的实际表现分两类：

- **类名或字段名写错**：不会报错，`WrapContainerTransformer` 静默不插桩（日志中只有 `Found class ...`、DEBUG 级 `Visit field ...`，无 `Injected.` 与修改记录）。
- **字段名匹配但类型 descriptor 或 `phase`（static/nonstatic）不符**：`WrapContainerTransformer` 输出 ERROR 级 `Failed to verify type/phase. Expected: ... Found: ...`，并置 `exit=true` 停止 `CMESuckMyDuck-Log` 日志线程（不退出 JVM），此后不再记录容器操作。

字段的 mapping 命名体系（SRG / intermediary / official）必须与报送方的加载器与 MC 版本一致。

## 核实结果记录格式

核实通过后，将结果随本次补采参数直接给出，并注明核实来源与核实日期（不写入本仓库）：

| 目标实例 | 类内部名 | 字段名（含命名体系） | 类型 | phase | 运行时命名空间 | 核实来源 / 交叉核实来源 | 核实日期 |
|---|---|---|---|---|---|---|---|
| MC <版本> + <加载器> | `<类/内部/名>` | `<字段名>` | `Map` | `nonstatic` | `<srg17 / srg16 / intermediary / official / named>` | <指定来源> / <第二个独立来源> | YYYY-MM-DD |

## 命名空间消歧与交叉校验（强制，防「字段列选错」）

**根因**：mappings.dev / mappings.mcio.dev / linkie 等映射站把 obf、Yarn、MCP 语义名（`field_<id>` / `func_<id>`）、Mojang 语义名、official 编号名（`f_<id>_` / `m_<id>_`）并列在同一张表里。按列名直觉取 `field_<id>` 会把**只见于开发环境反编译的 MCP 语义名**写进生产 `-javaagent` 参数；该字段在运行时的字节码中不存在，agent 静默不插桩、日志里没有任何 `[Modify]`，极易误判为「无竞争」。

**强制判据（按崩溃栈实际显示的方法名前缀反推运行时命名空间，字段名必须与之同体系）**：

| 运行时命名空间 | 适用实例 | 崩溃栈方法前缀 | 同体系字段前缀 | 易混淆列（禁止误取） |
|---|---|---|---|---|
| `srg17` | Forge 1.17+（含 1.20.1）生产环境 | `m_<id>_` | `f_<id>_` | `field_<id>`（MCP 语义名）、`goals` 等语义名 |
| `official` | Mojang 官方编号映射 1.14–1.20.4 | `m_<id>_` | `f_<id>_` | Yarn `method_`/`field_`、MCP `field_` |
| `srg16` | Forge ≤1.16.5 生产环境 | `func_<id>` | `field_<id>` | `f_<id>_`（1.17+ 命名）、obf 单字母 |
| `intermediary` | Fabric 全版本 | `method_<id>` | `field_<id>` | `func_`/`field_`（Forge SRG 语义名）、Yarn 语义名 |
| `named` | Yarn / Mojang 1.20.5+ / MCP 语义名 | 语义名 | 语义名 | 编号名 |

**交叉校验硬门槛**：凡以映射站（mappings.dev／linkie 等）为主来源，必须再用第二个独立来源复核同一字段，二选一优先：
1. MinecraftForge 官方 MCPConfig 对应版本的 `config/joined.tsrg`（`https://maven.minecraftforge.net/de/oceanlabs/mcp/mcp_config/<MC_VERSION>-<MCP_VERSION>/mcp_config-<MC_VERSION>-<MCP_VERSION>.zip`）：按崩溃栈的 obf 类简名或类名定位类块（如 1.20.1 `GoalSelector` 对应 `bmw`），检查同块内 `\t<obf字段> <srg字段>` 与崩溃栈方法名 `<obf方法> <描述符> <srg方法>` 是否同属一个块；
2. 用户 jar 的 `javap -p`（生产环境重映射后的实际类）。

**反例（已发生过的真实错误，勿重犯）**：MC 1.20.1 Forge 47.4.23 崩溃栈 `GoalSelector.m_186081_(GoalSelector.java:118)`，被误取 `GoalSelector.field_6461`（mappings.dev 第 3 列 MCP 语义名）。官方 `config/joined.tsrg` 中 `bmw` 类块内为 `d f_25345_ 25345` 与 `a (Z)V m_186081_ 186081`，生产运行时正确字段名为 `f_25345_`（`Set<WrappedGoal>`，实现 `LinkedHashSet`）。

脚本侧已有机械防呆：`--stack-method <崩溃栈方法名>`（或 `--namespace`）与 `--cross-check-source <第二来源>`。命名空间不符或映射站单源未交叉核实时脚本直接拒绝生成参数；输出中同时回显命名空间、MC 版本与交叉来源供复核。

## 核实步骤

1. 从崩溃栈确定容器所在类与**实际方法名**，按上表判定运行时命名空间；按加载器/版本确定该命名空间下的字段名体系。
2. 用上述四个指定来源之一核对字段存在、字段名、descriptor 与 static 标志；descriptor 必须与 `usage.md` 第 2 节对应 `Type` 精确一致；映射站主来源须按上表完成第二个独立来源交叉校验。
3. 核实通过后，以 `--verified-source` 注明具体出处、`--cross-check-source` 注明交叉来源、`--stack-method` 注明崩溃栈方法名，再运行脚本生成参数；未核实则输出「字段名未核实」并停止生成。
4. 代码仓库自身给出的示例（如 `CMESuckMyDuck.main()` 中的 `ReloadableResourceManager;f_203816_;List;nonstatic`）只能说明参数格式，**不等于针对报送方版本的已核实目标**，不得直接套用。

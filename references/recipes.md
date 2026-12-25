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

| 目标实例 | 类内部名 | 字段名（含命名体系） | 类型 | phase | 核实来源（URL / 命令） | 核实日期 |
|---|---|---|---|---|---|---|
| MC <版本> + <加载器> | `<类/内部/名>` | `<字段名>` | `Map` | `nonstatic` | <指定来源> | YYYY-MM-DD |

## 核实步骤

1. 从崩溃栈确定容器所在类；按加载器判断应使用的命名：Forge 旧映射 SRG、Fabric intermediary、NeoForge 1.20.5+ / Forge 1.20.5+ 与 Fabric 1.21.7+ 的 official 名。
2. 用上述四个指定来源之一核对字段存在、字段名、descriptor 与 static 标志；descriptor 必须与 `usage.md` 第 2 节对应 `Type` 精确一致。
3. 核实通过后，以 `--verified-source` 注明具体出处再运行脚本生成参数；未核实则输出「字段名未核实」并停止生成。
4. 代码仓库自身给出的示例（如 `CMESuckMyDuck.main()` 中的 `ReloadableResourceManager;f_203816_;List;nonstatic`）只能说明参数格式，**不等于针对报送方版本的已核实目标**，不得直接套用。

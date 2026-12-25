# 已核实字段目标表

本表只收录**经公开来源核实**的容器目标，供 `scripts/build_agent_args.py` 生成参数时引用。核实来源限四类：目标 MOD / MC 的公开代码仓库、用户 jar 的 `javap`、linkie、mappings.dev。记录字段的 mapping 命名体系（SRG / intermediary / official）必须与报送方的加载器与 MC 版本一致。

**预置条目仅限下表已核实项。** 不要凭记忆补写 SRG / intermediary / official 名；字段名写错会静默不插桩，日志看似正常但没有修改记录。

## 收录格式

| 目标实例 | 类内部名 | 字段名（含命名体系） | 类型 | phase | 核实来源（URL / 命令） | 核实日期 |
|---|---|---|---|---|---|---|
| 示例：MC <版本> + <加载器> | `<类/内部/名>` | `<字段名>` | `Map` | `nonstatic` | <公开来源> | YYYY-MM-DD |

## 已核实条目

| 目标实例 | 类内部名 | 字段名（含命名体系） | 类型 | phase | 核实来源（URL / 命令） | 核实日期 |
|---|---|---|---|---|---|---|
| MC 1.20.1 + Forge（SRG，m_* 方法名同族） | `net/minecraft/client/sounds/SoundEngine` | `f_120226_`（`instanceToChannel`，`Map<SoundInstance, ChannelAccess$ChannelHandle>`） | `Map` | `nonstatic` | mappings.dev `https://mappings.dev/1.20.1/net/minecraft/client/sounds/SoundEngine.html`（表格末列 SRG） | 2026-12-13 |
| MC 1.20.1 + Forge（SRG） | `net/minecraft/client/sounds/SoundEngine` | `f_120227_`（`instanceBySource`，`Multimap<SoundSource, SoundInstance>`） | `Multimap` | `nonstatic` | 同上 | 2026-12-13 |

判读提示（`f_120226_`）：该 Map 在 `SoundEngine.updateCategoryVolume`（SRG `m_120260_`）与 `tick` 里被 `forEach` 迭代，写入（`remove`）常发生在 `ChannelHandle.execute` 派发的 `Sound engine` 线程；栈顶落在 `HashMap.forEach` + `SoundEngine.m_120260_(SoundEngine.java:126)` 时，容器即本条目。

## 核实步骤

1. 从崩溃栈确定容器所在类；按加载器判断应使用的命名：Forge 旧映射 SRG、Fabric intermediary、NeoForge 1.20.5+ / Forge 1.20.5+ 与 Fabric 1.21.7+ 的 official 名。
2. 用四个合法来源之一核对字段存在、字段名、descriptor 与 static 标志；descriptor 必须与 `usage.md` 第 2 节对应 `Type` 精确一致。
3. 核实通过后写入本表，再用脚本生成参数；未核实则输出「字段名未核实」并停止生成。
4. 代码仓库自身给出的示例（如 `CMESuckMyDuck.main()` 中的 `ReloadableResourceManager;f_203816_;List;nonstatic`）只能说明参数格式，**不等于针对报送方版本的已核实目标**，不得直接套用。

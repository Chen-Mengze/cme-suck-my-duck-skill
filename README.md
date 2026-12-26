# cme-suck-my-duck-skill

> Java / Minecraft 运行时取证 Skill：按诊断目标生成 `-javaagent` 补采参数、核实字段与方法名、判读 `CMESuckMyDuck.log`。
> 仓库名带 `-skill` 后缀，以与上游模组源码仓库 [Viola-Siemens/CME-Suck-My-Duck](https://github.com/Viola-Siemens/CME-Suck-My-Duck) 明确区分；Skill 标识仍为 `cme-suck-my-duck`。
> 名称 `cme-suck-my-duck` 为历史遗留；实际能力覆盖 CME / IOOBE 容器写入追踪、方法入口与返回值追踪、日志筛选、插桩核验与字节码导出。

---

## 项目定位

本仓库是**通用化的 Skill 定义与参数生成工具**，不包含 agent jar 本体，也不包含上游源码。上游 `Viola-Siemens/CME-Suck-My-Duck` 是 AGPL-3.0 的模组/Java Agent 实现；本仓库是独立的 MIT Skill 定义，仅提供调用规则、字段目标核实规范与参数生成脚本（不自带已核实条目，须从指定来源现场核实），jar 由使用者自行部署到目标实例。

| 维度 | 说明 |
| --- | --- |
| 适用场景 | 静态日志不足以定责或反推逻辑时的二次运行时取证 |
| 上游实现 | [Viola-Siemens/CME-Suck-My-Duck](https://github.com/Viola-Siemens/CME-Suck-My-Duck)（AGPL-3.0）—— 上游 README 已过期，不得作为参数口径；模组参数与系统属性的最新准确说明见 [MC 百科](https://www.mcmod.cn/class/17502.html)（并与源码交叉核对） |
| 配套规则 | [Minecraft Errors Help AI Workspace](https://github.com/Chen-Mengze/Minecraft-Errors-Help-AI-Workspace) |
| 许可 | MIT |

## 能力一览

| 当前缺什么线索 | 使用的能力 |
| --- | --- |
| 某段逻辑怎么走的、某类实际字节码长什么样 | `output_class_binary` + `dump-classes` 导出 `.class` 后反推逻辑 |
| 某函数被谁调用、何时调用、调用时状态 | `inject` + `trace_message_factory` / `trace_id_updater` |
| 某容器谁在写、是否边遍历边改 | `container` / `local` + `log_strategy` / `signature_filter` |
| 某方法副作用是否是问题根源 | `inject_directly_return` 短时隔离实验（非修复） |
| 日志太多或太少 | `log_level`、`signature_filter`、`ignore_threads`、`whitelist_constructor_stacktrace`、`file_max_entries` 等降噪／补充；每实例一份的高频容器（每实体/每区块各持一份）先用 `whitelist_constructor_stacktrace` 限定包装实例，再抬高 `file_max_entries`，不以 `signature_filter` 砍迭代记录 |

**CME 单趟原则**：`ConcurrentModificationException` / 迭代器失效类崩溃，容器模式一趟即为完整证据（每条 `[Modify]` 记录自带线程名与调用栈），默认不追加注入趟。

**鸵鸟模式禁令**：`transform_to_thread_safe=true` 仅掩盖问题，**除非用户明确说明用于实际规避，否则永不使用，也不用于排查／补采**。

## 目录结构

```text
.
├── SKILL.md                    # Skill 定义：核心原则、能力选择、取证流程与判读口径
├── references/
│   ├── usage.md                # 与上游源码逐项核对的参数用法与差异
│   └── recipes.md              # 字段目标核实规范（不自带已核实条目）
├── scripts/
│   └── build_agent_args.py     # 参数生成脚本
├── LICENSE                     # MIT License
└── README.md                   # 本文件
```

## 使用方式

1. 通过当前 harness 的 Skill 加载机制安装或加载本仓库，无需绑定特定本地目录。
2. 采集器 jar 由使用者按上游发布渠道获取并自行放入目标实例；本仓库不留存 jar，也不在本地执行采集器。
3. 需要生成取证参数时按 `SKILL.md` 的流程执行 `scripts/build_agent_args.py`；产物交给报送方在其机器上复现，复现后收集日志与 `.class` 上传判读。
4. 目标是 `java.*` 等 bootstrap 层类时，需将 agent jar 与依赖加入 `-Xbootclasspath/a:`，`-javaagent` 仍置于参数末尾。

## 边界

- 用于**运行时取证**，不是修复方案；不下达删改模组、配置或启动参数的决定。
- 样本来自他人机器：禁止访问、枚举本机任何 Minecraft 安装与游戏目录；日志与启动脚本中的绝对路径只作字符串证据。
- 补采非修复，遵循最小化入侵原则；已有专用路径（Recipe Output、Mixin 导出、jstack、LaunchWrapper 调试三件套等）按各自规则走，不互相替代。

## 许可

本项目以 [MIT License](LICENSE) 开源，许可范围覆盖自有 Skill 定义、文档与参数生成脚本；**不含上游 `CMESuckMyDuck` 源码或 jar 二进制**。上游项目依其 [AGPL-3.0](https://github.com/Viola-Siemens/CME-Suck-My-Duck/blob/main/LICENSE) 独立许可，jar 由使用者自行获取；本仓库仅生成 JVM 参数与判读日志，不分发、不修改上游程序。若未来并入或修改上游源码，对应部分须改以 AGPL-3.0 提供。

Copyright (c) 2026 陈梦泽 (Chen-Mengze)

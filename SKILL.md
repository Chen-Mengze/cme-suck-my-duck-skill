---
name: cme-suck-my-duck
description: 当 Minecraft / Java 程序需要运行时取证时使用本 skill：从 ConcurrentModificationException / IndexOutOfBoundsException 迭代器失效定位「谁改了容器」，也可用方法入口注入、局部变量容器包装、返回值追踪、日志筛选与插桩类导出来追踪非并行的调用来源。依据 Viola-Siemens/CME-Suck-My-Duck 仓库实际代码（v1.2.1；上游 README 已过期）与 MC 百科最新准确说明 https://www.mcmod.cn/class/17502.html 生成 -javaagent 参数，核实字段/方法名，执行容器/注入/局部变量三模式（CME 定位修改者只需容器单趟，其 [Modify] 记录自带线程名与栈），核对启动脚本并判读 CMESuckMyDuck.log。核心定位：大部分需要二次补采线索的报错都可用本 agent 按目标选能力达成目的。触发词：CME、并发修改、迭代器失效、checkForComodification、IOOBE、CMESuckMyDuck、javaagent、方法入口追踪、trace_id_updater、log_strategy、signature_filter、trace_message_factory、whitelist_constructor_stacktrace、file_max_entries、高频多实例容器、每实例一份容器、字节码导出、class 文件、dump-classes、bootstrap、bootclasspath、java/lang/Thread、二次补采、线索不足、运行时行为。
agent_created: true
---

# Java 运行时取证（CME-Suck-My-Duck agent）

名称 `cme-suck-my-duck` 是历史遗留；该 agent 的实际能力早已超出「抓 CME」：它能包装任意支持的容器字段/局部变量、记录方法入口调用栈、把方法返回值写进 Trace、按值或签名筛日志、导出插桩后的类。按实际目标选用能力，不要只按名字判断用途。

## 核心原则

**大部分需要二次提供线索的报错——静态日志不足以定责或反推逻辑时——都可以用本 agent 达成目的，关键是按诊断需求选能力，而不是先问「是不是 CME」。**

| 当前缺什么线索 | 用什么能力 |
|---|---|
| 某段逻辑怎么走的、某类实际字节码长什么样 | `output_class_binary` + `dump-classes` 导出 `.class` 后反推逻辑 |
| 某函数被谁调用、何时调用、调用时状态是什么 | `inject` + `trace_message_factory` / `trace_id_updater` 记录调用栈与返回值 |
| 某容器谁在写、写了什么值、是否边遍历边改 | `container` / `local` + `log_strategy` / `signature_filter` |
| 某方法副作用是否是问题根源 | `inject_directly_return` 短时隔离实验（非修复） |
| 日志太多或太少 | `log_level`、`signature_filter`、`log_strategy`、`ignore_threads` 等降噪/补充 |

**唯一例外——鸵鸟模式 `transform_to_thread_safe=true`**：它把容器换成同步包装并停止 Trace 记录，只是掩盖问题。**除非用户明确说明是用于实际规避问题，否则永不使用，也不用于排查/补采。** 其余能力均按上表选用。

已有专用补采路径（Recipe Output 补配方 ID、Mixin 注入后类导出、jstack 运行栈等）按各自规则走，不互相替代；本 agent 覆盖的是**运行时行为与字节码层面**的线索。

### CME 单趟原则（默认交付形态）

`ConcurrentModificationException` / 迭代器失效类崩溃，**容器模式一趟就是完整证据**：每条 `[Modify]` 记录形如 `[时间] [线程名] [INFO] [traceId]: [Modify] ...` 并附完整调用栈，修改线程与写入路径在日志里直接可读，不需要再跑注入趟去「找修改者」。

- 交付参数时只给容器那一行；`two-pass` 子命令仅用于确实存在第二个目标（方法入口调用者、返回值追踪）的场景。
- 注入模式的适用面是方法层线索，不是「CME 的第二趟」；把它当 CME 默认第二趟，只会多要求用户重启一次、多一份与结论无关的日志。
- 只有在容器字段名经四个合法来源仍无法核实（写「字段名未核实」并停止生成）或容器不在可插桩位置时，才退回注入／局部变量模式。

## 适用范围与边界

- 用于**运行时取证**，不是修复方案；不替用户删改模组、配置或启动参数，不在本机执行采集器。
- 样本来自他人机器：禁止访问、枚举本机任何 Minecraft 安装与游戏目录；日志与启动脚本里的绝对路径只作字符串证据。非 Minecraft Java 项目同样适用，但 classpath 顺序要求不同。
- 代码权威来源：`https://github.com/Viola-Siemens/CME-Suck-My-Duck`（`main` 分支，`build.gradle` 与 `SharedConstants.VERSION` = 1.2.1）。README 中的用法描述已过期，**一切以源码为准**；完整差异见 `references/usage.md`。
- 版本现实：`main` 代码为 1.2.1；GitHub Releases 最新产物为 v1.1.0（`CMESuckMyDuck-1.1.0.jar`），Modrinth 另有 1.2.0（`CMESuckMyDuck-1.2.0.jar`，`https://modrinth.com/mod/cme-is-bad/version/1.2.0`）。生成参数时不要假定用户手上的 jar 具备更高版本功能；jar 文件名以用户提供的为准，**不要擅自重命名**。

## 能力选择

| 能力 | 对应模式/参数 | 典型用途 |
|---|---|---|
| 容器字段包装 | `container` | CME／IOOBE 定位修改容器的线程与栈；追踪 List/Set/Map/fastutil/Guava 容器的写入、迭代、查询 |
| 方法入口注入 | `inject` + `-Dcme_suck_my_duck.inject_method=true` | 追踪某方法「谁调用、何时调用」，不限并发问题 |
| 方法返回值追踪 | `inject` + `-Dcme_suck_my_duck.trace_message_factory=...` | 把方法返回值（如线程名、状态值）写进 Trace 消息，关联状态变化 |
| 方法入口短路 | `inject` + `-Dcme_suck_my_duck.inject_directly_return=true` | 短时隔离实验：让目标方法直接返回默认值以观察依赖它的行为 |
| 局部变量容器包装 | `local` + `-Dcme_suck_my_duck.local_var_index=<n>` | 容器不在字段而在方法局部变量中时追写入者 |
| Trace 串联 | `-Dcme_suck_my_duck.trace_id_updater=<类>;<方法>` | 跨方法调用把记录串成同一 traceId |
| 日志降噪 | `log_level`、`log_strategy`、`signature_filter`、`ignore_threads`、`whitelist_constructor_stacktrace`、`file_max_entries`、`log_wait_time` | 控制记录量与关注面；高频多实例容器先用 `whitelist_constructor_stacktrace` 限定实例，再抬高 `file_max_entries` |
| bootstrap 层插桩 | `-Xbootclasspath/a:` + `inject` / `container` | 目标是 `java.*` 等 bootstrap 加载的类时，必须把 agent jar + asm + gson 追加进 bootclasspath，否则插桩不生效 |
| 字节码导出 | `output_class_binary` + 多 `-javaagent` | **任何需要检查特定类字节码的场景，一律用本 agent 把 class 吐出来**，不靠猜；见下方标准流程 |
| 插桩核验 | `output_class_binary`、`asm_api_version` | 确认注入是否真的落到目标类；老版本 MC 调低 ASM API |

## 取证流程

### 1. 定位目标与可用模式

1. 从崩溃栈 `$1` / `$Itr` / `HashMap$1.remove` 等帧之前确定容器所在类与字段名；记录线程名。
2. 字段模式成立条件：能拿到「类内部名 + 字段名 + 容器类型 + static/nonstatic」。
3. **字段能定位 → 只跑容器一趟**（默认交付）。容器模式的每条 `[Modify]` 记录本身就带 `[线程名]` 与 `SuckTrace` 调用栈，修改方是哪条线程、从哪条调用链写入，同一份日志里直接可读；崩溃信息的 `Trace ID` 与该容器的 `traceId` 对应，可锁定实例。**不要为「两趟套路」额外生成注入趟参数。**
3.1 判容器是否**每实例一份的高频容器**（宿主类被大量实例化，如实体/方块实体 AI 的每实例一份目标集合、每实体/每区块各一份的集合）：是则按「高频多实例容器的降噪顺序」先用 `whitelist_constructor_stacktrace`（取崩溃栈上持有者类全限定名）+ `file_max_entries=50000`，不用 `signature_filter` 砍迭代。
4. 注入模式是**另一条独立路径**，目标不是「谁写了容器」，而是「某方法被谁调用、何时调用、返回值是什么」：仅在①字段名经四个合法来源仍无法核实、②容器不是字段也不是可定位的局部变量、③需要方法层线索（调用者、返回值状态）时才用。它与容器趟因 `-Dcme_suck_my_duck.inject_method` 是全局开关而**互斥，须分两次启动**。
5. 容器是方法局部变量时用**局部变量模式**；只需在某方法入口打栈时直接用**注入模式**，不必先有 CME 栈。
6. 无法确认任何目标时写「未知」，不要臆造字段。

### 2. 核实字段/方法名（硬门槛）

字段名与描述符只允许来自四个指定来源：目标 MOD 或 MC 的公开代码仓库、用户 jar 的 `javap`、linkie、mappings.dev；**本 Skill 不自带已核实条目，必须从上述来源现场核实**。**禁止凭记忆写 SRG / intermediary / official 名**——写错不会报错，只会静默不插桩。

- 核实不成功时输出「字段名未核实」并停止生成参数，不猜名字。
- 调用脚本必须传 `--verified-source`（注明四个来源之一及具体出处）；**以 mappings.dev／linkie 等映射站为主来源时，必须再传 `--cross-check-source` 给出第二个独立来源**（MinecraftForge 官方 MCPConfig `config/joined.tsrg` 的 srg 列，或用户 jar `javap`），脚本会把主来源、交叉来源、命名空间与 MC 版本一并回显以便复核。
- 方法名同样需要来源：`--method-source` 注明公开源码或反编译出处。
- 校验字段静态性与描述符：源码 `WrapContainerTransformer` 会比对字段实际 descriptor 与所选 `Type` 的 descriptor、static 标志，不符时记 FATAL 并停止日志线程。字段descriptor 对照表见 `references/usage.md`。

### 2.1 命名空间消歧与导出优先（硬门槛补充）

- 类名／方法名／字段名必须与目标 JVM **实际加载的命名空间**一致。生产环境常被重映射：上报日志栈里显示的名字优先于公开映射站的任一列（重映射加载器环境通常是全限定类名与 `m_*` 方法名，而非 obf 单字母名与 obf 描述符）。只从映射站抄 obf 列会静默不插桩。
- **字段与方法必须同体系（强制）**：从崩溃栈目标类的方法名前缀反推运行时命名空间，字段名前缀必须与之匹配，完整对照表见 `references/recipes.md`「命名空间消歧与交叉校验」：
  - Forge 1.17+ 生产 SRG（崩溃栈 `m_<id>_`）→ 字段必须是 `f_<id>_`；**`field_<id>` 是 MCP 语义名，仅用于开发反编译，运行时不存在，禁止使用**；
  - Forge ≤1.16.5 生产 SRG（`func_<id>`）→ 字段 `field_<id>`；
  - Fabric intermediary（`method_<id>`）→ 字段 `field_<id>`；
  - Mojang 官方编号映射（`m_<id>_`）→ 字段 `f_<id>_`。
- **生成参数前必须用 `--stack-method <崩溃栈目标类方法名>`（或 `--namespace`）并配 `--cross-check-source` 运行脚本**，脚本会做机械校验：命名空间不符、或映射站单源未交叉核实，直接拒绝生成。禁止绕过脚本手写含未消歧字段名的 `-javaagent` 参数。
- 无法确认运行时命名空间、或只需核对「实际执行体长什么样」时，不要手写 `inject`／`container` 目标；改用 `dump-classes` + `output_class_binary=true` 导出整份类。`<clinit>` 是 JVM 规范名、与映射无关，作为类选择器合法，不代表要追踪静态初始化逻辑。
- 导出目标选择通用规则：崩溃栈顶／次帧所在类，加上同一调用链上被同一批 mixin／coremod／transformer 改写的相邻类；不要只盯单帧静态源码。
- 产物是各 transformer 处理完的 `.class`；复现后要求收集游戏目录**所有** `.class`（含生成辅助类），不只目标类。措辞限定补采、非修复。

### 3. 生成参数

调用 `scripts/build_agent_args.py`，按模式传参：

| 模式 | 子命令 | agentArg（`-javaagent:` 等号后） | 必需系统属性 |
|---|---|---|---|
| 容器字段 | `container` | `<类内部名>;<字段名>;<类型>;<phase>` | 无 |
| 注入方法 | `inject` | `<类内部名>;<方法名或方法名+描述符>` | `-Dcme_suck_my_duck.inject_method=true` |
| 局部变量 | `local` | `<类内部名>;<方法名或方法名+描述符>;<类型>` | `-Dcme_suck_my_duck.local_var_index=<索引>`，可选 `-Dcme_suck_my_duck.match_local_index=<第几次 ASTORE>` |
| 两趟补采 | `two-pass` | 同时输出容器趟与注入趟 | 同上；两行必须分别启动，不得合并。**仅在确有第二个目标（方法入口／返回值）时才用；CME／IOOBE 定位修改者用 `container` 单趟即可** |
| 多目标字节码导出 | `dump-classes` | 每个 `--target <类>;<方法>` 生成一条 `-javaagent`，一次启动导出多个类的 `.class` | 固定 `output_class_binary=true` + `inject_method=true`；只写类名时默认 `<clinit>` |

- 类型取 `Type` 枚举**精确大小写**：`List`、`Set`、`Map`、`Collection`、`Iterator`、`ListIterator`、`ArrayList`（已废弃）、`IntList`、`LongList`、`ObjectList`、`IntSet`、`LongSet`、`ObjectSet`、`Int2ObjectMap`、`Object2IntMap`、`Long2ObjectMap`、`Object2LongMap`、`Object2FloatMap`、`IntIterator`、`LongIterator`、`ObjectIterator`、`IntListIterator`、`LongListIterator`、`ObjectListIterator`、`BiMap`、`Multiset`、`Multimap`。README 声称「只支持四种」是错的。
- `phase` 仅 `static` / `nonstatic`。
- 类名：源码会把 `.` 替换成 `/`，可传点分全限定名或内部名；README 说的「用 `\` 代替 `.`」是错的，应使用 `/`。
- 方法参数：源码把 `?` 替换成 `;`，描述符可写成 `launch([Ljava.lang.String?)V`；只写方法名会命中全部同名重载，写「方法名+描述符」才精确。
- **输出顺序固定（便于阅读）**：`-Xbootclasspath/a:`（若有）在最前，所有 `-Dcme_suck_my_duck.*` 随后，**`-javaagent:CMESuckMyDuck-<version>.jar` 永远在结尾**；多目标导出时多条 `-javaagent` 连续排在结尾。生成器已强制此顺序，手写参数时也照此排。
- 脚本接受全部 `-D` 选项：`--log-level`、`--asm-api-version`、`--file-max-entries`、`--log-wait-time`、`--whitelist-constructor-stacktrace`、`--ignore-threads`、`--signature-filter`、`--log-strategy`、`--transform-to-thread-safe`、`--output-class-binary`、`--inject-directly-return`、`--trace-id-updater`、`--trace-message-factory`、`--stop-logging-if-exception-created`，另有 `--boot-classpath`（bootstrap 层类必填）、命名空间防呆四件套 `--namespace`／`--stack-method`／`--mc-version`／`--cross-check-source`（见 2.1）。默认即可；**鸵鸟模式 `transform_to_thread_safe` 是唯一禁用项：非用户明确说明用于实际规避问题则永不启用，也不用于排查；脚本要求同时传 `--user-confirmed-workaround` 才生成**。

#### 必须掌握的行为参数

| 参数 | 脚本开关 | 何时用 | 注意 |
|---|---|---|---|
| `whitelist_constructor_stacktrace` | `--whitelist-constructor-stacktrace "<子串>"` | 目标字段是**每实例一份**的高频容器（每实体/每区块/每方块实体各一份的集合等），只取证崩溃点那一类实例时 | 在 `Containers.newWrappedXxx()` 包装容器时对当前线程栈做子串匹配（`StackTraceElement.toString().contains(子串)`），命中才包装，不命中**原样返回、静默不包装**；子串取崩溃栈上持有/创建该容器的类全限定名 `<持有者类全限定名>`；要求字段在其构造链上被赋值（包装发生时栈上确有该类帧，如子类 `<init>` → 父类 `<init>` 内构造该容器） |
| `file_max_entries` | `--file-max-entries 50000` | 高频容器记录多，默认 1000 条轮转会把早期记录冲走 | 每写满 N 条把 `CMESuckMyDuck.log` 改名为 `CMESuckMyDuck-old.log`（只保留新旧两份）；配合白名单限定实例后调到 `50000` 可完整留下复现窗口；不改记录内容 |
| `log_strategy` | `--log-strategy NULL\|NOT_NULL\|ONE\|ZERO\|NEGATIVE_ONE\|TRUE\|FALSE\|ALL` | 日志被无关写入淹没时，只留特定值的写入/查询（如只关心写入 `null` 或 `0`） | 只对传入值的操作生效；`remove(Object)`、`clear()`、`iterator()` 等用 `logAnyway()` 的策略**不受过滤**；默认 `ALL` |
| `signature_filter` | `--signature-filter "put(Object, Object);remove(Object)"` | 只关注少数签名，如 Map 的 put/remove | 匹配的是包装类里 `logModify/logQuery/logIteration` 的**精确签名字符串**，不是 Java 方法声明；分号分隔，与 `log_strategy` 叠加；**砍掉 `iterator()` 会同时丢掉 `[Iteration]` 记录，无法判「边遍历边改」的先后顺序**，高频多实例容器不要用它当首选降噪手段 |
| `output_class_binary` | `--output-class-binary true`（多目标用 `dump-classes`） | **只要需要查特定类的字节码，就用它把 class 吐出来**；也用于日志异常地空时核对是否出现 `Type.construct` / `TraceLogger.info` / `TraceIdGenerator` 调用 | 产物写到 JVM 工作目录的 `<目标类简名>.class`；多个 `-javaagent` 共用全局 `-D` 开关，必须同一模式；复现后收集所有 `.class` 打包上传；不是修复手段 |
| `inject_directly_return` | `--inject-directly-return true` | 短时隔离实验：让注入方法入口直接返回默认值（`V`→无返回、数值→0、对象→null），观察依赖它的行为 | **此开关下不再写 Trace 日志**，且改变了目标方法的真实行为；只用于临时定位实验，禁止作为常规取证或修复交付 |
| `trace_message_factory` | `--trace-message-factory "<opcode>;<类内部名>;<方法>;<返回类型>;<isInterface>"` | 注入方法模式下，把某方法的返回值写进 Trace 消息，用来标记状态 | 格式 `opcode;类;方法;返回类型;是否接口`；opcode 仅 `178` INVOKESTATIC 与 `182` INVOKEVIRTUAL（182 用实例 `ALOAD 0`，方法须在目标类实例上）；返回类型的 `;` 写成 `?`；目标类与方法须现场核实；仅 `inject` 模式生效 |
| `trace_id_updater` | `--trace-id-updater "<类内部名>;<方法>"` | 希望跨多个方法调用把记录串成同一 traceId 时 | 给指定方法入口注入 `TraceIdGenerator.updateTraceId()`；与 `trace_message_factory` 搭配可同时标记来源和状态 |
| `transform_to_thread_safe`（鸵鸟模式） | `--transform-to-thread-safe true --user-confirmed-workaround` | **仅**用户明确说明要实际规避问题时 | 把容器换成同步包装、停止 Trace 记录；**永不用于排查/补采**，脚本无确认标志会拒绝生成 |

#### 高频多实例容器（每实体一份）的降噪顺序

判定依据：字段声明在**会被大量实例化**的宿主类上（每个实体、每个方块实体、每区块、每 Level 各持一份），且其所在方法被高频调用（典型为每 tick 迭代一次），默认包装会给每个实例都生成记录。按以下顺序处理，不得颠倒：

1. **先用 `whitelist_constructor_stacktrace` 限定实例**：把崩溃栈上持有该容器的实体/目标类全限定名 `<持有者类全限定名>` 作为子串传入，仅由该构造链创建的容器被包装，其余实例走原版路径、零日志开销。这是唯一能**减少被包装实例数**的开关。
2. **再按需抬高 `file_max_entries`**：限定实例后仍有每 tick 迭代记录，默认 1000 条会轮转冲掉早期写入；调到 `50000` 保留完整复现窗口（`CMESuckMyDuck.log` + `CMESuckMyDuck-old.log` 两份）。
3. **不要**把 `signature_filter` 当首选降噪手段：它只过滤日志、不减少被包装实例；砍掉 `iterator()` 会连 `[Iteration]` 一起丢掉，失去判「边遍历边改」先后顺序与锁定 `traceId` 实例的证据。
4. 崩溃栈上没有明确的持有者类、或字段在构造链之外赋值（包装时栈上无目标类帧）时，白名单会**静默不包装**，改用崩溃栈上的其他真实帧子串或退回第 2 步 + 其余开关，并在参数说明中注明判断依据。

示例（均需先完成字段/方法来源核实）：

```bash
# 1) 只关心 Map 的 put/remove 且写入 null 的场景，降低日志量
python build_agent_args.py container \
  --class <类内部名> --field <与崩溃栈方法同体系的字段名> --type Map --phase nonstatic \
  --stack-method "<崩溃栈目标类方法名>" --mc-version <MC版本> \
  --verified-source "公开代码仓库 <URL>" --cross-check-source "<第二独立来源>" \
  --signature-filter "put(Object, Object);remove(Object)" --log-strategy NULL

# 2) 导出插桩后的类，确认注入是否真的落到目标类
python build_agent_args.py container \
  --class <类内部名> --field <与崩溃栈方法同体系的字段名> --type List --phase static \
  --stack-method "<崩溃栈目标类方法名>" \
  --verified-source "用户 jar javap" --output-class-binary true

# 3) 方法入口 + 返回值追踪：记录指定方法的返回值作为 Trace 消息
python build_agent_args.py inject \
  --class <类内部名> --method "<与运行时命名空间一致的方法名+描述符>" --method-source "<来源>" \
  --stack-method "<崩溃栈目标类方法名>" \
  --trace-id-updater "<类内部名>;<方法>" \
  --trace-message-factory "<opcode>;<类内部名>;<方法>;<返回类型>;<isInterface>"

# 4) 短时隔离实验：让目标方法直接返回，不写 Trace 日志
python build_agent_args.py inject \
  --class <类内部名> --method "<与运行时命名空间一致的方法名>()V" --method-source "公开代码仓库 <URL>" \
  --stack-method "<崩溃栈目标类方法名>" \
  --inject-directly-return true

# 5) 每实例一份的高频容器：白名单只包装崩溃实体/目标类的实例 + 抬高轮转阈值
python build_agent_args.py container \
  --class <容器所在类内部名> \
  --field <与崩溃栈方法同体系的已核实字段名> --type Set --phase nonstatic \
  --stack-method "<崩溃栈目标类方法名>" --mc-version <MC版本> \
  --verified-source "<四个合法来源及出处>" --cross-check-source "<第二独立来源>" \
  --whitelist-constructor-stacktrace "<崩溃栈上持有者类全限定名>" \
  --file-max-entries 50000
```

示例 5 输出形态（占位符）：

```
-Dcme_suck_my_duck.file_max_entries=50000 -Dcme_suck_my_duck.whitelist_constructor_stacktrace=<持有者类全限定名> -javaagent:mods/CMESuckMyDuck-<实例版本>.jar=<容器所在类内部名>;<字段名>;Set;nonstatic
```

以上参数全部是**补采/定位实验**性质；示例 4 尤其不得当成修复方案交付。

#### 导出特定类字节码（`output_class_binary` 标准流程）

**规则：只要需要检查特定类的字节码，就用本 agent 把 class 吐出来**，不要据日志或记忆猜字节码。标准做法：

1. 安装：下载 Modrinth 1.2.0（`https://modrinth.com/mod/cme-is-bad/version/1.2.0`），把 `CMESuckMyDuck-1.2.0.jar` 放进 `mods/`，**不要更改文件名**；实例已部署其他版本时以实际文件名替换（下文 `<实例版本>`）。
2. 选目标类（**按本次样本现选，不套固定清单**）：以崩溃栈/待查逻辑为准，取栈顶类、次帧类，以及同一调用链上被同一个/同一批 mixin、coremod、transformer 改写的相邻类（含内部类，如 `<外部类>$1`）；类名写日志栈显示的**运行时命名空间**内部名（`a/b/C` 或点分 `a.b.C`，脚本会把 `.` 转 `/`）。
   - 只写类名 = 注入 `;<clinit>` 作**类选择器**（`<clinit>` 是 JVM 规范名、与映射无关，不代表要追踪静态初始化逻辑）；
   - 需要核对具体方法执行体时写 `<类>;<方法名或方法名+描述符>`，命名空间与方法名须与运行时一致；
   - 运行时命名空间未知时优先只写类名导出整份类再判读。
3. 生成参数并在游戏「Java 虚拟机参数」中加入（不含引号）。多个 `-javaagent` 可在同一次启动中共存，`premain` 依次执行，共用同一组全局 `-D` 开关，因此全部必须是 `inject_method=true` 下的 `<类>;<方法>` 形式：

```bash
python build_agent_args.py dump-classes \
  --jar mods/CMESuckMyDuck-<实例版本>.jar \
  --target "<类A内部名>;<clinit>" \
  --target "<类B内部名>;<clinit>" \
  --target "<类C内部名>;<clinit>" \
  ...   # 每个目标一条 --target，按需要增减，数量不限
```

生成的 JVM 参数形态（原文结构；每条 `--target` 对应结尾一条 `-javaagent`，`<...>` 为占位符）：

```
-Dcme_suck_my_duck.output_class_binary=true -Dcme_suck_my_duck.inject_method=true -javaagent:mods/CMESuckMyDuck-<实例版本>.jar=<类A内部名>;<clinit> -javaagent:mods/CMESuckMyDuck-<实例版本>.jar=<类B内部名>;<clinit> -javaagent:mods/CMESuckMyDuck-<实例版本>.jar=<类C内部名>;<clinit>
```

4. 再次启动游戏复现；问题出现后，在游戏工作目录中收集**所有扩展名为 `.class` 的文件**（含生成辅助类）打包上传。

导出的 `.class` 是**注入后**字节码（该 agent 不导出原始字节码），仅作字节码判读，不是修复；不得把占位符原样交付，也不得沿用与本样本无关的固定类清单。

#### bootstrap 层类（`java.*`）特殊要求

**目标类由 bootstrap classloader 加载时，必须把 agent jar 与 asm、gson 一起追加到 `-Xbootclasspath/a:`，否则插桩不生效。** `-Xbootclasspath/a:` 与 `-javaagent` 两者都要有，缺一不可。

通用参数形态（jar 路径、依赖版本、目标类与方法均按本次报送方实例现场填写，不套固定案例）：

```
-Xbootclasspath/a:<agent jar>;<asm jar>;<gson jar> -Dcme_suck_my_duck.inject_method=true -javaagent:<agent jar>=<目标类>;<方法名或方法名+描述符>
```

生成命令（目标类、方法与依赖路径须现场核实后填入）：

```bash
python build_agent_args.py inject \
  --jar <agent jar 路径> \
  --class <bootstrap 类内部名> --method "<方法名或方法名+描述符>" --method-source "<来源>" \
  --boot-classpath "<agent jar>;<asm jar>;<gson jar>"
```

要点：

- `-Xbootclasspath/a:` 路径分隔 Windows 用 `;`、Unix 用 `:`；顺序为 agent jar → asm → gson。
- 路径取报送方实例的实际 jar 与 `.minecraft/libraries`（或对应实例库目录）中实际存在的 asm、gson 版本，**不用本机同名文件替代或核对**；jar 文件名以用户实际部署文件为准，不擅自重命名。
- 脚本对 `java/`、`javax/`、`jdk/`、`sun/`、`com/sun/` 目标强制要求 `--boot-classpath`，缺失会直接拒绝生成。
- 目标类与方法名／描述符必须从指定来源现场核实，不得凭记忆填写；命名空间与目标 JVM 实际加载的一致。
- 复现后要求上传新的崩溃信息与 `CMESuckMyDuck.log`（含轮转的 `CMESuckMyDuck-old.log`）；措辞限定为「补采运行时证据，非修复方案」。

### 4. 核对启动脚本

1. `-javaagent` 必须出现在主类之前；jar 放 `mods/` 时路径按 JVM 工作目录解析，或用绝对路径。
2. 工作目录可写：日志写到工作目录下的 `CMESuckMyDuck.log`，默认每 1000 条轮转为 `CMESuckMyDuck-old.log`（可用 `-Dcme_suck_my_duck.file_max_entries` 调大，高频容器见上文降噪顺序）。
3. 系统类路径需能读到 `gson` 与 `asm`；Minecraft 加载器通常已提供，非 Minecraft Java 项目需先把 gson/asm 放进 `-cp`、再在 `-javaagent` 之后把 agent jar 放进 `-cp`。
4. 老版本（如 1.12.2）加 `-Dcme_suck_my_duck.asm_api_version=5`；默认 ASM9 可能不适用。目标为 bootstrap 层类（`java.*` 等）时，还必须把 agent jar + asm + gson 追加到 `-Xbootclasspath/a:`。
5. 要求用户复现后上传 `CMESuckMyDuck.log` 与 `CMESuckMyDuck-old.log`，以及本次崩溃日志或目标方法的调用上下文；若用了 `output_class_binary`，要求收集游戏文件夹里**所有 `.class` 文件**打包上传（不止目标类）。措辞限定为「补采运行时证据，非修复方案」。

### 5. 判读记录

- 日志行格式：`[时间] [线程名] [级别] [traceId]: 消息` + 调用栈；`[Modify]` 为写操作、`[Iteration]` 为迭代、`[Query]` 为查询（默认 `log_level=1` 不记录 Query）。**线程名就在每条记录的第二列，修改方线程与写入调用栈均由容器趟自带，不需要再用注入趟补。**
- 容器 CME：崩溃里 `Check CMESuckMyDuck.log for details. Trace ID: <id>` 与日志里的 `traceId` 对应，用它锁定该容器实例。若崩溃信息里没有 `Trace ID`（容器未被插桩、插桩打到了无关类），先核对参数是否命中：日志里应出现该类的 `Type.construct`／目标字段记录，否则视为未命中而非「无竞争」。
- 同一 traceId 下修改方与被撞迭代器**同线程** → 重入／边遍历边改；出现**其他线程**的 `[Modify]` → 真竞争，按线程名回查所属 MOD（如 `Server thread`、`Render thread`、`Sound engine`）。
- 容器模式下迭代也要看：`[Iteration]` 记录与 `[Modify]` 记录的时间先后 + traceId，即可判断该实例上「边遍历边改」发生的具体顺序，无需叮嘱用户另跑注入趟。
- 注入方法模式：看 `[Trace]` 记录的调用栈定位调用者；若启用 `trace_message_factory`，消息中的返回值用于关联状态（如同一 traceId 下线程名变化）。
- 用 `signature_filter` / `log_strategy` / `whitelist_constructor_stacktrace` 时，日志缺失只代表被过滤或未被包装，不等于操作未发生；判读前先确认用户设置的过滤条件与白名单子串。设白名单后若整份日志没有目标类的 `Type.construct`／`Injected.` 记录，说明子串未命中构造栈（静默不包装），不是「无竞争」。
- 用 `output_class_binary` 导出的类：检查目标字段/方法附近是否出现 `Type.construct`、`TraceLogger.info`、`TraceIdGenerator` 调用；没有则说明插桩未命中，参数需重做。导出物是注入后的字节码，如需原始字节码须另找来源，不要把它当原始类。
- 日志只说明记录到的写入；没有记录到其它线程不等于不存在竞争，结论仍须保留证据边界。
- 已有 `CMESuckMyDuck.log` 且足以判读时直接判读，不重复要求补采。

## 资源

- `references/usage.md`：源码逐项核对后的参数、系统属性、类型/描述符、日志轮转与 README 过期点对照。
- `references/recipes.md`：字段目标核实规范（不自带已核实条目；必须从四个指定来源现场核实并注明出处，未核实目标禁止凭记忆写入），含「命名空间消歧与交叉校验」对照表、官方 `joined.tsrg` 核实流程与 MCP 语义名误取反例。
- `scripts/build_agent_args.py`：参数生成与校验；先核实字段再运行。`dump-classes` 子命令专用于多目标 `.class` 导出。

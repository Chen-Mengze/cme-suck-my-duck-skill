---
name: cme-suck-my-duck
description: 当 Minecraft / Java 程序需要运行时取证时使用本 skill：从 ConcurrentModificationException / IndexOutOfBoundsException 迭代器失效定位「谁改了容器」，也可用方法入口注入、局部变量容器包装、返回值追踪、日志筛选与插桩类导出来追踪非并行的调用来源。依据 Viola-Siemens/CME-Suck-My-Duck 仓库实际代码（v1.2.1；上游 README 已过期）与 MC 百科最新准确说明 https://www.mcmod.cn/class/17502.html 生成 -javaagent 参数，核实字段/方法名，执行容器/注入/局部变量三模式（CME 定位修改者只需容器单趟，其 [Modify] 记录自带线程名与栈），核对启动脚本并判读 CMESuckMyDuck.log。核心定位：大部分需要二次补采线索的报错都可用本 agent 按目标选能力达成目的。触发词：CME、并发修改、迭代器失效、checkForComodification、IOOBE、CMESuckMyDuck、javaagent、方法入口追踪、trace_id_updater、log_strategy、signature_filter、trace_message_factory、字节码导出、class 文件、dump-classes、bootstrap、bootclasspath、java/lang/Thread、二次补采、线索不足、运行时行为。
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
| 日志降噪 | `log_level`、`log_strategy`、`signature_filter`、`ignore_threads`、`whitelist_constructor_stacktrace`、`file_max_entries`、`log_wait_time` | 控制记录量与关注面 |
| bootstrap 层插桩 | `-Xbootclasspath/a:` + `inject` / `container` | 目标是 `java.*` 等 bootstrap 加载的类时，必须把 agent jar + asm + gson 追加进 bootclasspath，否则插桩不生效 |
| 字节码导出 | `output_class_binary` + 多 `-javaagent` | **任何需要检查特定类字节码的场景，一律用本 agent 把 class 吐出来**，不靠猜；见下方标准流程 |
| 插桩核验 | `output_class_binary`、`asm_api_version` | 确认注入是否真的落到目标类；老版本 MC 调低 ASM API |

## 取证流程

### 1. 定位目标与可用模式

1. 从崩溃栈 `$1` / `$Itr` / `HashMap$1.remove` 等帧之前确定容器所在类与字段名；记录线程名。
2. 字段模式成立条件：能拿到「类内部名 + 字段名 + 容器类型 + static/nonstatic」。
3. **字段能定位 → 只跑容器一趟**（默认交付）。容器模式的每条 `[Modify]` 记录本身就带 `[线程名]` 与 `SuckTrace` 调用栈，修改方是哪条线程、从哪条调用链写入，同一份日志里直接可读；崩溃信息的 `Trace ID` 与该容器的 `traceId` 对应，可锁定实例。**不要为「两趟套路」额外生成注入趟参数。**
4. 注入模式是**另一条独立路径**，目标不是「谁写了容器」，而是「某方法被谁调用、何时调用、返回值是什么」：仅在①字段名经四个合法来源仍无法核实、②容器不是字段也不是可定位的局部变量、③需要方法层线索（调用者、返回值状态）时才用。它与容器趟因 `-Dcme_suck_my_duck.inject_method` 是全局开关而**互斥，须分两次启动**。
5. 容器是方法局部变量时用**局部变量模式**；只需在某方法入口打栈时直接用**注入模式**，不必先有 CME 栈。
6. 无法确认任何目标时写「未知」，不要臆造字段。

### 2. 核实字段/方法名（硬门槛）

字段名与描述符只允许来自四个来源：目标 MOD 或 MC 的公开代码仓库、用户 jar 的 `javap`、linkie、mappings.dev；或 `references/recipes.md` 中已核实的目标。**禁止凭记忆写 SRG / intermediary / official 名**——写错不会报错，只会静默不插桩。

- 核实不成功时输出「字段名未核实」并停止生成参数，不猜名字。
- 调用脚本必须传 `--verified-source`（注明四个来源之一及具体出处），脚本会把来源写进输出以便复核。
- 方法名同样需要来源：`--method-source` 注明公开源码或反编译出处。
- 校验字段静态性与描述符：源码 `WrapContainerTransformer` 会比对字段实际 descriptor 与所选 `Type` 的 descriptor、static 标志，不符时记 FATAL 并停止日志线程。字段descriptor 对照表见 `references/usage.md`。

### 2.1 命名空间与导出优先（硬门槛补充）

- 类名／方法名必须与目标 JVM **实际加载的命名空间**一致。生产环境常被重映射：上报日志栈里显示的名字优先于公开映射站的任一列（重映射加载器环境通常是全限定类名与 `m_*` 方法名，而非 obf 单字母名与 obf 描述符）。只从映射站抄 obf 列会静默不插桩。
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
- 脚本接受全部 `-D` 选项：`--log-level`、`--asm-api-version`、`--file-max-entries`、`--log-wait-time`、`--whitelist-constructor-stacktrace`、`--ignore-threads`、`--signature-filter`、`--log-strategy`、`--transform-to-thread-safe`、`--output-class-binary`、`--inject-directly-return`、`--trace-id-updater`、`--trace-message-factory`、`--stop-logging-if-exception-created`，另有 `--boot-classpath`（bootstrap 层类必填）。默认即可；**鸵鸟模式 `transform_to_thread_safe` 是唯一禁用项：非用户明确说明用于实际规避问题则永不启用，也不用于排查；脚本要求同时传 `--user-confirmed-workaround` 才生成**。

#### 必须掌握的行为参数

| 参数 | 脚本开关 | 何时用 | 注意 |
|---|---|---|---|
| `log_strategy` | `--log-strategy NULL\|NOT_NULL\|ONE\|ZERO\|NEGATIVE_ONE\|TRUE\|FALSE\|ALL` | 日志被无关写入淹没时，只留特定值的写入/查询（如只关心写入 `null` 或 `0`） | 只对传入值的操作生效；`remove(Object)`、`clear()`、`iterator()` 等用 `logAnyway()` 的策略**不受过滤**；默认 `ALL` |
| `signature_filter` | `--signature-filter "put(Object, Object);remove(Object)"` | 只关注少数签名，如 Map 的 put/remove | 匹配的是包装类里 `logModify/logQuery/logIteration` 的**精确签名字符串**，不是 Java 方法声明；分号分隔，与 `log_strategy` 叠加 |
| `output_class_binary` | `--output-class-binary true`（多目标用 `dump-classes`） | **只要需要查特定类的字节码，就用它把 class 吐出来**；也用于日志异常地空时核对是否出现 `Type.construct` / `TraceLogger.info` / `TraceIdGenerator` 调用 | 产物写到 JVM 工作目录的 `<目标类简名>.class`；多个 `-javaagent` 共用全局 `-D` 开关，必须同一模式；复现后收集所有 `.class` 打包上传；不是修复手段 |
| `inject_directly_return` | `--inject-directly-return true` | 短时隔离实验：让注入方法入口直接返回默认值（`V`→无返回、数值→0、对象→null），观察依赖它的行为 | **此开关下不再写 Trace 日志**，且改变了目标方法的真实行为；只用于临时定位实验，禁止作为常规取证或修复交付 |
| `trace_message_factory` | `--trace-message-factory "182;java/lang/Thread;getName;Ljava/lang/String?;false"` | 注入方法模式下，把某方法的返回值写进 Trace 消息，用来标记状态（如线程名、配置值） | 格式 `opcode;类;方法;返回类型;是否接口`；opcode 仅 `178` INVOKESTATIC 与 `182` INVOKEVIRTUAL（182 用实例 `ALOAD 0`，方法须在目标类实例上）；返回类型的 `;` 写成 `?`；仅 `inject` 模式生效 |
| `trace_id_updater` | `--trace-id-updater "java/lang/Thread;run"` | 希望跨多个方法调用把记录串成同一 traceId 时 | 给指定方法入口注入 `TraceIdGenerator.updateTraceId()`；与 `trace_message_factory` 搭配可同时标记来源和状态 |
| `transform_to_thread_safe`（鸵鸟模式） | `--transform-to-thread-safe true --user-confirmed-workaround` | **仅**用户明确说明要实际规避问题时 | 把容器换成同步包装、停止 Trace 记录；**永不用于排查/补采**，脚本无确认标志会拒绝生成 |

示例（均需先完成字段/方法来源核实）：

```bash
# 1) 只关心 Map 的 put/remove 且写入 null 的场景，降低日志量
python build_agent_args.py container \
  --class <类内部名> --field <字段名> --type Map --phase nonstatic \
  --verified-source "公开代码仓库 <URL>" \
  --signature-filter "put(Object, Object);remove(Object)" --log-strategy NULL

# 2) 导出插桩后的类，确认注入是否真的落到目标类
python build_agent_args.py container \
  --class <类内部名> --field <字段名> --type List --phase static \
  --verified-source "用户 jar javap" --output-class-binary true

# 3) 方法入口 + 返回值追踪：记录 Thread.getName() 的返回值作为 Trace 消息
python build_agent_args.py inject \
  --class java/lang/Thread --method "run()V" --method-source "OpenJDK 源码" \
  --trace-id-updater "java/lang/Thread;run" \
  --trace-message-factory "182;java/lang/Thread;getName;Ljava/lang/String?;false"

# 4) 短时隔离实验：让目标方法直接返回，不写 Trace 日志
python build_agent_args.py inject \
  --class <类内部名> --method "<方法名>()V" --method-source "公开代码仓库 <URL>" \
  --inject-directly-return true
```

以上参数全部是**补采/定位实验**性质；示例 4 尤其不得当成修复方案交付。

#### 导出特定类字节码（`output_class_binary` 标准流程）

**规则：只要需要检查特定类的字节码，就用本 agent 把 class 吐出来**，不要据日志或记忆猜字节码。标准做法：

1. 下载 Modrinth 1.2.0：`https://modrinth.com/mod/cme-is-bad/version/1.2.0`，把 `CMESuckMyDuck-1.2.0.jar` 放进 `mods/`，**不要更改模组命名**。
2. 在游戏设置的「Java 虚拟机参数」里加入下面生成的参数（不含引号）。多个 `-javaagent` 可在同一次启动中共存，`premain` 依次执行；它们共用同一组全局 `-D` 开关，因此全部必须用 `inject_method=true` 下的 `<类>;<方法>` 形式。
3. 再次启动游戏；问题出现后，在游戏文件夹中找到**所有扩展名为 `.class` 的文件**，打包发上来。

生成命令：

```bash
python build_agent_args.py dump-classes \
  --jar mods/CMESuckMyDuck-1.2.0.jar \
  --target "net/minecraft/client/gui/screens/Screen;<clinit>" \
  --target "net/minecraft/client/gui/screens/inventory/CraftingScreen;<clinit>" \
  --target "net/minecraft/client/gui/screens/recipebook/RecipeBookComponent;<clinit>" \
  --target "net/minecraft/client/gui/screens/recipebook/RecipeBookPage;<clinit>" \
  --target "net/minecraft/client/gui/components/AbstractWidget;<clinit>" \
  --target "net/minecraft/client/gui/screens/recipebook/RecipeButton;<clinit>"
```

生成的 JVM 参数（原文）：

```
-Dcme_suck_my_duck.output_class_binary=true -Dcme_suck_my_duck.inject_method=true -javaagent:mods/CMESuckMyDuck-1.2.0.jar=net/minecraft/client/gui/screens/Screen;<clinit> -javaagent:mods/CMESuckMyDuck-1.2.0.jar=net/minecraft/client/gui/screens/inventory/CraftingScreen;<clinit> -javaagent:mods/CMESuckMyDuck-1.2.0.jar=net/minecraft/client/gui/screens/recipebook/RecipeBookComponent;<clinit> -javaagent:mods/CMESuckMyDuck-1.2.0.jar=net/minecraft/client/gui/screens/recipebook/RecipeBookPage;<clinit> -javaagent:mods/CMESuckMyDuck-1.2.0.jar=net/minecraft/client/gui/components/AbstractWidget;<clinit> -javaagent:mods/CMESuckMyDuck-1.2.0.jar=net/minecraft/client/gui/screens/recipebook/RecipeButton;<clinit>
```

`<clinit>` 是 JVM 规范中的静态初始化方法名，作为注入目标合法；脚本只写类名时默认补 `;<clinit>`。导出的 `.class` 是**注入后**字节码（该 agent 不导出原始字节码）。换目标类时按同样格式改 `--target` 列表即可。

#### bootstrap 层类（`java.*`）特殊要求

**目标类由 bootstrap classloader 加载时，必须把 agent jar 与 asm、gson 一起追加到 `-Xbootclasspath/a:`，否则插桩不生效。** `-Xbootclasspath/a:` 与 `-javaagent` 两者都要有，缺一不可。

用户示例（Modrinth 1.2.0）：下载 `https://modrinth.com/mod/cme-is-bad/version/1.2.0`，把 `CMESuckMyDuck-1.2.0.jar` 放进 `mods/` 且**不要改名**；在「Java 虚拟机参数」里加入（不含引号）：

```
-Xbootclasspath/a:./mods/CMESuckMyDuck-1.2.0.jar;D:\game\minecraft\.minecraft\libraries\org\ow2\asm\asm\9.10.1\asm-9.10.1.jar;D:\game\minecraft\.minecraft\libraries\com\google\code\gson\gson\2.14.0\gson-2.14.0.jar -Dcme_suck_my_duck.trace_message_factory=182;java/lang/Thread;getName;Ljava/lang/String?;false -Dcme_suck_my_duck.inject_method=true -javaagent:mods/CMESuckMyDuck-1.2.0.jar=java/lang/Thread;start()V
```

再次启动游戏，崩溃后发新的游戏崩溃信息。生成命令：

```bash
python build_agent_args.py inject \
  --jar mods/CMESuckMyDuck-1.2.0.jar \
  --class java/lang/Thread --method "start()V" --method-source "OpenJDK 源码" \
  --boot-classpath "./mods/CMESuckMyDuck-1.2.0.jar;<报送方实例>\libraries\org\ow2\asm\asm\<版本>\asm-<版本>.jar;<报送方实例>\libraries\com\google\code\gson\gson\<版本>\gson-<版本>.jar" \
  --trace-message-factory "182;java/lang/Thread;getName;Ljava/lang/String?;false"
```

要点：

- `-Xbootclasspath/a:` 路径分隔 Windows 用 `;`、Unix 用 `:`；顺序为 agent jar → asm → gson。
- 路径来自**报送方实例**的 `.minecraft/libraries`；示例里的 `D:\game\...`、asm 9.10.1、gson 2.14.0 只作字符串证据，**不用本机同名文件替代或核对**。
- 脚本对 `java/`、`javax/`、`jdk/`、`sun/`、`com/sun/` 目标强制要求 `--boot-classpath`，缺失会直接拒绝生成。

### 4. 核对启动脚本

1. `-javaagent` 必须出现在主类之前；jar 放 `mods/` 时路径按 JVM 工作目录解析，或用绝对路径。
2. 工作目录可写：日志写到工作目录下的 `CMESuckMyDuck.log`，超过 1000 条会轮转为 `CMESuckMyDuck-old.log`。
3. 系统类路径需能读到 `gson` 与 `asm`；Minecraft 加载器通常已提供，非 Minecraft Java 项目需先把 gson/asm 放进 `-cp`、再在 `-javaagent` 之后把 agent jar 放进 `-cp`。
4. 老版本（如 1.12.2）加 `-Dcme_suck_my_duck.asm_api_version=5`；默认 ASM9 可能不适用。目标为 bootstrap 层类（`java.*` 等）时，还必须把 agent jar + asm + gson 追加到 `-Xbootclasspath/a:`。
5. 要求用户复现后上传 `CMESuckMyDuck.log` 与 `CMESuckMyDuck-old.log`，以及本次崩溃日志或目标方法的调用上下文；若用了 `output_class_binary`，要求收集游戏文件夹里**所有 `.class` 文件**打包上传（不止目标类）。措辞限定为「补采运行时证据，非修复方案」。

### 5. 判读记录

- 日志行格式：`[时间] [线程名] [级别] [traceId]: 消息` + 调用栈；`[Modify]` 为写操作、`[Iteration]` 为迭代、`[Query]` 为查询（默认 `log_level=1` 不记录 Query）。**线程名就在每条记录的第二列，修改方线程与写入调用栈均由容器趟自带，不需要再用注入趟补。**
- 容器 CME：崩溃里 `Check CMESuckMyDuck.log for details. Trace ID: <id>` 与日志里的 `traceId` 对应，用它锁定该容器实例。若崩溃信息里没有 `Trace ID`（容器未被插桩、插桩打到了无关类），先核对参数是否命中：日志里应出现该类的 `Type.construct`／目标字段记录，否则视为未命中而非「无竞争」。
- 同一 traceId 下修改方与被撞迭代器**同线程** → 重入／边遍历边改；出现**其他线程**的 `[Modify]` → 真竞争，按线程名回查所属 MOD（如 `Server thread`、`Render thread`、`Sound engine`）。
- 容器模式下迭代也要看：`[Iteration]` 记录与 `[Modify]` 记录的时间先后 + traceId，即可判断该实例上「边遍历边改」发生的具体顺序，无需叮嘱用户另跑注入趟。
- 注入方法模式：看 `[Trace]` 记录的调用栈定位调用者；若启用 `trace_message_factory`，消息中的返回值用于关联状态（如同一 traceId 下线程名变化）。
- 用 `signature_filter` / `log_strategy` 时，日志缺失只代表被过滤掉，不等于操作未发生；判读前先确认用户设置的过滤条件。
- 用 `output_class_binary` 导出的类：检查目标字段/方法附近是否出现 `Type.construct`、`TraceLogger.info`、`TraceIdGenerator` 调用；没有则说明插桩未命中，参数需重做。导出物是注入后的字节码，如需原始字节码须另找来源，不要把它当原始类。
- 日志只说明记录到的写入；没有记录到其它线程不等于不存在竞争，结论仍须保留证据边界。
- 已有 `CMESuckMyDuck.log` 且足以判读时直接判读，不重复要求补采。

## 资源

- `references/usage.md`：源码逐项核对后的参数、系统属性、类型/描述符、日志轮转与 README 过期点对照。
- `references/recipes.md`：已核实字段目标表（含 MC 1.20.1 Forge `SoundEngine;f_120226_;Map;nonstatic` 等已核实条目；未核实目标禁止凭记忆写入）。
- `scripts/build_agent_args.py`：参数生成与校验；先核实字段再运行。`dump-classes` 子命令专用于多目标 `.class` 导出。

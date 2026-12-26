# CME-Suck-My-Duck 用法（以源码为准）

来源：`https://github.com/Viola-Siemens/CME-Suck-My-Duck`，`main` 分支源码（`build.gradle` version 1.2.1，`SharedConstants.VERSION` = 1.2.1）。GitHub Releases 最新产物为 v1.1.0：`CMESuckMyDuck-1.1.0.jar`，发布于 2025-10-13；Modrinth 另有 1.2.0：`CMESuckMyDuck-1.2.0.jar`（`https://modrinth.com/mod/cme-is-bad/version/1.2.0`）。生成参数时以用户实际 jar 文件名为准，不要擅自重命名。

**说明来源优先级**：上游仓库 README 已过期，不得作为参数口径；模组参数与系统属性的最新准确说明见 MC 百科 `https://www.mcmod.cn/class/17502.html`，并与本页源码核对结果交叉验证。

本工具是通用的**二次线索采集器**，不限于 CME：大部分需要二次补采的报错（静态日志不足以定责或反推逻辑）都能按目标选能力——导出类字节码反推逻辑、监视函数入口与返回值、监视容器写入/迭代/查询、按值或签名筛日志、串联 traceId、核验插桩是否命中。已有专用补采路径（Recipe Output、Mixin 导出、jstack 等）按各自规则走，不互相替代。

## 1. 启动参数形态

源码入口 `CMESuckMyDuck.premain()` 用 `agentArg.split(";")` 解析参数，再按全局开关分三种模式（`getTransformer()`）：

| 模式 | `-D` 开关 | agentArg 格式 | 源码位置 |
|---|---|---|---|
| 容器字段（默认） | 无 | `<类内部名>;<字段名>;<类型>;<phase>` | `CMESuckMyDuck.java:174-185` |
| 注入方法 | `-Dcme_suck_my_duck.inject_method=true` | `<类内部名>;<方法名或方法名+描述符>` | `CMESuckMyDuck.java:142-157` |
| 局部变量 | `-Dcme_suck_my_duck.local_var_index=<n>` | `<类内部名>;<方法名或方法名+描述符>;<类型>` | `CMESuckMyDuck.java:158-173` |

- `inject_method` 与 `local_var_index` 同时设置时直接报错返回（`CMESuckMyDuck.java:143-146`）。容器模式与注入模式**全局互斥**，必须分两次启动。
- 类名：`args[0].replace(".", "/")`——点分全限定名与 `/` 内部名都可；README 的「`\` 代替 `.`」是文档笔误。
- 方法名：`args[1].replace("?", ";")`——命令行里描述符的 `;` 写成 `?`，例如 `launch([Ljava.lang.String?)V`。
- 方法匹配：源码判断 `name.equals(arg) || (name + descriptor).equals(arg)`；只写方法名会命中所有同名重载，写 `方法名+描述符` 才精确（`InjectLogTransformer.java:33`、同 `WrapLocalContainerTransformer.java:41`）。
- **命名空间**：类名／方法名必须与目标 JVM 实际加载的命名空间一致；生产重映射环境以日志栈显示的名字为准，不要从公开映射站混抄 obf 列（写错不报错、只静默不插桩）。不确定时走 `dump-classes`（第 6 节），不要手写 `inject` 目标。
- 多个 `-javaagent` 可在同一次 JVM 启动中共存：JVM 会按出现顺序分别调用 `premain()`，`CMESuckMyDuck` 的静态字段在同一份类里共享，所以**所有 `-javaagent` 共用同一组全局 `-D` 开关**，必须同属一种模式。例如全部写 `inject_method=true` 时，每条 agentArg 都只能是 `<类>;<方法>`。
- **参数书写顺序固定**：`-Xbootclasspath/a:`（若有）→ 所有 `-Dcme_suck_my_duck.*` → **`-javaagent:CMESuckMyDuck-<version>.jar` 永远在结尾**（多目标导出时多条 `-javaagent` 连续排在结尾），这样便于阅读、也便于直接粘进 JVM 参数栏；生成器已强制该顺序。
- 若目标类已被 JVM 加载，`premain()` 会尝试 `retransformClasses`；不可修改时只记 WARN（`CMESuckMyDuck.java:195-213`）。
- 未带 `-javaagent` 直接 `java -jar` 时进入离线单类转换：`java -jar CMESuckMyDuck.jar <输入.class> <输出.class> <agentArg>`（`CMESuckMyDuck.java:48-64`），README 未记载。

`build.gradle` 的 jar manifest 含 `Premain-Class`、`Main-Class`、`Can-Redefine-Classes: true`、`Can-Retransform-Classes: true`；依赖 gson 2.11.0、asm 9.6、jsr305，fastutil/guava 为 compileOnly。

## 2. 类型（Type.java 全部枚举值）

`typeName` 必须精确匹配下列字符串，大小写敏感；`Type.fromName()` 找不到会抛 `IllegalArgumentException`。

| typeName | 字段 descriptor（`getTypeFullClassName()`） |
|---|---|
| `List` | `Ljava/util/List;` |
| `Set` | `Ljava/util/Set;` |
| `Map` | `Ljava/util/Map;` |
| `Collection` | `Ljava/util/Collection;` |
| `Iterator` | `Ljava/util/Iterator;` |
| `ListIterator` | `Ljava/util/ListIterator;` |
| `ArrayList`（@Deprecated，仅当包装 List 不工作才用） | `Ljava/util/List;` |
| `IntList` / `LongList` / `ObjectList` | `Lit/unimi/dsi/fastutil/ints/IntList;` / `...longs/LongList;` / `...objects/ObjectList;` |
| `IntSet` / `LongSet` / `ObjectSet` | `Lit/unimi/dsi/fastutil/ints/IntSet;` / `...longs/LongSet;` / `...objects/ObjectSet;` |
| `Int2ObjectMap` / `Object2IntMap` | `Lit/unimi/dsi/fastutil/ints/Int2ObjectMap;` / `Lit/unimi/dsi/fastutil/objects/Object2IntMap;` |
| `Long2ObjectMap` / `Object2LongMap` / `Object2FloatMap` | `Lit/unimi/dsi/fastutil/longs/Long2ObjectMap;` / `...objects/Object2LongMap;` / `...objects/Object2FloatMap;` |
| `IntIterator` / `LongIterator` / `ObjectIterator` | `Lit/unimi/dsi/fastutil/ints/IntIterator;` / `...longs/LongIterator;` / `...objects/ObjectIterator;` |
| `IntListIterator` / `LongListIterator` / `ObjectListIterator` | `Lit/unimi/dsi/fastutil/ints/IntListIterator;` / `...longs/LongListIterator;` / `...objects/ObjectListIterator;` |
| `BiMap` / `Multiset` / `Multimap` | `Lcom/google/common/collect/BiMap;` / `.../Multiset;` / `.../Multimap;` |

README 声称「目前只支持 List / Set / Map / Int2ObjectMap / Object2IntMap 四种（原文自相矛盾）」——与代码不符，以本表为准。fastutil / guava 类型要求目标实例的类路径上存在对应库。

`phase` 仅 `static` / `nonstatic`（`Phase.java`）。`WrapContainerTransformer.java:91-107` 会比对字段实际访问标志与 descriptor：不符时记 FATAL、写入日志后停止日志线程（不会 JVM 退出），此时参数无效。

## 3. 系统属性全表

| 属性 | 默认值 | 源码实际效果 |
|---|---|---|
| `-Dcme_suck_my_duck.log_level=<int>` | `1` | `0`=DEBUG，记录查询类调用（如 `Map#get`、`Set#containsAll`）；默认只记 INFO 以上。日志量会显著变大，取证时通常保持默认。 |
| `-Dcme_suck_my_duck.asm_api_version=<int>` | `9`（ASM9） | 代码用 `level << 16` 构造 ASM API；老 MC（如 1.12.2）设 `5`。 |
| `-Dcme_suck_my_duck.file_max_entries=<int>` | `1000` | 每写满 N 条把 `CMESuckMyDuck.log` 改名为 `CMESuckMyDuck-old.log`（REPLACE_EXISTING，只保留新旧两份），再新建 `.log`；判读时两份都要上传。高频容器复现窗口长时调大到 `50000`（见 3.1）。 |
| `-Dcme_suck_my_duck.log_wait_time=<ms>` | `500` | 日志线程刷盘间隔。 |
| `-Dcme_suck_my_duck.whitelist_constructor_stacktrace=<str>` | `null`（不过滤） | 判定点在 `Log.canWrap()`，由 `Containers.newWrappedXxx()` 在**每次构造包装对象时**调用：取 `Thread.currentThread().getStackTrace()`，逐帧 `element.toString().contains(子串)`，任一帧命中才返回 `true` 并包装，否则原样返回原容器（**静默不包装、无日志**）。`null` 全放行，空串等价全放行。子串取崩溃栈上持有容器/创建容器的类的全限定名（`StackTraceElement.toString()` 形如 `类全名.方法(文件:行)`）；`nonstatic` 字段在构造链 `PUTFIELD` 上包装，故要求赋值发生在目标类的构造链上（如子类 `<init>` → 父类 `<init>` 内 `new 容器(...)`，栈上含子类帧）。 |
| `-Dcme_suck_my_duck.ignore_threads=<name1>;<name2>` | 空数组 | 按线程名**精确相等**忽略（如 `Server thread`），分号分隔；取证时不要设置，否则会丢证据。 |
| `-Dcme_suck_my_duck.log_strategy=<name>` | `ALL` | 按被写入值过滤：`ALL` / `NULL` / `NOT_NULL` / `ONE` / `ZERO` / `NEGATIVE_ONE` / `TRUE` / `FALSE`。README 未记载。 |
| `-Dcme_suck_my_duck.signature_filter=<sig>;<sig>` | `null`（全部） | 只输出精确签名，如 `put(Object, Object)`、`remove(Object)`、`iterator()`；以 `AbstractWrappedContainer.logModify/logQuery/logIteration` 中的字符串为准。README 未记载。 |
| `-Dcme_suck_my_duck.transform_to_thread_safe=<bool>`（鸵鸟模式） | `false` | 改为返回 `Collections.synchronizedXxx` 包装，**不再记录栈**，且性能下降，本质是掩盖问题。**除非用户明确说明用于实际规避问题，否则永不使用，也不用于排查/补采**；脚本须同时传 `--user-confirmed-workaround` 才生成。 |
| `-Dcme_suck_my_duck.output_class_binary=<bool>` | `false` | 把转换后的类按简名输出到工作目录 `<SimpleName>.class`。**只要需要检查特定类字节码，就用它把 class 吐出来**，不要靠猜；可用多个 `-javaagent` 一次导出多个类。产物是注入后的字节码，不是原始类。README 未记载。 |
| `-Dcme_suck_my_duck.inject_method=<bool>` | `false` | 切到注入方法模式，agentArg 改为 `<类>;<方法>`。 |
| `-Dcme_suck_my_duck.inject_directly_return=<bool>` | `false` | 注入后方法入口直接按返回类型返回默认值（`V`→RETURN、数值→0、对象→null），**不写 Trace 日志**。README 只提到参数名未提语义。 |
| `-Dcme_suck_my_duck.trace_id_updater=<类>;<方法>` | `null` | 给指定方法入口加 `TraceIdGenerator.updateTraceId()`，便于把跨方法调用串成同一 traceId。 |
| `-Dcme_suck_my_duck.trace_message_factory=<opcode>;<类>;<方法>;<返回类型>;<isInterface>` | `null` | 注入方法模式下用该方法返回值作为 Trace 消息。opcode 仅支持 `182`（INVOKEVIRTUAL，需实例 `ALOAD 0`）与 `178`（INVOKESTATIC）；返回类型的 `;` 写成 `?`（如 `Ljava/lang/String?`）；目标类与方法须现场核实，且须与目标 JVM 命名空间一致。README 未记载。 |
| `-Dcme_suck_my_duck.local_var_index=<int>` | `null` | 切到局部变量模式，agentArg 为 `<类>;<方法>;<类型>`；负数被拒绝。 |
| `-Dcme_suck_my_duck.match_local_index=<int>` | `-1`（每个匹配 ASTORE 都包） | 同一槽位被多次 ASTORE 复用时，指定第几个（0 起）匹配项。 |
| `-Dcme_suck_my_duck.stop_logging_if_exception_created=<bool>` | `true` | 默认 `TracedException` 创建时调用 `logger.fatal` 写出并停止日志线程；设 `false` 才**继续**记录。README 写成「false 停止记录」，与代码相反。 |

## 3.1 高频多实例容器的降噪顺序（源码依据）

**场景**：目标字段是每实例一份的高频容器（宿主类被大量实例化，如每个实体各持一份，并随实体 tick 每 tick 迭代一次）。

1. **先 `whitelist_constructor_stacktrace=<持有者类全限定名>`**：`Log.canWrap()` 只对命中构造栈的实例包装（`Containers.newWrappedSet` 等），其余实例原样返回——**唯一能减少被包装实例数的开关**，不产生任何日志开销。子串取崩溃栈上持有该容器的实体/目标类全限定名，构造链上必须真有该类帧。
2. **再抬高 `file_max_entries=50000`**：白名单后仍有每 tick 迭代记录，默认 1000 条轮转会把早期写入冲进 `-old.log` 并最终丢弃；`50000` 足以覆盖复现窗口。`CMESuckMyDuck.log` + `CMESuckMyDuck-old.log` 两份共约 2×N 条。
3. **不要首选 `signature_filter`**：它只过滤日志、不减实例；`WrappedSet` 的 `iterator()`／`spliterator()` 走 `logIteration` 且 `logAnyway()`，砍掉后丢失 `[Iteration]` 与「边遍历边改」先后顺序证据。`log_strategy` 对 `logAnyway()` 同样无效。
4. 白名单未命中时表现为：日志无该类 `Found class` / `Injected.` / `Type.construct`，且无任何 `[Modify]`——属未包装，不得判为「无竞争」。
5. `file_max_entries` 计数是日志线程 `lines` 变量，按写入条数（每次 `writeTo` 一行条目）计，不按文本行数。

## 4. 日志与判读

- 路径：源码 `SharedConstants.LOG_PATH = "CMESuckMyDuck"`，`Log.setLogFile()` 拼成相对路径 `CMESuckMyDuck.log`；**相对 JVM 工作目录**，不是 `mods/` 或 `config/`。超过 `file_max_entries` 轮转为 `CMESuckMyDuck-old.log`。
- 每条写/迭代/查询记录格式：`[yyyy-MM-dd HH:mm:ss.SSS] [线程名] [INFO] [traceId]: <消息>`，随后是 `SuckTrace` 调用栈（每行 `\tat ...`）；异常条目还带 `Caused by:` / `Suppressed:`。
- 消息标签：`[Modify]`（写）、`[Iteration]`（迭代器）、`[Query]`（查询，仅 debug 级别）。
- 触发异常的消息形如 `Check CMESuckMyDuck.log for details. Trace ID: <id>`，用该 id 在日志里锁定同一容器实例。
- 判读：同 traceId 内修改与迭代同线程 → 重入/边遍历边改；出现其他线程 `[Modify]` → 真竞争，按线程名回查 MOD。日志只证明记录到的写入，不证明不存在未记录的写入。
- **修改线程无需另跑注入趟**：线程名是每条记录的第二列，修改方的写入栈也在同一条 `[Modify]` 记录下；容器模式一趟即可给出「谁改了容器」。注入模式解决的是「某方法被谁调用／返回值是什么」，属另一类问题。
- `-Dcme_suck_my_duck.ignore_threads` 会静默跳过指定线程的记录，判读前须先确认用户是否设置过。

## 5. 启动器核对清单

1. `-javaagent` 在主类参数之前；路径相对 JVM 工作目录，`mods/CMESuckMyDuck-<实际版本>.jar` 需文件确实存在，否则用绝对路径。
2. 工作目录可写（日志落在该目录）。
3. 系统类路径可读 `gson` 与 `asm`；Minecraft 加载器通常已提供。其他 Java 项目按 README：`gson`、`asm` 的 `-cp` 在 `-javaagent` 之前，agent jar 的 `-cp` 在之后。
4. 老版本 MC 用 `-Dcme_suck_my_duck.asm_api_version=5`。
5. 两趟补采必须是两次独立启动：容器趟不带 `inject_method`，注入趟带 `inject_method=true` 且 agentArg 只有两段。但**CME／IOOBE 定位修改者只需容器趟**，不要为凑两趟多要一次重启；注入趟仅在确有方法入口／返回值目标时单独发起。

## 6. 导出特定类字节码（output_class_binary 标准流程）

**规则：凡需查看特定类字节码，就用本 agent 导出 `.class`，不靠日志或记忆推断。** 通用流程（目标类按样本现选，无固定清单）：

1. 安装：下载 `https://modrinth.com/mod/cme-is-bad/version/1.2.0`，把 `CMESuckMyDuck-1.2.0.jar` 放进 `mods/`，**不要更改文件名**；实例实际部署其他版本时用实际文件名（下文 `<实例版本>`）。
2. 选目标类：栈顶类、次帧类，及同一调用链上被同一批 mixin/coremod/transformer 改写的相邻类（含内部类 `$N`）；类名用运行时命名空间内部名（日志栈显示的名字；`a/b/C` 或 `a.b.C` 均由脚本转为内部名）。只写类名默认补 `;<clinit>`（类选择器，与映射无关）；需要核对具体方法时写 `<类>;<方法名或方法名+描述符>`。
3. 生成并加入游戏「Java 虚拟机参数」（不含引号），每个 `--target` 对应结尾一条 `-javaagent`，条数按目标数增减：

```bash
python build_agent_args.py dump-classes \
  --jar mods/CMESuckMyDuck-<实例版本>.jar \
  --target "<类A内部名>;<clinit>" \
  --target "<类B内部名>;<clinit>" \
  --target "<类C内部名>;<clinit>"
```

生成参数形态（`output_class_binary=true` + `inject_method=true` 固定在前，多条 `-javaagent` 连续排在结尾）：

```
-Dcme_suck_my_duck.output_class_binary=true -Dcme_suck_my_duck.inject_method=true -javaagent:mods/CMESuckMyDuck-<实例版本>.jar=<类A内部名>;<clinit> -javaagent:mods/CMESuckMyDuck-<实例版本>.jar=<类B内部名>;<clinit> -javaagent:mods/CMESuckMyDuck-<实例版本>.jar=<类C内部名>;<clinit>
```

4. 复现后在游戏工作目录收集**所有 `.class` 文件**（含生成辅助类）打包上传。

要点：

- `<clinit>` 是 JVM 规范的静态初始化方法名，`InjectLogTransformer` 的 `name.equals(methodName)` 会命中它，作为注入目标合法；它只是类选择器，与命名空间/映射无关。
- 多个 `-javaagent` 共用全局 `-D`，所以本流程固定 `inject_method=true`，每条 agentArg 都是 `<类>;<方法>`；不同模式的 agent 不能混在同一次启动。
- 导出发生在各 transformer 的 `transform()` 末尾（`Containers.OUTPUT_CLASS_BINARY` 分支），因此产物是**注入后**的字节码；该 agent 不提供原始字节码 dump。
- 产物是变换后的整份类，收集**所有** `.class` 而非仅目标类；占位符不得原样交付，也不得把任何一次样本的类清单写死在本 skill 里。

## 7. bootstrap 层类插桩（`java.*`）

**规则：目标类由 bootstrap classloader 加载时，必须把 agent jar 与 asm、gson 一起追加到 `-Xbootclasspath/a:`，否则插桩不生效；`-Xbootclasspath/a:` 与 `-javaagent` 两者缺一不可。**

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

- `-Xbootclasspath/a:` 分隔符 Windows 为 `;`、Unix 为 `:`；顺序 agent jar → asm → gson。
- 路径取报送方实例的实际 jar 与 `.minecraft/libraries`（或对应实例库目录）中实际存在的 asm、gson 版本，**不用本机同名文件核对或替代**；jar 文件名以用户实际部署文件为准，不擅自重命名。
- 脚本对 `java/`、`javax/`、`jdk/`、`sun/`、`com/sun/` 目标强制 `--boot-classpath`，缺失即拒绝生成。
- 目标类与方法名／描述符必须从指定来源现场核实，不得凭记忆填写；命名空间与目标 JVM 实际加载的一致。
- Java 9+ 的模块系统不改变该需求：bootstrap 加载器仍看不到系统类路径上的 agent 类，故仍需追加 bootclasspath。
- 复现后要求上传新的崩溃信息与 `CMESuckMyDuck.log`（含轮转的 `CMESuckMyDuck-old.log`）；措辞限定为「补采运行时证据，非修复方案」。

## 8. README 与源码差异速查

- 类型列表严重过期（见第 2 节）；类名分隔符说明错误（`/` 不是 `\`）。
- `stop_logging_if_exception_created` 语义写反（见第 3 节）。
- 缺少 `log_strategy`、`signature_filter`、`output_class_binary`、`inject_directly_return`、`trace_message_factory`、`local_var_index` 的 `match_local_index` 细节、离线单类转换模式。
- README 示例用 `1.0.0` jar 名；代码版本是 1.2.1，GitHub 最新发布 1.1.0、Modrinth 有 1.2.0；一律用用户实际 jar 名且不要改名。

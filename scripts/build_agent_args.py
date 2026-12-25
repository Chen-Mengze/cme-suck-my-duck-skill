#!/usr/bin/env python3
"""Generate CME-Suck-My-Duck -javaagent arguments from verified targets.

Modes: container / inject / local / two-pass / dump-classes (multi-agent
.class export). Output order is always -Xbootclasspath/a: (if any), then
-Dcme_suck_my_duck.*, then every -javaagent:CMESuckMyDuck-<version>.jar LAST.
Usage follows the repository's actual code (main branch, version 1.2.1),
not the outdated README. This script only prints JVM arguments; it never
runs the agent or touches a Minecraft installation.
"""
import argparse
import sys

# Type.java: typeName -> field descriptor (getTypeFullClassName())
TYPE_DESCRIPTORS = {
    "List": "Ljava/util/List;",
    "Set": "Ljava/util/Set;",
    "Map": "Ljava/util/Map;",
    "Collection": "Ljava/util/Collection;",
    "Iterator": "Ljava/util/Iterator;",
    "ListIterator": "Ljava/util/ListIterator;",
    "ArrayList": "Ljava/util/List;",  # deprecated in Type.java
    "IntList": "Lit/unimi/dsi/fastutil/ints/IntList;",
    "LongList": "Lit/unimi/dsi/fastutil/longs/LongList;",
    "ObjectList": "Lit/unimi/dsi/fastutil/objects/ObjectList;",
    "IntSet": "Lit/unimi/dsi/fastutil/ints/IntSet;",
    "LongSet": "Lit/unimi/dsi/fastutil/longs/LongSet;",
    "ObjectSet": "Lit/unimi/dsi/fastutil/objects/ObjectSet;",
    "Int2ObjectMap": "Lit/unimi/dsi/fastutil/ints/Int2ObjectMap;",
    "Object2IntMap": "Lit/unimi/dsi/fastutil/objects/Object2IntMap;",
    "Long2ObjectMap": "Lit/unimi/dsi/fastutil/longs/Long2ObjectMap;",
    "Object2LongMap": "Lit/unimi/dsi/fastutil/objects/Object2LongMap;",
    "Object2FloatMap": "Lit/unimi/dsi/fastutil/objects/Object2FloatMap;",
    "IntIterator": "Lit/unimi/dsi/fastutil/ints/IntIterator;",
    "LongIterator": "Lit/unimi/dsi/fastutil/longs/LongIterator;",
    "ObjectIterator": "Lit/unimi/dsi/fastutil/objects/ObjectIterator;",
    "IntListIterator": "Lit/unimi/dsi/fastutil/ints/IntListIterator;",
    "LongListIterator": "Lit/unimi/dsi/fastutil/longs/LongListIterator;",
    "ObjectListIterator": "Lit/unimi/dsi/fastutil/objects/ObjectListIterator;",
    "BiMap": "Lcom/google/common/collect/BiMap;",
    "Multiset": "Lcom/google/common/collect/Multiset;",
    "Multimap": "Lcom/google/common/collect/Multimap;",
}
LOG_STRATEGIES = [
    "ALL", "NULL", "NOT_NULL", "ONE", "ZERO", "NEGATIVE_ONE", "TRUE", "FALSE"
]
DEFAULT_JAR = "mods/CMESuckMyDuck-1.1.0.jar"


def die(message):
    print("ERROR: " + message, file=sys.stderr)
    raise SystemExit(2)


def normalize_class(value):
    """Source code does args[0].replace('.', '/')."""
    if not value or not value.strip():
        die("类名不能为空")
    value = value.strip()
    if value.startswith("L") and value.endswith(";"):
        value = value[1:-1]
    return value.replace(".", "/")


def normalize_method(value):
    """Source code does args[1].replace('?', ';') for method arguments."""
    if not value or not value.strip():
        die("方法名不能为空")
    value = value.strip().replace("?", ";")
    if any(ch.isspace() for ch in value):
        die("方法参数不能含空白字符")
    return value


def verify_field_name(field, source):
    if not source or not source.strip():
        die("字段名未核实：请通过 --verified-source 注明公开代码仓库/javap/linkie/mappings.dev 来源")
    if ";" in field or any(ch.isspace() for ch in field):
        die("字段名不合法：" + field)


def agent_arg(jar, body):
    arg = "-javaagent:" + jar + "=" + body
    if any(ch.isspace() for ch in arg):
        first, rest = arg.split("=", 1)
        arg = first + '="' + rest + '"'
    return arg


def needs_bootstrap(cls):
    """java.* / javax.* / jdk.* / sun.* classes are loaded by the bootstrap loader."""
    normalized = normalize_class(cls)
    return normalized.startswith(("java/", "javax/", "jdk/", "sun/", "com/sun/"))


def common_properties(args):
    """Return -D args shared by all modes."""
    if getattr(args, "transform_to_thread_safe", None) == "true" and not getattr(args, "user_confirmed_workaround", False):
        die("鸵鸟模式（transform_to_thread_safe=true）仅在用户明确说明用于实际规避问题时可用，"
            "永不用于排查/补采；确属该场景请加 --user-confirmed-workaround")
    props = []
    if args.boot_classpath:
        props.insert(0, "-Xbootclasspath/a:" + args.boot_classpath)
    simple = {
        "log_level": "cme_suck_my_duck.log_level",
        "asm_api_version": "cme_suck_my_duck.asm_api_version",
        "file_max_entries": "cme_suck_my_duck.file_max_entries",
        "log_wait_time": "cme_suck_my_duck.log_wait_time",
        "whitelist_constructor_stacktrace": "cme_suck_my_duck.whitelist_constructor_stacktrace",
        "ignore_threads": "cme_suck_my_duck.ignore_threads",
        "signature_filter": "cme_suck_my_duck.signature_filter",
        "log_strategy": "cme_suck_my_duck.log_strategy",
        "trace_id_updater": "cme_suck_my_duck.trace_id_updater",
        "trace_message_factory": "cme_suck_my_duck.trace_message_factory",
        "stop_logging_if_exception_created": "cme_suck_my_duck.stop_logging_if_exception_created",
    }
    booleans = {
        "transform_to_thread_safe": "cme_suck_my_duck.transform_to_thread_safe",
        "output_class_binary": "cme_suck_my_duck.output_class_binary",
        "inject_directly_return": "cme_suck_my_duck.inject_directly_return",
    }
    prop_index = {}
    for attr, prop in simple.items():
        value = getattr(args, attr, None)
        if value is not None:
            prop_index[prop] = len(props)
            props.append("-D" + prop + "=" + value)
    for attr, prop in booleans.items():
        value = getattr(args, attr, None)
        if value is not None:
            prop_index[prop] = len(props)
            props.append("-D" + prop + "=" + value)
    if args.trace_id_updater:
        parts = args.trace_id_updater.split(";")
        if len(parts) < 2:
            die("trace_id_updater 格式应为 <类>;<方法>")
        prop = "cme_suck_my_duck.trace_id_updater"
        value = normalize_class(parts[0]) + ";" + normalize_method(parts[1])
        props[prop_index[prop]] = "-D" + prop + "=" + value
    if args.trace_message_factory:
        parts = args.trace_message_factory.split(";")
        if len(parts) != 5 or parts[0] not in ("178", "182"):
            die("trace_message_factory 格式应为 178|182;<类>;<方法>;<返回类型>;<isInterface>")
        prop = "cme_suck_my_duck.trace_message_factory"
        parts[1] = normalize_class(parts[1])
        props[prop_index[prop]] = "-D" + prop + "=" + ";".join(parts)
    return props


def render(title, jar, body, props, source_note=None, extra_note=None):
    render_multi(title, jar, [body], props, source_note, extra_note)


def render_multi(title, jar, bodies, props, source_note=None, extra_note=None):
    # Fixed order for readability: -Xbootclasspath/a: first, then all -Dcme_suck_my_duck.*,
    # and every -javaagent:CMESuckMyDuck-<version>.jar LAST (one or more entries).
    ordered_props = sorted(props, key=lambda p: 0 if p.startswith("-X") else 1 if p.startswith("-D") else 2)
    agents = [agent_arg(jar, body) for body in bodies]
    line = " ".join(ordered_props + agents)
    print("[" + title + "]")
    if source_note:
        print("目标来源：" + source_note)
    print("JVM 参数（放在主类之前）：")
    print(line)
    if extra_note:
        print(extra_note)
    print()


def add_common(parser):
    parser.add_argument("--jar", default=DEFAULT_JAR,
                        help="agent jar 路径；默认 " + DEFAULT_JAR + "，请用报送方实际文件名替换")
    parser.add_argument("--boot-classpath",
                        help="目标为 bootstrap 层类时必填：agent jar;asm jar;gson jar，生成 -Xbootclasspath/a:...；Windows 用 ;、Unix 用 : 分隔")
    parser.add_argument("--log-level", choices=["0", "1"])
    parser.add_argument("--asm-api-version", help="例如 5 表示 ASM5；默认 9")
    parser.add_argument("--file-max-entries")
    parser.add_argument("--log-wait-time")
    parser.add_argument("--whitelist-constructor-stacktrace")
    parser.add_argument("--ignore-threads", help="分号分隔的线程名，取证时不要设置")
    parser.add_argument("--signature-filter",
                        help="只记录指定签名，分号分隔，如 put(Object, Object);remove(Object)；与 log_strategy 叠加")
    parser.add_argument("--log-strategy", choices=LOG_STRATEGIES,
                        help="按写入/查询值过滤：NULL/NOT_NULL/ONE/ZERO/NEGATIVE_ONE/TRUE/FALSE；默认 ALL")
    parser.add_argument("--transform-to-thread-safe", choices=["true", "false"],
                        help="鸵鸟模式：true 把容器换成同步包装且停止 Trace 记录；仅当用户明确说明用于实际规避问题时，配合 --user-confirmed-workaround 使用")
    parser.add_argument("--user-confirmed-workaround", action="store_true",
                        help="仅当用户明确说明 transform_to_thread_safe 用于实际规避问题时才加；否则禁止启用鸵鸟模式")
    parser.add_argument("--output-class-binary", choices=["true", "false"],
                        help="true 导出注入后的类到工作目录 <SimpleName>.class，用于核验插桩是否命中")
    parser.add_argument("--inject-directly-return", choices=["true", "false"],
                        help="true 让注入方法入口直接返回默认值，不写 Trace 日志且改变行为；仅短时隔离实验")
    parser.add_argument("--trace-id-updater", help="<类>;<方法>；给该方法入口注入 TraceIdGenerator.updateTraceId()")
    parser.add_argument("--trace-message-factory",
                        help="178|182;<类>;<方法>;<返回类型>;<isInterface>；仅 inject 模式，记录方法返回值作为 Trace 消息")
    parser.add_argument("--stop-logging-if-exception-created", choices=["true", "false"],
                        help="默认 true（遇 TracedException 停止日志）；false 才继续记录")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="mode", required=True)

    p = sub.add_parser("container", help="容器字段模式（默认）")
    p.add_argument("--class", dest="cls", required=True)
    p.add_argument("--field", required=True)
    p.add_argument("--type", required=True, choices=sorted(TYPE_DESCRIPTORS))
    p.add_argument("--phase", required=True, choices=["static", "nonstatic"])
    p.add_argument("--verified-source", help="字段名核实的公开来源（必填，缺失则输出「字段名未核实」并停止）")
    add_common(p)

    p = sub.add_parser("inject", help="注入方法模式（全局开关 inject_method）")
    p.add_argument("--class", dest="cls", required=True)
    p.add_argument("--method", required=True, help="方法名或方法名+描述符，描述符里的 ; 写成 ?")
    p.add_argument("--method-source", required=True, help="方法名核实的公开来源")
    add_common(p)

    p = sub.add_parser("local", help="局部变量模式（local_var_index）")
    p.add_argument("--class", dest="cls", required=True)
    p.add_argument("--method", required=True)
    p.add_argument("--type", required=True, choices=sorted(TYPE_DESCRIPTORS))
    p.add_argument("--index", required=True, type=int, help="ASTORE 槽位索引，非负")
    p.add_argument("--match-index", type=int, default=-1, help="第几个匹配 ASTORE，0 起；默认 -1 全部")
    p.add_argument("--verified-source", help="字段名核实的公开来源（必填，缺失则输出「字段名未核实」并停止）")
    add_common(p)

    p = sub.add_parser("two-pass", help="容器模式 + 注入方法模式两趟（互斥，分两次启动；CME 定位修改者只需容器一趟，用 two-pass 前先确认确有方法层目标）")
    p.add_argument("--class", dest="cls", required=True, help="容器字段所在类")
    p.add_argument("--field", required=True)
    p.add_argument("--type", required=True, choices=sorted(TYPE_DESCRIPTORS))
    p.add_argument("--phase", required=True, choices=["static", "nonstatic"])
    p.add_argument("--verified-source", help="字段名核实的公开来源（必填，缺失则输出「字段名未核实」并停止）")
    p.add_argument("--inject-class", dest="inject_cls", required=True)
    p.add_argument("--inject-method", required=True)
    p.add_argument("--method-source", required=True)
    add_common(p)

    p = sub.add_parser("dump-classes", help="导出指定类注入后的 .class（多个 -javaagent，一次启动）")
    p.add_argument("--target", dest="targets", action="append", required=True,
                   help="<类内部名>;<方法名或方法名+描述符>；只写类名时默认取 <clinit>")
    p.add_argument("--class-source", help="目标类/方法来源说明（可选）")
    add_common(p)

    args = parser.parse_args()
    targets = []
    for attr in ("cls", "inject_cls"):
        value = getattr(args, attr, None)
        if value:
            targets.append(normalize_class(value))
    if args.mode == "dump-classes":
        for raw in args.targets:
            targets.append(normalize_class(raw.partition(";")[0]))
    if any(needs_bootstrap(cls) for cls in targets) and not args.boot_classpath:
        die("目标包含 bootstrap 层类（java/...）：必须用 --boot-classpath 把 agent jar + asm + gson 加入 -Xbootclasspath/a:，否则插桩不生效")
    props = common_properties(args)
    jar = args.jar
    if args.transform_to_thread_safe == "true":
        note = "用户明确要求的实际规避问题（鸵鸟模式），非排查/补采手段；-javaagent 必须在主类之前，jar 放 mods/ 或用绝对路径，工作目录可写。"
    else:
        note = "补采运行时证据定位目标，非修复方案；-javaagent 必须在主类之前，jar 放 mods/ 或用绝对路径，工作目录可写（日志 CMESuckMyDuck.log / CMESuckMyDuck-old.log）。"
    if args.inject_directly_return == "true":
        note += " 注意：inject_directly_return=true 会跳过 Trace 日志并改变目标方法行为，仅作短时隔离实验。"
    if args.output_class_binary == "true":
        note += " 注意：output_class_binary=true 会在工作目录输出 <目标类简名>.class，用于核验插桩是否命中。"
    if args.transform_to_thread_safe == "true":
        note += " 注意：鸵鸟模式已启用，仅用于用户明确要求的实际规避问题，不是排查手段。"
    if args.boot_classpath:
        note += " 目标为 bootstrap 层类：agent jar + asm + gson 必须在 -Xbootclasspath/a:；Windows 用 ;、Unix 用 :；路径按报送方实例实际库路径，不用本机路径核对。"

    if args.mode == "container":
        verify_field_name(args.field, args.verified_source)
        body = ";".join([normalize_class(args.cls), args.field, args.type, args.phase])
        render("容器模式", jar, body, props, args.verified_source, note)
    elif args.mode == "inject":
        body = ";".join([normalize_class(args.cls), normalize_method(args.method)])
        render("注入方法模式", jar, body, props + ["-Dcme_suck_my_duck.inject_method=true"],
               args.method_source, note)
    elif args.mode == "local":
        verify_field_name(args.field if hasattr(args, "field") else "local", args.verified_source)
        if args.index < 0:
            die("local_var_index 不能为负")
        local_props = list(props) + ["-Dcme_suck_my_duck.local_var_index=" + str(args.index)]
        if args.match_index != -1:
            local_props.append("-Dcme_suck_my_duck.match_local_index=" + str(args.match_index))
        body = ";".join([normalize_class(args.cls), normalize_method(args.method), args.type])
        render("局部变量模式", jar, body, local_props, args.verified_source, note)
    elif args.mode == "dump-classes":
        dump_props = [p for p in props if not p.startswith("-Dcme_suck_my_duck.output_class_binary=")]
        dump_props += ["-Dcme_suck_my_duck.output_class_binary=true",
                       "-Dcme_suck_my_duck.inject_method=true"]
        bodies = []
        for raw in args.targets:
            cls, sep, method = raw.partition(";")
            if not sep:
                method = "<clinit>"
            bodies.append(";".join([normalize_class(cls), normalize_method(method)]))
        render_multi(
            "字节码导出（多目标）", jar, bodies, dump_props,
            args.class_source or "JVM 规范 <clinit> / 用户指定目标",
            "所有 -javaagent 共用同一组全局 -D 开关，本模式固定 inject_method=true；"
            "每个目标类在 JVM 工作目录输出 <简名>.class。复现问题后收集游戏目录所有 .class 文件打包上传。"
        )
    else:
        verify_field_name(args.field, args.verified_source)
        body1 = ";".join([normalize_class(args.cls), args.field, args.type, args.phase])
        body2 = ";".join([normalize_class(args.inject_cls), normalize_method(args.inject_method)])
        render("第 1 趟：容器模式", jar, body1, props, args.verified_source)
        render("第 2 趟：注入方法模式", jar, body2,
               props + ["-Dcme_suck_my_duck.inject_method=true"], args.method_source,
               "两趟必须分别启动，不得合并到同一次 JVM；-Dcme_suck_my_duck.inject_method 是全局开关。"
               "注意：CME／IOOBE 定位修改者只需第 1 趟（容器模式的 [Modify] 记录自带线程名与栈），"
               "第 2 趟仅用于确有方法入口／返回值目标时。" + note)


if __name__ == "__main__":
    main()

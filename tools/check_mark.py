#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_mark.py — 把商标类别分析的验收标准机检化。
用法: python tools/check_mark.py [analysis.md]
末行固定输出 RESULT: PASS 或 RESULT: FAIL
检查项:
  AC1 四类各 >= 5 项
  AC2 每个项目都标注业务场景
  AC3 优先级建议含分批(第一批/第二批/观察)且每批列出类别与项目
  结构  四类群组号都在合法四位范围, 且与所属类别一致
"""
import re
import sys
import os

LEGAL = {
    9: (901, 999),
    35: (3501, 3599),
    41: (4101, 4199),
    42: (4201, 4299),
}
PREFIX = {9: "09", 35: "35", 41: "41", 42: "42"}

ROW_RE = re.compile(r"^\|\s*(\d+)-(\d+)\s*\|\s*(\d{4})\s*\|([^|]+)\|([^|]+)\|([^|]+)\|")


def parse_sections(text):
    """按 '## ... 第 N 类' 分节, 收集每节表格行。"""
    sections = {9: [], 35: [], 41: [], 42: []}
    cur = None
    for line in text.splitlines():
        m = re.match(r"^##\s*[一二三四五六七八九十]+、\s*第\s*(\d+)\s*类", line)
        if m:
            c = int(m.group(1))
            cur = c if c in sections else None
            continue
        if line.startswith("## "):
            # 其它二级标题(如优先级建议)结束类别收集
            cur = None
        if cur is not None:
            rm = ROW_RE.match(line)
            if rm:
                sections[cur].append({
                    "cls": cur,
                    "idx": int(rm.group(2)),
                    "group": rm.group(3),
                    "name": rm.group(4).strip(),
                    "scenario": rm.group(5).strip(),
                    "priority": rm.group(6).strip(),
                })
    return sections


def parse_batches(text):
    """提取 '优先级建议' 一节, 按 ### 第X批 切分。"""
    lines = text.splitlines()
    start = None
    for i, ln in enumerate(lines):
        if "优先级建议" in ln and ln.startswith("##"):
            start = i
            break
    if start is None:
        return []
    block = []
    for ln in lines[start + 1:]:
        if ln.startswith("## ") and "优先级" not in ln:
            break
        block.append(ln)
    body = "\n".join(block)
    # 按 ### 第X批 切
    parts = re.split(r"^###\s*(第[一二三]批[^\n]*)$", body, flags=re.MULTILINE)
    batches = []
    # parts: [pre, header1, content1, header2, content2, ...]
    for j in range(1, len(parts), 2):
        header = parts[j].strip()
        content = parts[j + 1] if j + 1 < len(parts) else ""
        batches.append({"header": header, "content": content})
    return batches


def analyze(text):
    sections = parse_sections(text)
    counts = {c: len(sections[c]) for c in (9, 35, 41, 42)}

    # AC1
    ac1 = all(counts[c] >= 5 for c in (9, 35, 41, 42))

    # AC2 + 结构
    total = 0
    with_scenario = 0
    structure_ok = True
    illegal = []
    for c in (9, 35, 41, 42):
        for it in sections[c]:
            total += 1
            if it["scenario"] and it["scenario"] not in ("-", "—", ""):
                with_scenario += 1
            g = it["group"]
            lo, hi = LEGAL[c]
            ok = g.startswith(PREFIX[c]) and lo <= int(g) <= hi
            if not ok:
                structure_ok = False
                illegal.append("%s-%s(%s)" % (c, it["idx"], g))
    ac2 = (total > 0 and with_scenario == total)

    # AC3
    batches = parse_batches(text)
    batch_items_ok = len(batches) >= 1
    has_observe = False
    for b in batches:
        if "观察" in b["header"]:
            has_observe = True
        has_class = re.search(r"第\s*(9|35|41|42)\s*类", b["content"]) is not None
        has_item = re.search(r"\b\d+-\d+\b", b["content"]) is not None
        if not (has_class and has_item):
            batch_items_ok = False
    ac3 = (len(batches) == 3 and has_observe and batch_items_ok)

    result = {
        "counts": counts,
        "ac1": ac1,
        "total": total,
        "with_scenario": with_scenario,
        "ac2": ac2,
        "batches": len(batches),
        "batch_items_ok": batch_items_ok,
        "has_observe": has_observe,
        "ac3": ac3,
        "structure_ok": structure_ok,
        "illegal": illegal,
    }
    result["pass"] = ac1 and ac2 and ac3 and structure_ok
    return result


def render(r):
    c = r["counts"]
    print("AC1 classes_items: cls9=%d cls35=%d cls41=%d cls42=%d all_ge_5=%s"
          % (c[9], c[35], c[41], c[42], str(r["ac1"]).lower()))
    print("AC2 scenario_tag: items=%d with_scenario=%d pass=%s"
          % (r["total"], r["with_scenario"], str(r["ac2"]).lower()))
    print("AC3 batches: batches=%d has_observe=%s batch_items_ok=%s pass=%s"
          % (r["batches"], str(r["has_observe"]).lower(),
             str(r["batch_items_ok"]).lower(), str(r["ac3"]).lower()))
    print("STRUCT group_range: structure_ok=%s illegal=%s"
          % (str(r["structure_ok"]).lower(),
             ",".join(r["illegal"]) if r["illegal"] else "none"))
    print("RESULT: %s" % ("PASS" if r["pass"] else "FAIL"))


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "analysis.md"
    if not os.path.exists(path):
        print("ERROR: file not found: %s" % path)
        print("RESULT: FAIL")
        sys.exit(1)
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    r = analyze(text)
    render(r)
    if not r["pass"]:
        sys.exit(1)


if __name__ == "__main__":
    main()

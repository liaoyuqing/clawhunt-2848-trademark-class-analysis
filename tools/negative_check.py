#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""negative_check.py — 反向对照, 证明 check_mark.py 的断言不是空跑。
依次制造故障, 断言 check_mark 变红; 再还原, 断言全绿。
所有断言结果打印, 末行 RESULT: PASS/FAIL (PASS 表示反向对照符合预期)。
"""
import os
import re
import sys
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ANALYSIS = os.path.join(ROOT, "analysis.md")
CHECK = os.path.join(ROOT, "tools", "check_mark.py")


def run_check(path):
    r = subprocess.run([sys.executable, CHECK, path],
                       capture_output=True, text=True, encoding="utf-8")
    out = (r.stdout or "") + (r.stderr or "")
    last = [ln for ln in out.strip().splitlines() if ln.strip()][-1] if out.strip() else ""
    return r.returncode, last.strip()


def write_tmp(text):
    p = os.path.join(ROOT, "tools", "_neg_tmp.md")
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)
    return p


def main():
    with open(ANALYSIS, "r", encoding="utf-8") as f:
        base = f.read()

    results = []

    # 0) 基线全绿
    rc, last = run_check(ANALYSIS)
    ok0 = (rc == 0 and last == "RESULT: PASS")
    results.append(("baseline_all_green", ok0, last))

    # 1) 删除第 41 类 2 个项目 -> AC1 红
    # 去掉第 41 类表格中最后两行(41-4, 41-5)
    lines = base.splitlines()
    out = []
    removed = 0
    for ln in lines:
        if re.match(r"^\|\s*41-(4|5)\s*\|", ln):
            removed += 1
            continue
        out.append(ln)
    t1 = "\n".join(out)
    assert removed == 2, "expected remove 2 rows class41, got %d" % removed
    p1 = write_tmp(t1)
    rc, last = run_check(p1)
    ok1 = (rc != 0 and last == "RESULT: FAIL" and "all_ge_5=false" in subprocess.run(
        [sys.executable, CHECK, p1], capture_output=True, text=True, encoding="utf-8").stdout)
    results.append(("del_class41_two_items_AC1_red", ok1, last))

    # 2) 抹掉一条业务场景 -> AC2 红 (把 35-1 行业务场景列改为 '-')
    t2 = re.sub(r"^(\|\s*35-1\s*\|[^|]*\|[^|]*\|)[^|]*\|", r"\1 - |", base, flags=re.MULTILINE)
    p2 = write_tmp(t2)
    rc, last = run_check(p2)
    ok2 = (rc != 0 and last == "RESULT: FAIL")
    results.append(("blank_one_scenario_AC2_red", ok2, last))

    # 3) 删掉第二批 -> AC3 红
    t3 = re.sub(r"###\s*第二批.*?(?=###\s*第三批)", "", base, flags=re.DOTALL)
    if "### 第二批" not in t3:
        p3 = write_tmp(t3)
        rc, last = run_check(p3)
        ok3 = (rc != 0 and last == "RESULT: FAIL")
    else:
        ok3, last = False, "could-not-remove-2nd-batch"
    results.append(("remove_2nd_batch_AC3_red", ok3, last))

    # 4) 非法群组号 -> 结构红 (把 9-1 群组号改成 0999 -> 仍合法; 用 4220 跨类 -> 非法)
    t4 = re.sub(r"^(\|\s*9-1\s*\|\s*)0901", r"\g<1>4220", base, flags=re.MULTILINE)
    p4 = write_tmp(t4)
    rc, last = run_check(p4)
    ok4 = (rc != 0 and last == "RESULT: FAIL")
    results.append(("illegal_group_STRUCT_red", ok4, last))

    # 5) 还原 -> 全绿
    rc, last = run_check(ANALYSIS)
    ok5 = (rc == 0 and last == "RESULT: PASS")
    results.append(("restore_all_green", ok5, last))

    # 清理临时文件
    tmp = os.path.join(ROOT, "tools", "_neg_tmp.md")
    if os.path.exists(tmp):
        os.remove(tmp)

    allok = all(x[1] for x in results)
    for name, ok, last in results:
        print("CHECK %-32s %s  (%s)" % (name, "OK" if ok else "BAD", last))
    print("RESULT: %s" % ("PASS" if allok else "FAIL"))
    sys.exit(0 if allok else 1)


if __name__ == "__main__":
    main()

"""sop-lint：校验 sop/templates/visit.json 是否符合模板约定。

通过条件（全部来自本单范围描述）：
- 触发 event=visit.scheduled，绑定对象 visit，cancel_on=visit.cancelled
- 恰好 5 步，编号 1-5，每步含责任岗位、执行时限与输出
- 第①步含检查项「核验预约」「发放访客码」，含「未到访」选项：
  选择后实例取消并通知招商顾问
- 第②至⑤步含条件跳过（来访目的不是招商时自动跳过）
- 第③步六个参观点位齐全
- 第④步输出意向等级 A / B / C / D，第⑤步时限含 24 小时
- 度量口径为到访转线索率

用法：python3 -m sop_engine.lint sop/templates/visit.json
通过打印 SOP-LINT: PASS，失败打印全部错误并 exit 1。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

TOUR_POINTS = ["前台与品牌墙", "开放工位区", "独立办公室", "会议室", "路演厅", "休闲区"]


def lint_template(template: dict) -> list[str]:
    errors: list[str] = []

    trigger = template.get("trigger", {})
    if trigger.get("event") != "visit.scheduled":
        errors.append("触发 event 必须是 visit.scheduled，实为 %s" % trigger.get("event"))
    binding = template.get("binding", {})
    if binding.get("object") != "visit":
        errors.append("绑定对象必须是 visit，实为 %s" % binding.get("object"))
    if template.get("cancel_on") != "visit.cancelled":
        errors.append("cancel_on 必须是 visit.cancelled，实为 %s" % template.get("cancel_on"))

    steps = template.get("steps", [])
    if len(steps) != 5:
        errors.append("步骤数必须是 5，实为 %d" % len(steps))
    numbers = [s.get("number") for s in steps]
    if numbers != [1, 2, 3, 4, 5]:
        errors.append("步骤编号必须是 1-5 连续，实为 %s" % numbers)

    for step in steps:
        label = "第 %s 步" % step.get("number")
        if not step.get("role"):
            errors.append("%s 缺少责任岗位" % label)
        if not step.get("due"):
            errors.append("%s 缺少执行时限" % label)
        if not step.get("outputs"):
            errors.append("%s 缺少输出" % label)

    by_number = {s.get("number"): s for s in steps}
    step1 = by_number.get(1, {})
    checks1 = step1.get("checks", [])
    for required in ["核验预约", "发放访客码"]:
        if required not in checks1:
            errors.append("第①步检查项缺少「%s」" % required)
    no_show = step1.get("no_show", {})
    if no_show.get("option") != "未到访":
        errors.append("第①步缺少「未到访」选项")
    if no_show.get("action") != "cancel_instance_and_notify":
        errors.append("第①步「未到访」后动作必须是取消实例并通知")
    if no_show.get("notify") != "招商顾问":
        errors.append("第①步「未到访」后须通知招商顾问")

    for number in (2, 3, 4, 5):
        step = by_number.get(number, {})
        if "skip_when" not in step:
            errors.append("第 %d 步缺少条件跳过（来访目的不是招商时自动跳过）" % number)

    step3 = by_number.get(3, {})
    for point in TOUR_POINTS:
        if point not in step3.get("checks", []):
            errors.append("第③步缺少参观点位「%s」" % point)

    step4 = by_number.get(4, {})
    if "意向等级 A / B / C / D" not in step4.get("outputs", []):
        errors.append("第④步输出缺少意向等级 A / B / C / D")
    step5 = by_number.get(5, {})
    if "24 小时" not in str(step5.get("due", "")):
        errors.append("第⑤步时限须含 24 小时")

    metric = template.get("metric", {})
    if metric.get("name") != "到访转线索率":
        errors.append("度量口径必须是到访转线索率，实为 %s" % metric.get("name"))

    return errors


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("用法：python3 -m sop_engine.lint <模板 JSON 路径>", file=sys.stderr)
        return 2
    template = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    errors = lint_template(template)
    if errors:
        print("SOP-LINT: FAIL")
        for err in errors:
            print("  - %s" % err)
        return 1
    print("SOP-LINT: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

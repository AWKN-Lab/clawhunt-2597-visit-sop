"""招商接待与参观 SOP 模板的最小执行引擎（样品实现）。

只用虚构测试数据。正式交付时把接口桩换成 S3-SALES / 参观记录
真实接口，模板字段、步骤编号与跳过语义保持不变。
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path

TOUR_POINTS = ["前台与品牌墙", "开放工位区", "独立办公室", "会议室", "路演厅", "休闲区"]
INTENT_GRADES = ["A", "B", "C", "D"]
FOLLOW_UP_WINDOW = timedelta(hours=24)


def load_template(path: str | Path) -> dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


class SopInstance:
    """一次参观的 SOP 实例。"""

    def __init__(self, template: dict, event: dict):
        self.template = template
        self.visit_id = event["visit_id"]
        self.purpose = event.get("purpose", "招商")
        self.scheduled_at = event.get("scheduled_at")
        self.status = "active"  # active / cancelled / completed
        self.cancel_reason = None
        self.notifications: list[dict] = []
        self.visit_record: dict = {}
        self.arrived_at = None
        self.steps: dict[int, dict] = {}
        for step in template["steps"]:
            state = "pending"
            reason = None
            if step["number"] >= 2 and self.purpose != "招商":
                state = "skipped"
                reason = "来访目的不是招商：%s" % self.purpose
            self.steps[step["number"]] = {
                "state": state,
                "reason": reason,
                "outputs": {},
            }

    def step_state(self, number: int) -> str:
        return self.steps[number]["state"]

    def complete_step(self, number: int, payload: dict) -> dict:
        if self.status != "active":
            raise ValueError("实例已 %s，不能再执行步骤" % self.status)
        step = self.steps[number]
        if step["state"] == "skipped":
            raise ValueError("第 %d 步已按条件自动跳过" % number)
        if step["state"] == "done":
            raise ValueError("第 %d 步已完成，不重复执行" % number)

        if number == 1:
            if not payload.get("attended", True):
                self.status = "cancelled"
                self.cancel_reason = "未到访"
                self.notifications.append({
                    "to": "招商顾问",
                    "message": "参观 %s 未到访，实例已取消" % self.visit_id,
                })
                step["state"] = "done"
                step["outputs"] = {"未到访": True}
                return step
            self.arrived_at = payload.get("arrived_at")
            step["outputs"] = {
                "实际到访时间": payload.get("arrived_at"),
                "来访人数": payload.get("visitor_count"),
            }
        elif number == 2:
            for key in ["产业方向（字典）", "空间需求（工位数区间）", "预算区间分档", "决策人角色"]:
                if key not in payload:
                    raise ValueError("需求初判缺少输出：%s" % key)
            step["outputs"] = {key: payload[key] for key in
                               ["产业方向（字典）", "空间需求（工位数区间）", "预算区间分档", "决策人角色"]}
        elif number == 3:
            covered = payload.get("covered_points", [])
            missing = [p for p in TOUR_POINTS if p not in covered]
            if missing:
                raise ValueError("参观讲解未覆盖点位：%s" % "、".join(missing))
            step["outputs"] = {"已讲解点位": list(covered)}
        elif number == 4:
            grade = payload.get("意向等级")
            if grade not in INTENT_GRADES:
                raise ValueError("意向等级必须是 A / B / C / D 之一")
            step["outputs"] = {"意向等级": grade, "下一步": payload.get("下一步")}
            self.visit_record["意向等级"] = grade
            self.visit_record["下一步"] = payload.get("下一步")
        elif number == 5:
            followed_at = payload.get("followed_at")
            if self.arrived_at and followed_at:
                arrived = datetime.fromisoformat(self.arrived_at)
                followed = datetime.fromisoformat(followed_at)
                if followed - arrived > FOLLOW_UP_WINDOW:
                    raise ValueError("跟进超出 24 小时窗口")
            step["outputs"] = {
                "跟进方式": payload.get("跟进方式"),
                "结果": payload.get("结果"),
                "是否预约方案报价": payload.get("是否预约方案报价"),
            }
        else:
            raise ValueError("未知步骤：%d" % number)

        step["state"] = "done"
        if all(s["state"] in ("done", "skipped") for s in self.steps.values()):
            self.status = "completed"
        return step

    def cancel(self, event_name: str) -> None:
        if event_name != self.template.get("cancel_on"):
            raise ValueError("未知取消事件：%s" % event_name)
        self.status = "cancelled"
        self.cancel_reason = event_name


def conversion_rate(visits: int, leads: int) -> float:
    """到访转线索率：到访后生成有效线索的参观数 / 实际到访的参观数。"""
    if visits <= 0:
        raise ValueError("到访数须大于 0")
    if leads < 0 or leads > visits:
        raise ValueError("线索数须在 0 到到访数之间")
    return leads / visits

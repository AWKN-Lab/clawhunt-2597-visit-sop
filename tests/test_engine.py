"""引擎测试：覆盖全部四条验收标准。

虚构数据：来访人均为虚构姓名与虚构企业，不含真实个人信息。
"""

from pathlib import Path

import pytest

from sop_engine import SopInstance, conversion_rate, load_template

TEMPLATE_PATH = Path(__file__).resolve().parents[1] / "sop" / "templates" / "visit.json"

VISIT_EVENT = {
    "visit_id": "VISIT-2026-1201-001",
    "scheduled_at": "2026-12-01T10:00:00",
    "purpose": "招商",
    "visitor": "张三（虚构）",
    "company": "虚构科技有限公司",
}


@pytest.fixture()
def template():
    return load_template(TEMPLATE_PATH)


def make_instance(template, **overrides):
    event = dict(VISIT_EVENT)
    event.update(overrides)
    return SopInstance(template, event)


def run_full_visit(instance):
    """招商目的的标准走法：五步全部完成。"""
    instance.complete_step(1, {"attended": True, "arrived_at": "2026-12-01T10:05:00", "visitor_count": 3})
    instance.complete_step(2, {
        "产业方向（字典）": "人工智能",
        "空间需求（工位数区间）": "20-50",
        "预算区间分档": "5-10 万/年",
        "决策人角色": "创始人",
    })
    instance.complete_step(3, {"covered_points": [
        "前台与品牌墙", "开放工位区", "独立办公室", "会议室", "路演厅", "休闲区",
    ]})
    instance.complete_step(4, {"意向等级": "B", "下一步": "发方案报价"})
    instance.complete_step(5, {
        "跟进方式": "电话", "结果": "已约方案沟通",
        "是否预约方案报价": True, "followed_at": "2026-12-02T09:00:00",
    })
    return instance


# --- AC 2：虚构的 visit.scheduled 事件生成实例，第①步派给前台 ---

def test_scheduled_event_creates_instance_with_step1_for_reception(template):
    inst = make_instance(template)
    assert inst.status == "active"
    assert inst.step_state(1) == "pending"
    assert template["steps"][0]["role"] == "前台"
    assert template["trigger"]["event"] == "visit.scheduled"


def test_step1_check_in_records_arrival(template):
    inst = make_instance(template)
    step = inst.complete_step(1, {"attended": True, "arrived_at": "2026-12-01T10:05:00", "visitor_count": 3})
    assert step["state"] == "done"
    assert step["outputs"]["实际到访时间"] == "2026-12-01T10:05:00"
    assert step["outputs"]["来访人数"] == 3


# --- AC 3：第①步选择未到访后实例被取消并通知招商顾问 ---

def test_no_show_cancels_instance_and_notifies_advisor(template):
    inst = make_instance(template)
    step = inst.complete_step(1, {"attended": False})
    assert inst.status == "cancelled"
    assert inst.cancel_reason == "未到访"
    assert step["outputs"] == {"未到访": True}
    assert {"to": "招商顾问", "message": "参观 VISIT-2026-1201-001 未到访，实例已取消"} in inst.notifications


def test_cancelled_instance_rejects_further_steps(template):
    inst = make_instance(template)
    inst.complete_step(1, {"attended": False})
    with pytest.raises(ValueError, match="已 cancelled"):
        inst.complete_step(2, {})


def test_cancel_event_cancels_instance(template):
    inst = make_instance(template)
    inst.cancel("visit.cancelled")
    assert inst.status == "cancelled"
    with pytest.raises(ValueError, match="未知取消事件"):
        inst.cancel("visit.rescheduled")


# --- AC 4：来访目的不是招商时②至⑤步全部自动跳过并记录原因 ---

def test_non_investment_purpose_skips_steps_2_to_5(template):
    inst = make_instance(template, purpose="参观学习")
    assert inst.step_state(1) == "pending"
    for number in (2, 3, 4, 5):
        assert inst.step_state(number) == "skipped"
        assert "来访目的不是招商" in inst.steps[number]["reason"]


def test_non_investment_visit_completes_after_step1(template):
    inst = make_instance(template, purpose="合作洽谈")
    inst.complete_step(1, {"attended": True, "arrived_at": "2026-12-01T10:05:00", "visitor_count": 2})
    assert inst.status == "completed"


def test_skipped_step_cannot_be_completed(template):
    inst = make_instance(template, purpose="参观学习")
    with pytest.raises(ValueError, match="已按条件自动跳过"):
        inst.complete_step(3, {"covered_points": []})


def test_investment_purpose_runs_steps_2_to_5(template):
    inst = make_instance(template)
    for number in (2, 3, 4, 5):
        assert inst.step_state(number) == "pending"
    run_full_visit(inst)
    assert inst.status == "completed"


# --- 其余步骤语义 ---

def test_step2_requires_all_four_outputs(template):
    inst = make_instance(template)
    inst.complete_step(1, {"attended": True, "arrived_at": "2026-12-01T10:05:00", "visitor_count": 3})
    with pytest.raises(ValueError, match="缺少输出"):
        inst.complete_step(2, {"产业方向（字典）": "人工智能"})


def test_step3_requires_all_six_tour_points(template):
    inst = make_instance(template)
    run_full_visit(inst)
    inst2 = make_instance(template)
    inst2.complete_step(1, {"attended": True, "arrived_at": "2026-12-01T10:05:00", "visitor_count": 1})
    inst2.complete_step(2, {
        "产业方向（字典）": "人工智能", "空间需求（工位数区间）": "20-50",
        "预算区间分档": "5-10 万/年", "决策人角色": "创始人",
    })
    with pytest.raises(ValueError, match="未覆盖点位"):
        inst2.complete_step(3, {"covered_points": ["前台与品牌墙", "开放工位区"]})


def test_step4_intent_written_to_visit_record(template):
    inst = make_instance(template)
    run_full_visit(inst)
    assert inst.visit_record["意向等级"] == "B"
    assert inst.visit_record["下一步"] == "发方案报价"


def test_step4_rejects_invalid_intent_grade(template):
    inst = make_instance(template)
    inst.complete_step(1, {"attended": True, "arrived_at": "2026-12-01T10:05:00", "visitor_count": 1})
    inst.complete_step(2, {
        "产业方向（字典）": "人工智能", "空间需求（工位数区间）": "20-50",
        "预算区间分档": "5-10 万/年", "决策人角色": "创始人",
    })
    inst.complete_step(3, {"covered_points": [
        "前台与品牌墙", "开放工位区", "独立办公室", "会议室", "路演厅", "休闲区",
    ]})
    with pytest.raises(ValueError, match="意向等级必须是"):
        inst.complete_step(4, {"意向等级": "E", "下一步": "放弃"})


def test_step5_follow_up_after_24h_rejected(template):
    inst = make_instance(template)
    inst.complete_step(1, {"attended": True, "arrived_at": "2026-12-01T10:05:00", "visitor_count": 1})
    inst.complete_step(2, {
        "产业方向（字典）": "人工智能", "空间需求（工位数区间）": "20-50",
        "预算区间分档": "5-10 万/年", "决策人角色": "创始人",
    })
    inst.complete_step(3, {"covered_points": [
        "前台与品牌墙", "开放工位区", "独立办公室", "会议室", "路演厅", "休闲区",
    ]})
    inst.complete_step(4, {"意向等级": "C", "下一步": "电话跟进"})
    with pytest.raises(ValueError, match="超出 24 小时窗口"):
        inst.complete_step(5, {
            "跟进方式": "电话", "结果": "未接通",
            "是否预约方案报价": False, "followed_at": "2026-12-03T10:05:00",
        })


def test_double_completion_rejected(template):
    inst = make_instance(template)
    inst.complete_step(1, {"attended": True, "arrived_at": "2026-12-01T10:05:00", "visitor_count": 1})
    with pytest.raises(ValueError, match="已完成"):
        inst.complete_step(1, {"attended": True, "arrived_at": "2026-12-01T10:06:00", "visitor_count": 1})


# --- 度量口径：到访转线索率 ---

def test_conversion_rate():
    assert conversion_rate(10, 4) == 0.4
    assert conversion_rate(5, 5) == 1.0


def test_conversion_rate_rejects_bad_inputs():
    with pytest.raises(ValueError):
        conversion_rate(0, 0)
    with pytest.raises(ValueError):
        conversion_rate(10, 11)

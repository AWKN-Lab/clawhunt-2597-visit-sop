"""模板 lint 测试：sop-lint 检查必须真能拦住坏模板。"""

import copy
import json
from pathlib import Path

import pytest

from sop_engine import lint_template, load_template

TEMPLATE_PATH = Path(__file__).resolve().parents[1] / "sop" / "templates" / "visit.json"


@pytest.fixture()
def template():
    return load_template(TEMPLATE_PATH)


def test_lint_passes_on_shipped_template(template):
    assert lint_template(template) == []


def test_lint_rejects_wrong_trigger_event(template):
    template["trigger"]["event"] = "visit.created"
    errors = lint_template(template)
    assert any("visit.scheduled" in e for e in errors)


def test_lint_rejects_wrong_binding_object(template):
    template["binding"]["object"] = "lead"
    errors = lint_template(template)
    assert any("visit" in e for e in errors)


def test_lint_rejects_missing_cancel_on(template):
    del template["cancel_on"]
    errors = lint_template(template)
    assert any("visit.cancelled" in e for e in errors)


def test_lint_rejects_step_missing_role(template):
    del template["steps"][1]["role"]
    errors = lint_template(template)
    assert any("第 2 步" in e and "责任岗位" in e for e in errors)


def test_lint_rejects_step_missing_due(template):
    del template["steps"][3]["due"]
    errors = lint_template(template)
    assert any("第 4 步" in e and "执行时限" in e for e in errors)


def test_lint_rejects_missing_skip_when(template):
    del template["steps"][2]["skip_when"]
    errors = lint_template(template)
    assert any("第 3 步" in e and "条件跳过" in e for e in errors)


def test_lint_rejects_step1_missing_check(template):
    template["steps"][0]["checks"] = ["核验预约"]
    errors = lint_template(template)
    assert any("发放访客码" in e for e in errors)


def test_lint_rejects_step1_missing_no_show_option(template):
    del template["steps"][0]["no_show"]
    errors = lint_template(template)
    assert any("未到访" in e for e in errors)


def test_lint_rejects_tour_missing_point(template):
    template["steps"][2]["checks"] = [c for c in template["steps"][2]["checks"] if c != "路演厅"]
    errors = lint_template(template)
    assert any("路演厅" in e for e in errors)


def test_lint_rejects_step5_without_24h(template):
    template["steps"][4]["due"] = "到访后 1 个工作日内"
    errors = lint_template(template)
    assert any("第⑤步" in e and "24 小时" in e for e in errors)


def test_lint_rejects_wrong_metric(template):
    template["metric"]["name"] = "到访人数"
    errors = lint_template(template)
    assert any("到访转线索率" in e for e in errors)


def test_template_file_is_valid_json():
    data = json.loads(TEMPLATE_PATH.read_text(encoding="utf-8"))
    assert data["template_id"] == "visit"
    assert len(data["steps"]) == 5


def test_template_matches_description_counts():
    data = json.loads(TEMPLATE_PATH.read_text(encoding="utf-8"))
    assert data["steps"][2]["checks"] == [
        "前台与品牌墙", "开放工位区", "独立办公室", "会议室", "路演厅", "休闲区",
    ]

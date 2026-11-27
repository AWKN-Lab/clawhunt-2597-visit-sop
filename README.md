# clawhunt-2597-visit-sop

ClawHunt #2597（S3-SOP-032）样品仓库：会员空间平台 · 首批 SOP 模板配置——
招商接待与参观。

> 样品说明：本仓是任务核心功能的最小可验证样品（纯 Python 实现），
> 证明 SOP 模板配置、sop-lint 检查、实例生成与条件跳过、
> 未到访取消并通知、意向记录与 24 小时跟进六件事都能按验收标准跑通。
> 正式交付按提案把接口桩换成 S3-SALES / 参观记录真实接口，
> 模板字段、步骤编号与跳过语义与本样品一致。
> 只用虚构测试数据，不出现客户名称与任何真实个人信息。

## 模板

`sop/templates/visit.json`：触发 event=`visit.scheduled`（预约参观由
S3-SALES 产生），绑定对象 `visit`，cancel_on=`visit.cancelled`。
五步：① 到访登记（前台，预约时间当时）② 需求初判（招商顾问，到访当天）
③ 标准动线参观讲解（招商顾问，到访当天，六个点位）
④ 记录意向（招商顾问，到访后 4 个工作小时）
⑤ 跟进（招商顾问，到访后 1 个工作日内，24 小时内跟进）。
来访目的不是招商时，②至⑤步按条件自动跳过。
度量口径：到访转线索率。

## 运行与测试

```bash
bash setup.sh   # pytest → sop-lint → 变异自证 → MANIFEST 核对，末尾打印 SELFTEST: PASS
```

也可手动跑：

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
PYTHONPATH=src .venv/bin/python -m pytest -q
PYTHONPATH=src .venv/bin/python -m sop_engine.lint sop/templates/visit.json
```

Python >= 3.11，只依赖 pytest。临时目录走家目录（`$HOME/.cache/clawhunt-tmp`），
不往 /tmp 写大文件。

## 结构

- `sop/templates/visit.json`：招商接待与参观模板配置。
- `src/sop_engine/engine.py`：实例生成、步骤执行、条件跳过、未到访取消、
  意向记录、24 小时跟进窗口、到访转线索率。
- `src/sop_engine/lint.py`：sop-lint 模板检查（通过打印 SOP-LINT: PASS）。
- `docs/visit-steps.md`：步骤说明文档。
- `docs/visit-talk-tracks.md`：讲解话术与检查项文本。
- `scripts/mutation_check.py`：变异自证（三处单点变异必须被对应测试抓住）。
- `scripts/make_manifest.py`：生成 MANIFEST.sha256。
- `evidence/`：原始运行日志。

## 验收标准对照

1. sop-lint 检查通过，导入后可以成功发布——`python3 -m sop_engine.lint
   sop/templates/visit.json` 打印 SOP-LINT: PASS；模板 JSON 可直接导入。
2. 集成测试：虚构的 visit.scheduled 事件生成实例，第①步派给前台——
   `tests/test_engine.py::test_scheduled_event_creates_instance_with_step1_for_reception`。
3. 第①步选择未到访后实例被取消并通知招商顾问（测试）——
   `tests/test_engine.py::test_no_show_cancels_instance_and_notifies_advisor`。
4. 来访目的不是招商时②至⑤步全部自动跳过并记录原因（测试）——
   `tests/test_engine.py::test_non_investment_purpose_skips_steps_2_to_5`。

## 已知限制

- 样品是纯 Python 内存实现，不是正式交付的 FastAPI + PostgreSQL 16 服务；
  参观记录写入与 S3-SALES 事件接入目前为接口桩，正式交付接真实接口。
- MANIFEST.sha256 不含 MANIFEST 自身与自测输出日志
  evidence/selftest-setup-sh-20261127.log（后者是自测的输出文件，
  写入即改变自身哈希，无法列入清单自证）。

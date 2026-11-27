#!/usr/bin/env python3
"""变异自证：证明关键测试真能抓住回归。

- A 相：原样全量 pytest，全过。
- B 相 M1：复制一份仓，把第①步「未到访」判定翻转（只改这一处），
  跑 tests/test_engine.py::test_no_show_cancels_instance_and_notifies_advisor，
  该测试必须变红。
- B 相 M2：复制一份仓，把②至⑤步条件跳过翻转（只改这一处），
  跑 tests/test_engine.py::test_non_investment_purpose_skips_steps_2_to_5，
  该测试必须变红。
- B 相 M3：复制一份仓，把 lint 对 skip_when 的检查关掉（只改这一处），
  跑 tests/test_lint.py::test_lint_rejects_missing_skip_when，
  该测试必须变红。
- C 相：原样全量 pytest 再跑一遍，全过；并核对 engine.py 与 lint.py
  SHA256 变异前后一致（变异只动复制件，不动本仓）。

变异实验只在临时目录里做，不改本仓任何文件。
临时目录与 venv 均走家目录，不用 /tmp。
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "src" / "sop_engine" / "engine.py"
LINT = ROOT / "src" / "sop_engine" / "lint.py"

MUTATIONS = [
    (
        "M1-no-show-flip",
        ENGINE,
        '            if not payload.get("attended", True):',
        '            if payload.get("attended", True):  # MUTATED',
        "tests/test_engine.py::test_no_show_cancels_instance_and_notifies_advisor",
    ),
    (
        "M2-skip-flip",
        ENGINE,
        '            if step["number"] >= 2 and self.purpose != "招商":',
        '            if step["number"] >= 2 and self.purpose == "招商":  # MUTATED',
        "tests/test_engine.py::test_non_investment_purpose_skips_steps_2_to_5",
    ),
    (
        "M3-lint-skip-disabled",
        LINT,
        '        if "skip_when" not in step:',
        '        if False:  # MUTATED: 不再检查 skip_when',
        "tests/test_lint.py::test_lint_rejects_missing_skip_when",
    ),
]

TMP_BASE = Path(os.environ.get("CLAWHUNT_TMPDIR", Path.home() / ".cache" / "clawhunt-tmp"))
TMP_BASE.mkdir(parents=True, exist_ok=True)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pick_py() -> str:
    for cand in (ROOT / ".venv" / "bin" / "python", Path(sys.executable)):
        try:
            proc = subprocess.run(
                [str(cand), "-c", "import pytest"],
                capture_output=True, timeout=30,
            )
            if proc.returncode == 0:
                return str(cand)
        except (OSError, subprocess.SubprocessError):
            continue
    return sys.executable


def run(cmd, cwd):
    env = dict(os.environ)
    env["PYTHONPATH"] = str(Path(cwd) / "src") + os.pathsep + env.get("PYTHONPATH", "")
    return subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, env=env)


def main() -> int:
    test_py = pick_py()
    before_engine = sha256(ENGINE)
    before_lint = sha256(LINT)
    print("engine.py SHA256 before: %s" % before_engine)
    print("lint.py SHA256 before:   %s" % before_lint)

    print("=== A 相：原样全量 pytest ===")
    proc = run([test_py, "-m", "pytest", "-q"], ROOT)
    print(proc.stdout[-2000:])
    print(proc.stderr[-1000:])
    if proc.returncode != 0:
        print("A 相失败：原样测试未全过，变异自证拒绝继续")
        return 1

    for name, target_file, anchor, replacement, test_id in MUTATIONS:
        print("=== B 相 %s：%s 必须变红 ===" % (name, test_id))
        tmp = Path(tempfile.mkdtemp(prefix="mutation-2597-", dir=str(TMP_BASE)))
        try:
            shutil.copytree(
                ROOT, tmp / "repo",
                ignore=shutil.ignore_patterns(".venv", "__pycache__", ".pytest_cache", ".git", "evidence"),
            )
            target = tmp / "repo" / target_file.relative_to(ROOT)
            text = target.read_text(encoding="utf-8")
            assert text.count(anchor) == 1, "%s 锚点出现 %d 次（应为 1）" % (name, text.count(anchor))
            target.write_text(text.replace(anchor, replacement), encoding="utf-8")
            proc = run([test_py, "-m", "pytest", "-q", test_id], tmp / "repo")
            tail = (proc.stdout + proc.stderr)[-1500:]
            print(tail)
            if proc.returncode == 0:
                print("%s 未变红：测试没能抓住该回归，MUTATION CHECK: FAIL" % name)
                return 1
            print("%s 已变红（exit %d），测试抓住了回归" % (name, proc.returncode))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    print("=== C 相：原样全量 pytest 再跑一遍 ===")
    proc = run([test_py, "-m", "pytest", "-q"], ROOT)
    print(proc.stdout[-2000:])
    if proc.returncode != 0:
        print("C 相失败")
        return 1
    after_engine = sha256(ENGINE)
    after_lint = sha256(LINT)
    print("engine.py SHA256 after:  %s" % after_engine)
    print("lint.py SHA256 after:    %s" % after_lint)
    if after_engine != before_engine or after_lint != before_lint:
        print("本仓源码在变异中被改动，MUTATION CHECK: FAIL")
        return 1
    print("MUTATION CHECK: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

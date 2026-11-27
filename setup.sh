#!/usr/bin/env bash
# 一键复跑：pytest → sop-lint → 变异自证 → MANIFEST 核对
# 临时目录走家目录（/tmp 只有约 400M，不往里堆 venv）。
set -euo pipefail
cd "$(dirname "$0")"

export CLAWHUNT_TMPDIR="${CLAWHUNT_TMPDIR:-$HOME/.cache/clawhunt-tmp}"
export TMPDIR="$CLAWHUNT_TMPDIR"
mkdir -p "$CLAWHUNT_TMPDIR"

exists() { command -v "$1" >/dev/null 2>&1; }

pick_py() {
  for c in python3.12 python3.11 python3 python; do
    if exists "$c"; then
      if "$c" -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" 2>/dev/null; then
        echo "$c"
        return 0
      fi
    fi
  done
  return 1
}

pick_test_py() {
  for c in .venv/bin/python python3.12 python3.11 python3 python; do
    if exists "$c"; then
      if "$c" -c "import pytest" 2>/dev/null; then
        echo "$c"
        return 0
      fi
    fi
  done
  return 1
}

PY="$(pick_py)" || { echo "ERROR: 未找到 Python >= 3.11 的解释器" >&2; exit 1; }
echo "PY=$PY ($("$PY" --version 2>&1))"

TEST_PY="$(pick_test_py)" || {
  echo "未找到能 import pytest 的解释器，尝试建本地 venv 并安装依赖..."
  "$PY" -m venv .venv || { echo "ERROR: 创建 venv 失败；不要跳过自测。" >&2; exit 1; }
  ./.venv/bin/pip install -r requirements.txt || { echo "ERROR: 安装依赖失败；不要跳过自测。" >&2; exit 1; }
  TEST_PY="$(pick_test_py)" || {
    echo "ERROR: 安装后仍未找到能 import pytest 的解释器；不要跳过自测。" >&2
    exit 1
  }
}
echo "TEST_PY=$TEST_PY ($("$TEST_PY" -c "import pytest; print('pytest', pytest.__version__)" 2>&1))"

echo "=== 1/4 自测 pytest ==="
PYTHONPATH="src${PYTHONPATH:+:$PYTHONPATH}" "$TEST_PY" -m pytest -q || { echo "ERROR: pytest 未通过" >&2; exit 1; }

echo "=== 2/4 sop-lint ==="
PYTHONPATH="src${PYTHONPATH:+:$PYTHONPATH}" "$TEST_PY" -m sop_engine.lint sop/templates/visit.json || { echo "ERROR: sop-lint 未通过" >&2; exit 1; }

echo "=== 3/4 变异自证 ==="
"$TEST_PY" scripts/mutation_check.py || { echo "ERROR: 变异自证未通过" >&2; exit 1; }

echo "=== 4/4 核对 MANIFEST ==="
sha256sum -c MANIFEST.sha256 || { echo "ERROR: MANIFEST 核对失败" >&2; exit 1; }

echo "SELFTEST: PASS"
exit 0

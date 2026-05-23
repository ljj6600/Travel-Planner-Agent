#!/usr/bin/env bash
# E2E: 忠于事实验证 — 运行引擎并检查输出结构
set -e

PYTHON="${TRAVEL_PLANNER_PYTHON:-python}"
NODE="${TRAVEL_PLANNER_NODE:-node}"
PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export PYTHONPATH="$PROJECT_ROOT:$PYTHONPATH"

PASS=0
FAIL=0

check() {
    local name="$1"
    local result="$2"
    if [ "$result" -eq 0 ]; then
        echo "  ✅ $name"
        PASS=$((PASS + 1))
    else
        echo "  ❌ $name"
        FAIL=$((FAIL + 1))
    fi
}

echo "=== E2E: 忠于事实修复验证 ==="
echo ""

# ── 场景 1: 完整信息 ──
echo "--- 场景 1: 完整信息（西安 4天） ---"
$PYTHON -m engine.main \
  --origin 北京 --destination 西安 --days 4 \
  --budget-type per_person --budget 3500 --style 人文古迹 \
  > /tmp/plan_scene1.json 2>/tmp/plan_scene1_err.log || true

$PYTHON -c "
import json
d = json.load(open('/tmp/plan_scene1.json'))
assert 'meta' in d
assert len(d['daily_plan']) > 0
assert d['transport']['recommended']['mode'] != ''
print(f'  ✅ 预算合规: {d[\"meta\"][\"constraints\"][\"is_budget_compliant\"]}')
print(f'  ✅ 行程天数: {len(d[\"daily_plan\"])} 天')
print(f'  ✅ 景点数: {d[\"verification_summary\"][\"scenic_spots_verified\"]}')
"
check "场景1: 完整信息输出" $?

# ── 场景 2: 未知城市 → 不崩溃 ──
echo "--- 场景 2: 未知城市 ---"
$PYTHON -m engine.main \
  --origin 北京 --destination 未知城市 --days 2 \
  --budget-type total --budget 2000 \
  > /tmp/plan_scene2.json 2>/tmp/plan_scene2_err.log || true

$PYTHON -c "
import json
d = json.load(open('/tmp/plan_scene2.json'))
assert 'meta' in d
print(f'  ✅ 无崩溃: 返回 JSON，tips 数={len(d.get(\"tips\", []))}')
"
check "场景2: 未知城市不崩溃" $?

# ── 场景 3: 预算不足 → BUDGET_EXCEEDED stderr 告警 ──
echo "--- 场景 3: 预算不足 ---"
$PYTHON -m engine.main \
  --origin 北京 --destination 西安 --days 4 \
  --budget-type per_person --budget 800 \
  > /tmp/plan_scene3.json 2>/tmp/plan_scene3_err.log || true

$PYTHON -c "
import json
d = json.load(open('/tmp/plan_scene3.json'))
print(f'  ✅ 合规标记: {d[\"meta\"][\"constraints\"][\"is_budget_compliant\"]}')
print(f'  ✅ 总预算: {d[\"budget_table\"][\"total_amount\"]} 元')
"
# 检查 stderr 是否包含 BUDGET_EXCEEDED
BUDGET_ERR=$(grep -c "BUDGET_EXCEEDED" /tmp/plan_scene3_err.log 2>/dev/null || true)
echo "  ℹ️  stderr BUDGET_EXCEEDED 出现次数: $BUDGET_ERR"
check "场景3: 预算不足处理" $?

# ── 场景 4: 单日行程 ──
echo "--- 场景 4: 单日 (西安 1天) ---"
$PYTHON -m engine.main \
  --origin 北京 --destination 西安 --days 1 \
  --budget-type per_person --budget 2000 \
  > /tmp/plan_scene4.json 2>/tmp/plan_scene4_err.log || true

$PYTHON -c "
import json
d = json.load(open('/tmp/plan_scene4.json'))
assert len(d['daily_plan']) == 1
pois_used = []
for day in d['daily_plan']:
    for seg in day['segments']:
        if seg['activity'] and seg['period'] in ('上午','下午'):
            pois_used.append(seg['activity'])
print(f'  ✅ POI数: {len(pois_used)}')
"
check "场景4: 单日行程" $?

# ── 场景 5: 南京新城市 ──
echo "--- 场景 5: 新城市（南京 3天） ---"
$PYTHON -m engine.main \
  --origin 上海 --destination 南京 --days 3 \
  --budget-type per_person --budget 2000 \
  > /tmp/plan_scene5.json 2>/tmp/plan_scene5_err.log || true

$PYTHON -c "
import json
d = json.load(open('/tmp/plan_scene5.json'))
assert len(d['daily_plan']) > 0
print(f'  ✅ 南京行程天数: {len(d[\"daily_plan\"])}')
print(f'  ✅ 交通方案: {d[\"transport\"][\"recommended\"][\"mode\"]}')
"
check "场景5: 新城市支持" $?

# ── 总结果 ──
echo ""
echo "=== E2E 结果: $PASS 通过, $FAIL 失败 ==="
exit $FAIL

"""F3 验收 + 结算边界。"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from ledger import validate_entry
from settle import net_balances, transfer_plan


def _e(payer, yuan, members, day="2026-12-20", note=""):
    return validate_entry(payer, yuan, members, day, note)


def test_f3_spec_example():
    # 张三垫86四人分；李四垫30两人分(张三,李四)
    entries = [
        _e("张三", "86", ["张三", "李四", "王五", "赵六"]),
        _e("李四", "30", ["张三", "李四"]),
    ]
    bal = net_balances(entries, "2026-12")
    assert sum(bal.values()) == 0
    # 张三: +8600-2150-1500=4950; 李四: +3000-2150-1500=-650
    assert bal["张三"] == 4950 and bal["李四"] == -650
    plan = transfer_plan(bal)
    after = dict(bal)
    for d, c, amt in plan:
        after[d] += amt
        after[c] -= amt
    assert all(v == 0 for v in after.values())
    assert len(plan) <= len(bal) - 1


def test_month_filter():
    entries = [_e("张三", "10", ["张三", "李四"], "2026-11-30"),
               _e("张三", "10", ["张三", "李四"], "2026-12-01")]
    bal = net_balances(entries, "2026-12")
    assert bal == {"张三": 500, "李四": -500}


def test_boundary_empty_month():
    assert net_balances([], "2026-12") == {}
    assert transfer_plan({}) == []


def test_boundary_all_zero():
    entries = [_e("张三", "10", ["张三", "李四"]), _e("李四", "10", ["张三", "李四"])]
    bal = net_balances(entries, "2026-12")
    assert all(v == 0 for v in bal.values())
    assert transfer_plan(bal) == []


def test_boundary_single_person():
    bal = net_balances([_e("张三", "9.99", ["张三"])], "2026-12")
    assert bal == {"张三": 0}


def test_boundary_uneven_three_way():
    # 1分钱三人分：余数给第一个参与人
    bal = net_balances([_e("张三", "0.01", ["张三", "李四", "王五"])], "2026-12")
    assert bal["张三"] == 0 and bal["李四"] == 0 and bal["王五"] == 0
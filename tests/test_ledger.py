"""F1/F5 验收 + 边界用例。"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pytest
from ledger import Ledger, ValidationError, split_cents, to_cents, validate_entry


def test_f1_add_and_persist(tmp_path):
    led = Ledger(str(tmp_path / "ledger.json"))
    e = led.add("张三", "86", ["张三", "李四", "王五", "赵六"], "2026-12-20", "外卖")
    assert e["cents"] == 8600
    assert e["id"] == 1
    rows = led.load()
    assert len(rows) == 1 and rows[0]["payer"] == "张三"
    shares = split_cents(e["cents"], e["members"])
    assert sum(shares.values()) == e["cents"]  # 份额之和等于总额


def test_split_remainder_order():
    # 86 元 4 人：21.50 整除；85 元 4 人：21.25；0.01 元 3 人：余数逐人+1分
    assert split_cents(8600, ["a", "b", "c", "d"]) == {"a": 2150, "b": 2150, "c": 2150, "d": 2150}
    assert split_cents(1, ["a", "b", "c"]) == {"a": 1, "b": 0, "c": 0}
    assert split_cents(10, ["a", "b", "c"]) == {"a": 4, "b": 3, "c": 3}


# ---- 边界用例（刁钻情况）----

def test_boundary_amount_sub_cent_rejected():
    with pytest.raises(ValidationError):
        to_cents("0.001")


def test_boundary_zero_and_negative():
    with pytest.raises(ValidationError):
        to_cents("0")
    with pytest.raises(ValidationError):
        to_cents("-5")


def test_boundary_payer_not_in_members():
    with pytest.raises(ValidationError):
        validate_entry("张三", "10", ["李四", "王五"], "2026-12-20")


def test_boundary_duplicate_members():
    with pytest.raises(ValidationError):
        validate_entry("张三", "10", ["张三", "张三"], "2026-12-20")


def test_boundary_invalid_date():
    with pytest.raises(ValidationError):
        validate_entry("张三", "10", ["张三"], "2026-02-30")
    with pytest.raises(ValidationError):
        validate_entry("张三", "10", ["张三"], "2026/12/20")


def test_boundary_amount_cap_and_non_number():
    with pytest.raises(ValidationError):
        to_cents("100000.01")
    with pytest.raises(ValidationError):
        to_cents("八十六")
    with pytest.raises(ValidationError):
        to_cents(float("nan"))


def test_boundary_empty_members_and_payer():
    with pytest.raises(ValidationError):
        validate_entry("张三", "10", [], "2026-12-20")
    with pytest.raises(ValidationError):
        validate_entry("  ", "10", ["张三"], "2026-12-20")
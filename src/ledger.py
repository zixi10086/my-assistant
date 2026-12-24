"""账本核心：金额用整数分计算，均摊余数按参与人顺序逐人 +1 分。

业务逻辑不依赖任何 AI 调用；AI 抽取结果必须走同一套 validate_entry。
"""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, asdict
from datetime import date
from decimal import Decimal, InvalidOperation

MAX_CENTS = 100_000 * 100  # 单笔上限 10 万元
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class ValidationError(ValueError):
    """输入或模型输出不合法，拒绝入账。"""


def to_cents(amount) -> int:
    """把元（字符串/数字）转成整数分；拒绝负数、零、非数、超上限。"""
    try:
        d = Decimal(str(amount))
    except (InvalidOperation, ValueError):
        raise ValidationError(f"金额不是合法数字: {amount!r}")
    if not d.is_finite():
        raise ValidationError(f"金额不是有限数: {amount!r}")
    if d <= 0:
        raise ValidationError("金额必须大于 0")
    if d > MAX_CENTS / 100:
        raise ValidationError("金额超过单笔上限 100000 元")
    cents = d * 100
    if cents != cents.to_integral_value():
        raise ValidationError("金额最多精确到分")
    return int(cents)


def split_cents(total: int, members: list[str]) -> dict[str, int]:
    """均摊：整除后余数按参与人顺序逐人 +1 分，份额之和恒等于总额。"""
    n = len(members)
    base, rem = divmod(total, n)
    return {m: base + (1 if i < rem else 0) for i, m in enumerate(members)}


def validate_entry(payer: str, amount, members, day: str, note: str = "") -> dict:
    """校验一条账目（手动输入与模型输出共用），返回规范化 dict（金额为分）。"""
    if not isinstance(payer, str) or not payer.strip():
        raise ValidationError("付款人不能为空")
    payer = payer.strip()
    if not isinstance(members, (list, tuple)) or len(members) == 0:
        raise ValidationError("参与人列表不能为空")
    cleaned = []
    for m in members:
        if not isinstance(m, str) or not m.strip():
            raise ValidationError("参与人姓名不能为空")
        m = m.strip()
        if m in cleaned:
            raise ValidationError(f"参与人重复: {m}")
        cleaned.append(m)
    if payer not in cleaned:
        raise ValidationError("参与人必须包含付款人本人")
    if not isinstance(day, str) or not DATE_RE.match(day):
        raise ValidationError(f"日期格式应为 YYYY-MM-DD: {day!r}")
    try:
        date.fromisoformat(day)
    except ValueError:
        raise ValidationError(f"日期不存在: {day}")
    if not isinstance(note, str):
        raise ValidationError("备注必须是字符串")
    if len(note) > 200:
        raise ValidationError("备注过长（上限 200 字）")
    cents = to_cents(amount)
    return {
        "date": day,
        "payer": payer,
        "cents": cents,
        "members": cleaned,
        "note": note.strip(),
    }


@dataclass
class Ledger:
    path: str

    def load(self) -> list[dict]:
        if not os.path.exists(self.path):
            return []
        with open(self.path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, list):
            raise ValidationError("账本文件格式损坏")
        return data

    def append(self, entry: dict) -> dict:
        entries = self.load()
        entry = dict(entry)
        entry["id"] = len(entries) + 1
        entries.append(entry)
        os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(entries, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.path)
        return entry

    def add(self, payer: str, amount, members, day: str, note: str = "") -> dict:
        return self.append(validate_entry(payer, amount, members, day, note))
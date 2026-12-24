"""月度结算：净额 = 垫付 - 应摊；贪心匹配最大债权人与最大债务人生成转账方案。

贪心不保证理论最优笔数，但每笔至少清零一人，笔数 <= 人数-1，宿舍规模足够。
"""
from __future__ import annotations

from ledger import split_cents


def net_balances(entries: list[dict], month: str) -> dict[str, int]:
    """month 形如 2026-12；返回每人净额（分），正=应收，负=应付。"""
    bal: dict[str, int] = {}
    for e in entries:
        if not e["date"].startswith(month + "-"):
            continue
        bal[e["payer"]] = bal.get(e["payer"], 0) + e["cents"]
        for m, share in split_cents(e["cents"], e["members"]).items():
            bal[m] = bal.get(m, 0) - share
    return {k: v for k, v in sorted(bal.items()) if True}


def transfer_plan(balances: dict[str, int]) -> list[tuple[str, str, int]]:
    """返回 [(付款人, 收款人, 分)]；执行后所有人净额归零。"""
    creditors = sorted([(m, v) for m, v in balances.items() if v > 0], key=lambda x: -x[1])
    debtors = sorted([(m, -v) for m, v in balances.items() if v < 0], key=lambda x: -x[1])
    plan = []
    i = j = 0
    while i < len(debtors) and j < len(creditors):
        d, owe = debtors[i]
        c, recv = creditors[j]
        pay = min(owe, recv)
        plan.append((d, c, pay))
        debtors[i] = (d, owe - pay)
        creditors[j] = (c, recv - pay)
        if debtors[i][1] == 0:
            i += 1
        if creditors[j][1] == 0:
            j += 1
    return plan
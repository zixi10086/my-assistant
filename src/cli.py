"""命令行入口：python src/cli.py add|list|settle

无模型/未配置密钥时，add --text 提示改用手动模式，其余功能照常。
"""
from __future__ import annotations

import argparse
import os
import sys
from datetime import date, timedelta

from ledger import Ledger, ValidationError, validate_entry, split_cents
from settle import net_balances, transfer_plan


def load_dotenv(path: str = ".env") -> None:
    """极简 .env 读取（仅标准库）；已存在的环境变量优先。"""
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


def yuan(cents: int) -> str:
    return f"{cents / 100:.2f}"


def cmd_add(args, ledger: Ledger) -> int:
    if args.text:
        from ai_client import AIClient, AIUnavailable
        try:
            client = AIClient.from_env()
            raw = client.extract(args.text, today=date.today().isoformat())
        except AIUnavailable as e:
            print(f"[提示] {e}\n请改用手动模式：add --payer 张三 --amount 86 --members 张三,李四,王五,赵六 --note 外卖")
            return 2
        # 模型输出是不可信输入：与手动输入走同一套校验
        try:
            entry = validate_entry(
                raw.get("payer"), raw.get("amount"), raw.get("members"),
                raw.get("date"), raw.get("note", ""),
            )
        except ValidationError as e:
            print(f"[拒绝] 模型输出未通过校验：{e}\n原始输出：{raw}\n请核对后手动入账。")
            return 3
        print(f"[AI 抽取] {raw}")
    else:
        if not (args.payer and args.amount and args.members):
            print("手动模式需要 --payer --amount --members")
            return 1
        day = args.date or date.today().isoformat()
        try:
            entry = validate_entry(args.payer, args.amount,
                                   [m.strip() for m in args.members.split(",")],
                                   day, args.note or "")
        except ValidationError as e:
            print(f"[拒绝] {e}")
            return 1
    saved = ledger.append(entry)
    shares = split_cents(saved["cents"], saved["members"])
    print(f"已入账 #{saved['id']}：{saved['date']} {saved['payer']} 垫付 {yuan(saved['cents'])} 元"
          f"（{len(saved['members'])} 人分摊：{', '.join(f'{m} {yuan(v)}' for m, v in shares.items())}）")
    return 0


def cmd_list(args, ledger: Ledger) -> int:
    rows = ledger.load()
    if not rows:
        print("账本为空")
        return 0
    for e in rows:
        print(f"#{e['id']} {e['date']} {e['payer']} {yuan(e['cents'])}元 "
              f"参与:{'/'.join(e['members'])} {e.get('note', '')}")
    return 0


def cmd_settle(args, ledger: Ledger) -> int:
    month = args.month or date.today().strftime("%Y-%m")
    bal = net_balances(ledger.load(), month)
    if not bal:
        print(f"{month} 无记录")
        return 0
    print(f"== {month} 净额（正=应收，负=应付）==")
    for m, v in bal.items():
        print(f"  {m}: {'+' if v > 0 else ''}{yuan(v)}")
    plan = transfer_plan(bal)
    if not plan:
        print("已两清，无需转账")
        return 0
    print(f"== 转账方案（{len(plan)} 笔）==")
    for d, c, amt in plan:
        print(f"  {d} → {c}: {yuan(amt)} 元")
    return 0


def main(argv=None) -> int:
    load_dotenv()
    p = argparse.ArgumentParser(prog="assistant", description="宿舍记账 / AA 分账助手")
    sub = p.add_subparsers(dest="cmd", required=True)

    pa = sub.add_parser("add", help="记一笔")
    pa.add_argument("--text", help="自然语言（需配置模型），如：昨天我垫了86块外卖四个人分")
    pa.add_argument("--payer"); pa.add_argument("--amount"); pa.add_argument("--members")
    pa.add_argument("--date"); pa.add_argument("--note")

    sub.add_parser("list", help="账单列表")

    ps = sub.add_parser("settle", help="月度结算")
    ps.add_argument("--month", help="YYYY-MM，默认本月")

    args = p.parse_args(argv)
    ledger = Ledger(os.environ.get("ASSISTANT_DATA", "data/ledger.json"))
    return {"add": cmd_add, "list": cmd_list, "settle": cmd_settle}[args.cmd](args, ledger)


if __name__ == "__main__":
    sys.exit(main())
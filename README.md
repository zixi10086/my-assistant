# 宿舍记账 / AA 分账助手

一句话或一条命令记下宿舍公共开销，月底自动算出**转账笔数最少**的结算方案。AI 是增强不是依赖：不配模型，手动记账、列表、结算全部照常。

## 5 分钟跑起来

```bash
# 1. 环境：Python 3.10+，仅测试需要 pytest
python -m pip install pytest

# 2. 手动记一笔（无需任何配置）
python src/cli.py add --payer 张三 --amount 86 --members 张三,李四,王五,赵六 --note 外卖 --date 2026-12-20
python src/cli.py add --payer 李四 --amount 30 --members 张三,李四 --note 打印 --date 2026-12-21

# 3. 看账单 / 月度结算
python src/cli.py list
python src/cli.py settle --month 2026-12
# 输出：张三 +49.50，李四 -6.50，王五 -21.50，赵六 -21.50
# 方案：王五→张三 21.50；赵六→张三 21.50；李四→张三 6.50

# 4. 跑测试（28 例，含假模型，不联网）
python -m pytest tests -q
```

## 配置模型（可选，启用一句话记账）

```bash
# 复制模板并填入密钥；.env 已被 .gitignore 排除
copy .env.example .env   # Linux: cp
# 编辑 .env：ASSISTANT_API_KEY / ASSISTANT_API_BASE / ASSISTANT_MODEL
# 兼容任何 OpenAI 格式接口（默认模板为 DashScope compatible-mode + qwen-plus）

python src/cli.py add --text "昨天我垫了86块外卖四个人分"
```

模型输出必须经过与手动输入**同一套校验**（金额为正且不超 10 万元、参与人含付款人、日期合法等），不合格拒绝入账并打印原因。未配置/网络失败时提示改用手动模式，退出码 2。

## 结构

```
src/ledger.py     业务核心：整数分计算、均摊、统一校验（不依赖 AI）
src/settle.py     结算：净额 + 贪心转账方案
src/ai_client.py  AI 抽取：可注入假模型；密钥仅环境变量
src/cli.py        命令行入口
tests/            28 例：验收 F1–F5 + 边界 + 假模型 + CLI 集成
docs/spec.md      一页规格（问题/验收标准/约束/不做什么）
docs/ai-log.md    AI 协作日志
docs/security-review.md  安全自查 8 问
```

## 设计取舍

- **金额用整数分**：浮点算钱迟早出错；Decimal 只在入口转换一次。
- **均摊余数按参与人顺序 +1 分**：保证份额之和恒等于总额，规则可预期。
- **贪心结算**：每笔至少清零一人，笔数 ≤ 人数−1；不追求理论最优（NP 难），宿舍 4–8 人规模足够。
- **AI 与业务分离**：`ai_client` 只取回 JSON，校验在 `ledger.validate_entry`，模型换牌子不动业务；测试注入假模型即可全绿，不花钱不联网。
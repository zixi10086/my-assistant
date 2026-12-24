# 安全自查（审查清单 8 问）

| # | 问题 | 答案 |
|---|------|------|
| 1 | 密钥在哪？会不会进仓库？ | 仅环境变量/`.env`；`.gitignore` 排除 `.env` 与 `data/`；代码与日志不打印密钥（`_api_key` 私有，异常信息不含请求头） |
| 2 | 模型输出是否被当作可信输入？ | 否。`parse_model_json` 只 json.loads；`validate_entry` 校验字段/类型/范围，失败拒绝入账，账本无脏数据（有测试断言） |
| 3 | 模型输出会不会被执行？ | 不会。无 eval/exec/subprocess 路径；注入文本只作为字符串存储（test_f5_injection_text_not_executed） |
| 4 | 输入边界？ | 金额>0、≤10万元、精确到分；日期 ISO 校验且必须真实存在；参与人非空、去重、含付款人；备注≤200字；自然语言输入≤500字 |
| 5 | 金额计算会不会有浮点误差？ | 不会。内部整数分；Decimal 仅入口转换；均摊余数显式分配，sum 恒等于总额（有测试） |
| 6 | 数据文件写入会不会损坏？ | 先写 .tmp 再 os.replace 原子替换；损坏账本 load 时抛 ValidationError 而非静默吞掉 |
| 7 | 依赖是否真实最小？ | 运行时零第三方依赖（纯标准库）；pytest 仅测试用；无前端框架 |
| 8 | 网络失败/超时会怎样？ | urlopen 超时 20s；URLError/Timeout/JSON 解析失败统一转 AIUnavailable，回退手动模式，核心功能不受影响 |

自查方式：逐条对照代码 + `python -m pytest tests -q`（28 passed）+ 真实 CLI 运行（含无密钥回退路径）。
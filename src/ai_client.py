"""AI 客户端：把一句话抽取为账目 JSON。可注入替换（测试用假模型）。

- 密钥只从环境变量读取，绝不落盘、绝不打印
- 模型输出视为不可信输入：本模块只负责取回 JSON，校验在 ledger.validate_entry
- 无密钥/网络失败/超时 → AIUnavailable，调用方回退手动模式
"""
from __future__ import annotations

import json
import os
import re
import urllib.request
import urllib.error

SYSTEM_PROMPT = """你是记账信息抽取器。把用户的一句话抽取为 JSON 对象，字段：
payer(付款人姓名), amount(金额，单位元的数字), members(参与分摊的所有人姓名数组，必须含付款人),
date(YYYY-MM-DD), note(简短备注)。
"我"指付款人本人，姓名未知时用"我"。相对日期按 today 换算。
只输出 JSON 对象，不要输出其他文字。信息不足的字段置 null。"""


class AIUnavailable(RuntimeError):
    """模型不可用（未配置、网络失败、响应非 JSON 等），应回退手动模式。"""


class AIClient:
    def __init__(self, api_base: str, api_key: str, model: str, timeout: float = 20.0):
        self.api_base = api_base.rstrip("/")
        self._api_key = api_key
        self.model = model
        self.timeout = timeout

    @classmethod
    def from_env(cls) -> "AIClient":
        key = os.environ.get("ASSISTANT_API_KEY", "")
        base = os.environ.get("ASSISTANT_API_BASE", "")
        model = os.environ.get("ASSISTANT_MODEL", "")
        if not key or not base or key.startswith("sk-在这里"):
            raise AIUnavailable("未配置模型（ASSISTANT_API_KEY / ASSISTANT_API_BASE），AI 记账不可用。")
        return cls(base, key, model or "qwen-plus")

    def _chat(self, user_text: str, today: str) -> str:
        body = json.dumps({
            "model": self.model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT + f"\ntoday={today}"},
                {"role": "user", "content": user_text},
            ],
            "temperature": 0,
        }).encode("utf-8")
        req = urllib.request.Request(
            self.api_base + "/chat/completions",
            data=body,
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + self._api_key,
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            raise AIUnavailable(f"模型请求失败：{type(e).__name__}，请检查网络或改用手动模式。")
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise AIUnavailable("模型响应结构异常。")

    def extract(self, text: str, today: str) -> dict:
        """返回模型抽取的原始 dict（未校验）。校验交给 ledger.validate_entry。"""
        if not isinstance(text, str) or not text.strip():
            raise AIUnavailable("输入为空。")
        if len(text) > 500:
            raise AIUnavailable("输入过长（上限 500 字），请精简后重试。")
        content = self._chat(text, today)
        return parse_model_json(content)


def parse_model_json(content: str) -> dict:
    """从模型回复中取 JSON 对象；容忍代码围栏，拒绝非对象/多对象拼接。"""
    if not isinstance(content, str):
        raise AIUnavailable("模型输出类型异常。")
    s = content.strip()
    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", s, flags=re.S).strip()
    try:
        obj = json.loads(s)
    except json.JSONDecodeError:
        raise AIUnavailable("模型输出不是合法 JSON，拒绝入账。")
    if not isinstance(obj, dict):
        raise AIUnavailable("模型输出不是 JSON 对象，拒绝入账。")
    return obj
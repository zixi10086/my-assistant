"""CLI 集成：无模型回退、手动全流程（不联网）。"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import cli


def test_no_model_text_add_falls_back(monkeypatch, tmp_path, capsys):
    monkeypatch.delenv("ASSISTANT_API_KEY", raising=False)
    monkeypatch.delenv("ASSISTANT_API_BASE", raising=False)
    monkeypatch.setenv("ASSISTANT_DATA", str(tmp_path / "l.json"))
    monkeypatch.chdir(tmp_path)  # 避免读到仓库 .env
    code = cli.main(["add", "--text", "昨天我垫了86块外卖四个人分"])
    out = capsys.readouterr().out
    assert code == 2 and "手动模式" in out  # 友好回退，不是 traceback


def test_manual_flow(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("ASSISTANT_DATA", str(tmp_path / "l.json"))
    monkeypatch.chdir(tmp_path)
    assert cli.main(["add", "--payer", "张三", "--amount", "86",
                     "--members", "张三,李四,王五,赵六", "--note", "外卖",
                     "--date", "2026-12-20"]) == 0
    assert cli.main(["add", "--payer", "李四", "--amount", "30",
                     "--members", "张三,李四", "--date", "2026-12-21"]) == 0
    assert cli.main(["settle", "--month", "2026-12"]) == 0
    out = capsys.readouterr().out
    assert "张三: +49.50" in out and "李四 → 张三: 6.50 元" in out


def test_manual_bad_input_rejected(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("ASSISTANT_DATA", str(tmp_path / "l.json"))
    monkeypatch.chdir(tmp_path)
    code = cli.main(["add", "--payer", "张三", "--amount", "-1", "--members", "张三"])
    assert code == 1 and "拒绝" in capsys.readouterr().out
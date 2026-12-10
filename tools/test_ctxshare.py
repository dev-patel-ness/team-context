"""Quick checks: py test_ctxshare.py"""
import json
import tempfile
from pathlib import Path

import ctxshare as c


def test_redact():
    cases = {
        "key sk-ant-api03-abcdefghijklmnopqrstuv end": "sk-ant-api03",
        "aws AKIAABCDEFGHIJKLMNOP here": "AKIAABCDEFGHIJKLMNOP",
        "gh ghp_abcdefghijklmnopqrstuvwxyz123456": "ghp_abcdef",
        "password=hunter2secret": "hunter2secret",
        'API_KEY: "abcd1234efgh"': "abcd1234efgh",
        "Authorization: Bearer abcdefghijklmnopqrstuvwxyz": "abcdefghijklmnop",
        "db postgres://admin:s3cr3t@db.example.com/app": "s3cr3t",
        "mail me at someone@example.com": "someone@example.com",
        "jwt eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.abcdefghijklmnop": "eyJhbGci",
        f"file {Path.home()}\\proj\\a.py": str(Path.home()),
    }
    for text, secret in cases.items():
        out = c.redact(text)
        assert secret not in out, (text, out)
    assert c.redact("normal text about tokens and passwords") == "normal text about tokens and passwords"


def test_parse_selection():
    assert c.parse_selection("1,3-5", 6) == [0, 2, 3, 4]
    assert c.parse_selection("all", 3) == [0, 1, 2]
    assert c.parse_selection("none", 3) == []
    for bad in ("0", "7", "x", "2-"):
        try:
            c.parse_selection(bad, 6)
        except ValueError:
            continue
        raise AssertionError(bad)


def test_parse_session_and_roundtrip():
    lines = [
        {"type": "user", "cwd": "C:\\work\\shop", "gitBranch": "main", "timestamp": "2026-12-01T10:00:00Z",
         "origin": {"kind": "human"}, "message": {"role": "user", "content": [
             {"type": "text", "text": "<system-reminder>ignore me</system-reminder>"},
             {"type": "text", "text": "Fix the checkout bug"}]}},
        {"type": "assistant", "timestamp": "2026-12-01T10:01:00Z", "message": {"role": "assistant", "content": [
            {"type": "thinking", "thinking": ""},
            {"type": "text", "text": "Looking at the cart code."},
            {"type": "tool_use", "name": "Edit", "input": {"file_path": "C:\\work\\shop\\src\\cart.py"}},
            {"type": "tool_use", "name": "mcp__ccd_turn__update_plan", "input": {}}]}},
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "content": "ok"}]}},
        {"type": "user", "message": {"role": "user", "content": "<ci-monitor-event>CI failed</ci-monitor-event>"}},
        {"type": "user", "isSidechain": True, "message": {"role": "user", "content": "subagent prompt"}},
        {"type": "custom-title", "customTitle": "Checkout bug"},
    ]
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "abc12345-0000.jsonl"
        p.write_text("\n".join(json.dumps(x) for x in lines) + "\nnot json\n", encoding="utf-8")
        s = c.parse_session(p)
        assert s["title"] == "Checkout bug"
        assert s["prompts"] == ["Fix the checkout bug"], s["prompts"]
        assert s["project"] == "shop" and s["files"] == ["src/cart.py"], (s["project"], s["files"])
        assert s["tools"] == {"Edit": 1}
        assert "ignore me" not in c.build_transcript(s)

        meta = {"id": "x1", "title": "T: with colon", "files": ["a.py"], "prompts": 2}
        f = Path(tmp) / "proj" / "n.md"
        f.parent.mkdir()
        f.write_text(c.write_front_matter(meta) + "# T\n\n## Goal\nDo it\n", encoding="utf-8")
        m = c.read_summary(f)
        assert m["title"] == "T: with colon" and m["files"] == ["a.py"] and m["prompts"] == 2
        assert m["body"].startswith("# T")


def test_worktree_project():
    assert c.project_of("C:\\r\\vLLM\\.claude\\worktrees\\fix-1") == ("vLLM", "C:/r/vLLM")
    assert c.relative_to("C:\\r\\vLLM\\.claude\\worktrees\\fix-1\\src\\a.py", "C:/r/vLLM") == "src/a.py"
    assert c.project_of(None)[0] == "no-folder"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok ", name)

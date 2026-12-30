from __future__ import annotations

from app.agents.create_agent import _is_read_only_bash_command, _with_bash_tool


def test_bash_is_added_to_allowed_tools() -> None:
    assert _with_bash_tool(["Read", "Grep"]) == ["Read", "Grep", "Bash"]
    assert _with_bash_tool(["Read", "Bash"]) == ["Read", "Bash"]


def test_bash_permission_allows_only_read_only_inspection() -> None:
    assert _is_read_only_bash_command("rg \"FastAPI\" app")
    assert _is_read_only_bash_command("git show HEAD:README.md")
    assert _is_read_only_bash_command("dir app")

    assert not _is_read_only_bash_command("rm -rf .qread")
    assert not _is_read_only_bash_command("echo hello > file.txt")
    assert not _is_read_only_bash_command("rg FastAPI app && del file.txt")
    assert not _is_read_only_bash_command("python scripts/generate.py")

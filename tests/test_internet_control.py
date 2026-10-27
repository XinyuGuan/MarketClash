"""Where the internet-control iptables commands run (no Docker needed)."""

from codeclash.utils import internet_control


def test_macos_with_colima_runs_inside_the_vm(monkeypatch):
    monkeypatch.setattr(internet_control.sys, "platform", "darwin")
    monkeypatch.setattr(internet_control.shutil, "which", lambda name: "/opt/homebrew/bin/colima")

    assert internet_control._root_prefix() == ["colima", "ssh", "--", "sudo", "-n"]


def test_linux_uses_sudo_unless_root(monkeypatch):
    monkeypatch.setattr(internet_control.sys, "platform", "linux")
    monkeypatch.setattr(internet_control.os, "getuid", lambda: 1000)
    assert internet_control._root_prefix() == ["sudo", "-n"]

    monkeypatch.setattr(internet_control.os, "getuid", lambda: 0)
    assert internet_control._root_prefix() == []

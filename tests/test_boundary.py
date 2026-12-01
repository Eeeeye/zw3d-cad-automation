import os
import subprocess

import pytest

from stepreview import cli


def test_invalid_input_and_size_limit(tmp_path, monkeypatch):
    src, dst = tmp_path / "bad.step", tmp_path / "out.zip"
    args = [str(src), "-o", str(dst)]
    assert cli.main(args) == 2
    src.touch()
    assert cli.main(args) == 2
    monkeypatch.setattr(cli, "MAX_BYTES", 3)
    src.write_bytes(b"four")
    assert cli.main(args) == 2
    assert not dst.exists()


@pytest.mark.parametrize("case,code", [("timeout", 5), ("crash", 1), ("collision", 4)])
def test_worker_boundaries(tmp_path, monkeypatch, case, code):
    src, dst = tmp_path / "part.step", tmp_path / "out.zip"
    src.write_bytes(b"transport test")

    def run(command, **kwargs):
        if case == "timeout":
            raise subprocess.TimeoutExpired(command, kwargs["timeout"])
        if case == "collision":
            from pathlib import Path

            (Path(command[-1]) / "result.zip").write_bytes(b"ours")
            dst.write_bytes(b"winner")
            return subprocess.CompletedProcess(command, 0)
        return subprocess.CompletedProcess(command, -1)

    monkeypatch.setattr(subprocess, "run", run)
    assert cli.main([str(src), "-o", str(dst)]) == code
    if case == "collision":
        assert dst.read_bytes() == b"winner"
    else:
        assert not dst.exists()
    assert not list(tmp_path.glob(".stepreview-*"))


def test_existing_output_not_clobbered(tmp_path):
    dst = tmp_path / "out.zip"
    dst.write_bytes(b"keep")
    assert cli.main(["missing.step", "-o", os.fspath(dst)]) == 4
    assert dst.read_bytes() == b"keep"

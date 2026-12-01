"""CLI and publication boundary; no native imports in this process."""

import argparse
import os
import subprocess
import sys
import tempfile
from importlib.metadata import version
from pathlib import Path

from .domain import ReviewError

MAX_BYTES = 32 * 1024 * 1024


def snapshot(source: Path, target: Path) -> None:
    if source.suffix.lower() not in {".step", ".stp"} or not source.is_file():
        raise ReviewError(2, "Expected a regular .step or .stp input file.")
    size = 0
    with target.open("xb") as dest:
        try:
            stream = source.open("rb")
        except OSError as exc:
            raise ReviewError(2, f"Cannot open input: {exc}") from exc
        with stream:
            while True:
                try:
                    chunk = stream.read(1024 * 1024)
                except OSError as exc:
                    raise ReviewError(2, f"Cannot read input: {exc}") from exc
                if not chunk:
                    break
                size += len(chunk)
                if size > MAX_BYTES:
                    raise ReviewError(2, "Input exceeds the 32 MiB limit.")
                dest.write(chunk)
    if not size:
        raise ReviewError(2, "Input file is empty.")


def review(source: Path, output: Path, timeout: int, force: bool, verbose: bool) -> None:
    if output.suffix.lower() != ".zip" or not output.parent.is_dir():
        raise ReviewError(4, "Output must be a .zip in an existing directory.")
    if not force and os.path.lexists(output):
        raise ReviewError(4, "Output already exists; use --force to replace it.")
    with tempfile.TemporaryDirectory(prefix=".stepreview-", dir=output.parent) as tmp:
        stage = Path(tmp).absolute()
        snapshot(source, stage / "model.step")
        try:
            result = subprocess.run(
                [sys.executable, "-m", "stepreview.worker", str(stage)],
                check=False,
                stdout=sys.stderr if verbose else subprocess.DEVNULL,
                stderr=None if verbose else subprocess.DEVNULL,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired as exc:
            raise ReviewError(5, f"CAD worker timed out after {timeout}s.") from exc
        if result.returncode:
            error = stage / "error.txt"
            if result.returncode in {3, 4} and error.is_file():
                raise ReviewError(result.returncode, error.read_text(encoding="utf-8"))
            raise ReviewError(
                1, f"CAD worker terminated unexpectedly (status {result.returncode})."
            )
        if force:
            os.replace(stage / "result.zip", output)
        else:
            # Atomic no-clobber, including when another process wins after our preflight.
            try:
                os.link(stage / "result.zip", output)
            except FileExistsError as exc:
                raise ReviewError(4, "Output already exists; use --force to replace it.") from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Review one STEP solid without desktop CAD.")
    parser.add_argument("--version", action="version", version=version("stepreview"))
    parser.add_argument("source", type=Path, help="single-solid .step or .stp file")
    parser.add_argument("-o", "--output", type=Path, required=True, help="destination review .zip")
    parser.add_argument("--force", action="store_true", help="atomically replace an existing ZIP")
    parser.add_argument("--timeout", type=int, default=60, metavar="SECONDS")
    parser.add_argument(
        "--verbose", action="store_true", help="forward native diagnostics to stderr"
    )
    args = parser.parse_args(argv)
    if not 1 <= args.timeout <= 600:
        parser.error("--timeout must be between 1 and 600 seconds")
    try:
        review(args.source, args.output, args.timeout, args.force, args.verbose)
    except ReviewError as exc:
        print(f"stepreview: {exc}", file=sys.stderr)
        return exc.code
    except OSError as exc:
        print(f"stepreview: staging or publication failed: {exc}", file=sys.stderr)
        return 4
    print(args.output)
    return 0

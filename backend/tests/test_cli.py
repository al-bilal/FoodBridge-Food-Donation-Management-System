"""The command-line interface, run against a temporary JSON data file."""

from __future__ import annotations

import io
import json
import subprocess
import sys
from pathlib import Path

import pytest

from foodbridge import cli

ADMIN_PASSWORD = "CliAdmin123"


@pytest.fixture
def data_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point the CLI at an isolated data file and ignore any local .env."""
    path = tmp_path / "foodbridge.json"
    for name in ("DATABASE_URL", "POSTGRES_URL", "VERCEL", "VERCEL_ENV", "FOODBRIDGE_ADMIN_EMAIL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr("foodbridge.config.Settings._load_dotenv", staticmethod(lambda: None))
    monkeypatch.setenv("FOODBRIDGE_ENV", "test")
    monkeypatch.setenv("FOODBRIDGE_STORAGE", "json")
    monkeypatch.setenv("FOODBRIDGE_DATA_FILE", str(path))
    monkeypatch.setenv("FOODBRIDGE_SECRET_KEY", "cli-test-secret-key-0123456789-abcdef")
    monkeypatch.setenv("FOODBRIDGE_DEMO_MODE", "false")
    monkeypatch.setenv("FOODBRIDGE_PASSWORD_ITERATIONS", "1000")
    return path


def run(*args: str) -> int:
    return cli.main(list(args))


def users_in(path: Path) -> list[dict[str, str]]:
    return list(json.loads(path.read_text(encoding="utf-8"))["users"])


class TestSeed:
    def test_seed_loads_demo_data_and_prints_logins(
        self, data_file: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert run("seed") == 0
        out = capsys.readouterr().out
        assert "20 donations" in out
        assert "donor@foodbridge.demo" in out
        assert len(users_in(data_file)) == 10

    def test_seed_never_overwrites_silently(
        self, data_file: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        run("seed")
        capsys.readouterr()
        assert run("seed") == 0
        assert "nothing was changed" in capsys.readouterr().out

    def test_reset_asks_for_confirmation(
        self, data_file: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        run("seed")
        before = data_file.read_text(encoding="utf-8")
        monkeypatch.setattr(sys, "stdin", io.StringIO(""))  # not a terminal
        assert run("seed", "--reset") == 1
        assert data_file.read_text(encoding="utf-8") == before
        assert run("seed", "--reset", "--yes") == 0
        assert data_file.read_text(encoding="utf-8") != before


class TestCreateAdmin:
    def test_creates_an_administrator(
        self, data_file: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(sys, "stdin", io.StringIO(ADMIN_PASSWORD + "\n"))
        code = run(
            "create-admin", "--name", "Ops", "--email", "ops@example.com", "--password-stdin"
        )
        assert code == 0
        [user] = users_in(data_file)
        assert user["role"] == "administrator"
        assert ADMIN_PASSWORD not in data_file.read_text(encoding="utf-8")

    def test_interactive_prompts(self, data_file: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        answers = iter(["Ops Person", "ops@example.com"])
        monkeypatch.setattr("builtins.input", lambda _: next(answers))
        monkeypatch.setattr("getpass.getpass", lambda _: ADMIN_PASSWORD)
        assert run("create-admin") == 0
        assert users_in(data_file)[0]["email"] == "ops@example.com"

    def test_mismatched_passwords(self, data_file: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        passwords = iter([ADMIN_PASSWORD, "Different123"])
        monkeypatch.setattr("getpass.getpass", lambda _: next(passwords))
        assert run("create-admin", "--name", "Ops", "--email", "ops@example.com") == 1
        assert not data_file.exists() or users_in(data_file) == []

    def test_weak_password_is_reported(
        self,
        data_file: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        monkeypatch.setattr(sys, "stdin", io.StringIO("weak\n"))
        code = run(
            "create-admin", "--name", "Ops", "--email", "ops@example.com", "--password-stdin"
        )
        assert code == 2
        assert "at least 8" in capsys.readouterr().err


class TestReportsAndChecks:
    def test_stats(self, data_file: Path, capsys: pytest.CaptureFixture[str]) -> None:
        run("seed")
        capsys.readouterr()
        assert run("stats") == 0
        out = capsys.readouterr().out
        assert "Partially Requested" in out
        assert "Top donors" in out

    def test_check_on_healthy_data(
        self, data_file: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        run("seed")
        capsys.readouterr()
        assert run("check") == 0
        assert "Everything looks fine" in capsys.readouterr().out

    def test_check_reports_a_corrupted_file(
        self, data_file: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        data_file.write_text("{ broken", encoding="utf-8")
        assert run("check") == 2
        assert "not valid JSON" in capsys.readouterr().err

    def test_showcase(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert run("showcase") == 0
        out = capsys.readouterr().out
        assert "Tour complete" in out
        assert "Partially Requested, 5 left" in out

    def test_bad_configuration_exits_cleanly(
        self,
        data_file: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        monkeypatch.setenv("FOODBRIDGE_STORAGE", "postgres")
        assert run("stats") == 2
        assert "DATABASE_URL" in capsys.readouterr().err


def test_module_entry_point() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "foodbridge", "--version"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "1.0.0" in result.stdout

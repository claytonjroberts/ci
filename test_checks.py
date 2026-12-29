"""Exercise the actual workflow scripts with local stand-ins for the linters."""

import contextlib
import os
import re
import shutil
import subprocess
import tempfile
import textwrap
import unittest
from collections.abc import Generator
from pathlib import Path
from typing import ClassVar, Literal
from unittest import mock

WORKFLOW = Path(".github/workflows/checks.yml").read_text()
# npx on Windows runs through cmd.exe, which caps a command line at this many characters.
CMD_EXE_LIMIT = 8191
LINT_JOB = WORKFLOW.split("\n  lint:\n")[1]


def step_script(step_id: str) -> str:
    """The `run: |` script of the lint job's step with this id, up to the first line indented less than it."""
    block = LINT_JOB.split(f"\n        id: {step_id}\n")[1].split("        run: |\n")[1]
    return textwrap.dedent(re.split(r"\n(?! {10}|\n)", block)[0])


class Checks(unittest.TestCase):
    @contextlib.contextmanager
    def fixture(
        self,
        names: dict[str, str],
        fails: Literal["discovery", "lint"] | None = None,
        links: tuple[str, ...] = (),
    ) -> Generator[tuple[Path, dict[str, str]]]:
        """A repo of `names` with stub linters first on PATH, and the env to run steps in; `fails` as in `run_job`."""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            # Run from a git hook, an inherited GIT_INDEX_FILE would point fixtures at the caller's index.
            env = {
                key: value
                for key, value in os.environ.items()
                if not key.startswith("GIT_")
            }
            # A TMPDIR inside a checkout would otherwise let git find that repo.
            env["GIT_CEILING_DIRECTORIES"] = str(root.parent)
            # A developer's global excludesFile could make `git add` refuse a fixture.
            env["GIT_CONFIG_GLOBAL"] = os.devnull
            env["PATH"] = f"{directory}:{env['PATH']}"
            env["STUB_EXIT"] = str(int(fails == "lint"))
            for name, content in names.items():
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).write_text(content)
            if fails != "discovery":
                subprocess.run(["git", "init", "-q"], cwd=root, env=env, check=True)
                if names:
                    subprocess.run(
                        ["git", "add", "--", *names], cwd=root, env=env, check=True
                    )
                for link in links:
                    blob = subprocess.check_output(
                        ["git", "hash-object", "-w", "--", link],
                        cwd=root,
                        env=env,
                        text=True,
                    ).strip()
                    subprocess.run(
                        ["git", "update-index", "--cacheinfo", f"120000,{blob},{link}"],
                        cwd=root,
                        env=env,
                        check=True,
                    )
            for tool in ("uvx", "npx", "swiftlint"):
                stub = root / tool
                stub.write_text(
                    '#!/bin/bash\nprintf "%s\\0" "$#" "$@" >> args\nexit "$STUB_EXIT"\n'
                )
                stub.chmod(0o755)
            output = root / "output"
            output.touch()
            env["GITHUB_OUTPUT"] = str(output)
            env["RUNNER_TEMP"] = directory
            yield root, env

    def run_job(
        self,
        job: str,
        names: dict[str, str],
        *,
        fails: Literal["discovery", "lint"] | None = None,
        links: tuple[str, ...] = (),
        skipped: tuple[str, ...] = (),
    ) -> None:
        """Run the check's step scripts, with `fails` breaking discovery or the linter.

        `links` are indexed as symlinks checked out as plain files.
        """
        with self.fixture(names, fails, links) as (root, env):
            result = self.run_steps(job, root, env)
            if fails:
                assert result.returncode != 0
                return
            assert result.returncode == 0, result.stderr
            args = root / "args"
            expected = [
                os.fsencode("./" + name)
                for name in sorted(names)
                if name not in links + skipped
            ]
            if not expected:
                assert not args.exists()
                return
            fields = args.read_bytes().split(b"\0")[:-1]
            passed = []
            while fields:
                count = int(fields[0])
                call, fields = fields[1 : count + 1], fields[count + 1 :]
                if call[1:2] == [b"--prefix"]:
                    # A fresh temp dir per run; it only has to sit outside the repo.
                    assert not call[2].startswith(os.fsencode(root)), call[2]
                    call[2] = b"EMPTY"
                assert call[: len(self.prefix[job])] == self.prefix[job]
                assert len(b" ".join(call)) < CMD_EXE_LIMIT
                passed += call[len(self.prefix[job]) :]
            assert passed == expected

    def run_steps(
        self, job: str, root: Path, env: dict[str, str]
    ) -> subprocess.CompletedProcess[bytes]:
        """Run the check's steps in order, the later ones only when the first output `any=true`, as the workflow does."""
        for n, step in enumerate(self.steps[job]):
            result = subprocess.run(
                ["/bin/bash", "-eo", "pipefail", "-c", step_script(step)],
                cwd=root,
                env=env,
                capture_output=True,
                check=False,
            )
            if result.returncode or (
                n == 0 and "any=true" not in Path(env["GITHUB_OUTPUT"]).read_text()
            ):
                break
        return result

    steps: ClassVar[dict[str, tuple[str, ...]]] = {
        "shellcheck": ("shellcheck",),
        "prettier": ("web-files", "prettier"),
        "swiftlint": ("swift-files", "swiftlint"),
    }

    prefix: ClassVar[dict[str, list[bytes]]] = {
        "shellcheck": [
            b"--from",
            b"shellcheck-py==0.12.0.1",
            b"env",
            b"HOME=/nonexistent",
            b"XDG_CONFIG_HOME=/nonexistent",
            b"shellcheck",
        ],
        "prettier": [
            b"--yes",
            b"--prefix",
            b"EMPTY",
            b"prettier@3.9.10",
            b"--check",
            b"--ignore-path",
            b".prettierignore",
            b"--with-node-modules",
        ],
        "swiftlint": [
            b"lint",
            b"--strict",
            b"--quiet",
            b"--force-exclude",
            b"--reporter",
            b"github-actions-logging",
        ],
    }

    def test_empty_and_failed_discovery(self) -> None:
        for job in self.prefix:
            for fails in (None, "discovery"):
                with self.subTest(job=job, fails=fails):
                    self.run_job(job, {}, fails=fails)
            with self.subTest(job=job, unrelated=True):
                self.run_job(job, {"README.md": "text"}, skipped=("README.md",))

    def test_failed_lint_fails_the_job(self) -> None:
        for job, name in (
            ("shellcheck", "a.sh"),
            ("prettier", "a.js"),
            ("swiftlint", "a.swift"),
        ):
            with self.subTest(job=job):
                self.run_job(job, {name: ""}, fails="lint")

    def test_callers_modules_shadow_nothing(self) -> None:
        self.run_job(
            "shellcheck", {"subprocess.py": "", "a.sh": ""}, skipped=("subprocess.py",)
        )

    def test_ignores_callers_git_environment(self) -> None:
        with tempfile.TemporaryDirectory() as outer:
            index = Path(outer) / "index"
            with mock.patch.dict(os.environ, {"GIT_INDEX_FILE": str(index)}):
                self.run_job("shellcheck", {"a.sh": ""})
            assert not index.exists()

    def test_git_index_file_restored(self) -> None:
        with mock.patch.dict(os.environ, {"GIT_INDEX_FILE": "keep"}):
            self.test_ignores_callers_git_environment()
            assert os.environ["GIT_INDEX_FILE"] == "keep"

    def test_lint_steps_run_after_a_failure(self) -> None:
        _, checkout, *steps = LINT_JOB.split("\n      - ")
        assert "actions/checkout@" in checkout
        for step in steps:
            assert "if: ${{ !cancelled()" in step, step

    def test_checkout_keeps_lf(self) -> None:
        lf = "env:\n      GIT_CONFIG_COUNT: 1\n      GIT_CONFIG_KEY_0: core.autocrlf\n      GIT_CONFIG_VALUE_0: false\n"
        assert lf in LINT_JOB.split("    steps:\n")[0]

    def test_shell_paths(self) -> None:
        self.run_job(
            "shellcheck", {"-x.sh": "", "a=b.sh": "# hi", "two\nlines.sh": "true"}
        )

    def test_tab_shebang(self) -> None:
        self.run_job("shellcheck", {"hook": "#!/usr/bin/env\tbash\t-e\n"})

    def test_shebang_interpreter(self) -> None:
        self.run_job(
            "shellcheck",
            {
                "glued": "#!/usr/bin/env -Sbash\n",
                "plain": "#!/bin/sh -e\n",
                "py": "#!/usr/bin/env -S python3 -X pycache_prefix=/tmp/bash\n",
            },
            skipped=("py",),
        )

    def test_symlinks_checked_out_as_files(self) -> None:
        for job, name in (
            ("shellcheck", "link.sh"),
            ("prettier", "link.js"),
            ("swiftlint", "link.swift"),
        ):
            with self.subTest(job=job):
                self.run_job(
                    job, {name: "target", "real" + name[4:]: ""}, links=(name,)
                )

    def test_web_paths(self) -> None:
        self.run_job(
            "prettier", {"--ignore-path=x.js": "", "!skip.ts": "", "two\nlines.vue": ""}
        )

    def test_nested_files(self) -> None:
        self.run_job(
            "shellcheck", {"hooks/pre-commit": "#!/bin/sh\n", "lib/deep/a.sh": ""}
        )
        self.run_job("prettier", {"web/src/a.ts": "", "web/index.html": ""})

    def changed(
        self,
        event: str,
        paths: tuple[str, ...] = (),
        *,
        base: bool = True,
        moved: tuple[str, str] | None = None,
        pattern: str = "^(web/|justfile$)",
    ) -> str:
        """The `changed` step's output for a head commit adding `paths` or making the `moved` rename."""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root / "repo"
            env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
            env |= {
                "GIT_CEILING_DIRECTORIES": str(root.parent),
                "GIT_CONFIG_GLOBAL": os.devnull,
                "GIT_AUTHOR_NAME": "t",
                "GIT_AUTHOR_EMAIL": "t@t",
                "GIT_COMMITTER_NAME": "t",
                "GIT_COMMITTER_EMAIL": "t@t",
                "GITHUB_OUTPUT": str(root / "output"),
                "EVENT": event,
                "PATTERN": pattern,
            }

            def git(*args: str) -> None:
                subprocess.run(["git", "-C", str(repo), *args], env=env, check=True)

            def write(path: str) -> None:
                (repo / path).parent.mkdir(parents=True, exist_ok=True)
                (repo / path).write_text("same content, so git sees a rename\n")

            subprocess.run(["git", "init", "-q", str(repo)], env=env, check=True)
            if base:
                if moved:
                    write(moved[0])
                    git("add", "-A")
                git("commit", "-q", "--allow-empty", "-m", "base")
            for path in paths:
                write(path)
            if moved:
                (repo / moved[1]).parent.mkdir(parents=True, exist_ok=True)
                git("mv", *moved)
            git("add", "-A")
            git("commit", "-q", "--allow-empty", "-m", "head")
            result = subprocess.run(
                ["/bin/bash", "-c", step_script("changed")],
                cwd=repo,
                env=env,
                capture_output=True,
                check=False,
            )
            output = root / "output"
            written = output.read_text() if output.exists() else ""
            return f"failed {written}" if result.returncode else written

    def test_swift_paths(self) -> None:
        self.run_job(
            "swiftlint",
            {"apple/App/A.swift": "", "Package.swift": "", "a.swiftinterface": ""},
            skipped=("a.swiftinterface",),
        )

    def ruff(self, names: dict[str, str]) -> str:
        """The ruff step's config errors over a repo of `names`; it fails on any, and runs ruff either way."""
        with self.fixture(names) as (root, env):
            result = subprocess.run(
                ["/bin/bash", "-eo", "pipefail", "-c", step_script("ruff")],
                cwd=root,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            assert b"ruff@" in (root / "args").read_bytes()
            assert bool(result.returncode) == ("::error::" in result.stdout), result
            return result.stdout

    def test_ruff_config_conforms(self) -> None:
        assert "::error::" not in self.ruff(
            {
                "pyproject.toml": "[project]\nname = 'x'\n",
                "ruff.toml": textwrap.dedent("""
                    line-length = 100
                    [lint.pylint]
                    max-args = 4
                    [lint.per-file-ignores]
                    "tests/test_api.py" = ["PLR0913"]
                    "**" = ["E501", "S101"]
                    "tests/**" = ["D100", "ARG001", "FBT", "INP001", "EM"]
                    "**/conftest.py" = ["ANN"]
                """),
                "templates/ruff.toml": "line-length = {{ width }}\n",
            }
        )

    def test_ruff_config_loosening_a_shared_rule_fails(self) -> None:
        for names, key in (
            (
                {"pyproject.toml": "[tool.ruff.lint.pylint]\nmax-args = 8\n"},
                "pyproject.toml: tool.ruff.lint.pylint.max-args = 8",
            ),
            (
                {"ruff.toml": "[mccabe]\nmax-complexity = 20\n"},
                "ruff.toml: mccabe.max-complexity = 20",
            ),
            (
                {"api/.ruff.toml": '[lint.per-file-ignores]\n"**" = ["E501", "S"]\n'},
                'api/.ruff.toml: lint.per-file-ignores "**" lifts S ',
            ),
            (
                {"ruff.toml": '[lint.extend-per-file-ignores]\n"*" = ["ALL"]\n'},
                '"*" lifts ALL ',
            ),
            (
                {"ruff.toml": '[per-file-ignores]\n"src/**/*.py" = ["PLR0913"]\n'},
                'per-file-ignores "src/**/*.py" lifts PLR0913 ',
            ),
            (
                {"ruff.toml": '[per-file-ignores]\n"tests/" = ["B"]\n'},
                '"tests/" lifts B ',
            ),
            (
                {"ruff.toml": '[per-file-ignores]\n"**/{a,b}/*" = ["D2"]\n'},
                '"**/{a,b}/*" lifts D2 ',
            ),
            (
                {"ruff.toml": '[per-file-ignores]\n"src/pkg/**" = ["PLR2004"]\n'},
                '"src/pkg/**" lifts PLR2004 ',
            ),
            (
                {"ruff.toml": '[per-file-ignores]\n"**/test_*.py" = ["C", "FBT"]\n'},
                '"**/test_*.py" lifts C ',
            ),
        ):
            with self.subTest(key=key):
                assert key in self.ruff(names)

    def test_changed_files(self) -> None:
        assert (
            self.changed("pull_request", ("web/a.ts", "README.md")) == "changed=true\n"
        )
        assert self.changed("pull_request", ("justfile",)) == "changed=true\n"
        assert (
            self.changed("pull_request", ("docs/web/a.md", "justfile.bak"))
            == "changed=false\n"
        )
        assert self.changed("push", ("README.md",)) == "changed=true\n"

    def test_changed_files_fails_without_a_base(self) -> None:
        assert self.changed("pull_request", ("web/a.ts",), base=False) == "failed "

    def test_changed_files_sees_a_move_out(self) -> None:
        assert (
            self.changed("pull_request", moved=("web/a.ts", "old/a.ts"))
            == "changed=true\n"
        )

    def test_changed_files_sees_non_ascii_paths(self) -> None:
        assert self.changed("pull_request", ("web/café.ts",)) == "changed=true\n"
        assert self.changed("pull_request", ('web/a"b.ts',)) == "changed=true\n"

    def test_changed_files_fails_on_a_bad_pattern(self) -> None:
        assert self.changed("pull_request", ("web/a.ts",), pattern="(") == "failed "

    def test_batches_fit_windows_command_line(self) -> None:
        for job, suffix in (
            ("shellcheck", ".sh"),
            ("prettier", ".js"),
            ("swiftlint", ".swift"),
        ):
            with self.subTest(job=job):
                self.run_job(job, {f"{n:03}{'x' * 60}{suffix}": "" for n in range(200)})

    @unittest.skipUnless(
        shutil.which("swiftlint") or os.environ.get("CI"), "no swiftlint"
    )
    def test_real_swiftlint(self) -> None:
        pin = Path("swiftlint/action.yml").read_text()
        (version,) = re.findall(r"VERSION: (\S+)", pin)
        installed = subprocess.check_output(["swiftlint", "version"], text=True)
        assert installed.strip() == version

        def lint(names: dict[str, str]) -> subprocess.CompletedProcess[bytes]:
            with self.fixture(names) as (root, env):
                (root / "swiftlint").unlink()
                return self.run_steps("swiftlint", root, env)

        good = {"Good.swift": "let value = 1\n"}
        result = lint(good)
        assert result.returncode == 0, result.stderr
        assert lint({"Bad.swift": "let x = 1\n"}).returncode
        # The config's `excluded` can leave a batch, or every file, with nothing to lint.
        vendor = {
            ".swiftlint.yml": "excluded:\n  - Vendor\n",
            "Vendor/V.swift": "let x = 1\n",
        }
        result = lint(vendor)
        assert result.returncode == 0, result.stderr
        assert lint({".swiftlint.yml": "excluded: [\n", **good}).returncode


CI = Path(".github/workflows/ci.yml").read_text()
MOVE_V1 = CI.split("\n  move-v1:\n")[1]


class MoveV1(unittest.TestCase):
    def test_needs_every_other_job(self) -> None:
        jobs = set(re.findall(r"^  ([\w-]+):$", CI.split("\njobs:\n")[1], re.MULTILINE))
        (needs,) = re.findall(r"^    needs: \[(.*)\]$", MOVE_V1, re.MULTILINE)
        assert set(needs.split(", ")) == jobs - {"move-v1"}

    def setUp(self) -> None:
        """A clone with commits a, b and c, whose origin has main and v1 at c and whose own v1 is still at a."""
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(directory)
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env |= {
            "GIT_CEILING_DIRECTORIES": directory,
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_AUTHOR_NAME": "t",
            "GIT_AUTHOR_EMAIL": "t@t",
            "GIT_COMMITTER_NAME": "t",
            "GIT_COMMITTER_EMAIL": "t@t",
        }
        subprocess.run(
            ["git", "init", "-q", "--bare", self.root / "origin"],
            env=self.env,
            check=True,
        )
        subprocess.run(
            ["git", "init", "-q", self.root / "work"], env=self.env, check=True
        )
        self.git("remote", "add", "origin", str(self.root / "origin"))
        self.a, self.b, self.c = (
            self.git("commit", "-q", "--allow-empty", "-m", m)
            or self.git("rev-parse", "HEAD")
            for m in "abc"
        )
        self.git(
            "push",
            "-q",
            "origin",
            f"{self.c}:refs/heads/main",
            f"{self.c}:refs/tags/v1",
        )
        self.git("tag", "v1", self.a)

    def git(self, *args: str) -> str:
        return subprocess.run(
            ["git", *args],
            cwd=self.root / "work",
            env=self.env,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()

    def move(
        self, sha: str, stale_first_fetch: bool = False
    ) -> subprocess.CompletedProcess[str]:
        """Run the job's step for `sha`; `stale_first_fetch` makes its first fetch a no-op, as if v1 moved after it."""
        env = self.env | {"GITHUB_SHA": sha}
        if stale_first_fetch:
            stub = self.root / "bin" / "git"
            stub.parent.mkdir(exist_ok=True)
            marker = self.root / "fetched"
            stub.write_text(
                f'#!/bin/sh\nif [ "$1" = fetch ] && [ ! -e {marker} ]; then : > {marker}; exit 0; fi\n'
                f'exec {shutil.which("git")} "$@"\n'
            )
            stub.chmod(0o755)
            env["PATH"] = f"{stub.parent}:{env['PATH']}"
        script = textwrap.dedent(MOVE_V1.split("        run: |\n")[1])
        return subprocess.run(
            ["bash", "-c", script],
            check=False,
            cwd=self.root / "work",
            env=env,
            capture_output=True,
            text=True,
        )

    def v1(self) -> str:
        return self.git("ls-remote", "origin", "refs/tags/v1").split()[0]

    def test_never_moves_back(self) -> None:
        for stale in (False, True):
            with self.subTest(stale_first_fetch=stale):
                self.git("tag", "-f", "v1", self.a)
                result = self.move(self.b, stale_first_fetch=stale)
                assert result.returncode == 0, result.stderr
                assert self.v1() == self.c
                # The lease refused the push from the stale read, and the retry saw v1 at c.
                assert ("stale info" in result.stdout + result.stderr) == stale

    def test_moves_forward(self) -> None:
        self.git("push", "-q", "--force", "origin", f"{self.a}:refs/tags/v1")
        result = self.move(self.b)
        assert result.returncode == 0, result.stderr
        assert self.v1() == self.b

    def test_stops_on_a_refusal(self) -> None:
        """A refusal other than the lease, such as a token's missing permission, fails at once with the manual move."""
        self.git("push", "-q", "--force", "origin", f"{self.a}:refs/tags/v1")
        tries = self.root / "tries"
        hook = self.root / "origin" / "hooks" / "pre-receive"
        hook.write_text(f"#!/bin/sh\necho x >> {tries}\nexit 1\n")
        hook.chmod(0o755)
        result = self.move(self.b)
        assert result.returncode
        assert tries.read_text().count("x") == 1
        assert f"git tag -f v1 {self.b} && git push -f origin v1" in result.stdout


if __name__ == "__main__":
    unittest.main()

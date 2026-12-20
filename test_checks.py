"""Exercise the actual workflow scripts with local stand-ins for the linters."""

import os
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path
from typing import ClassVar

WORKFLOW = Path(".github/workflows/checks.yml").read_text()


class Checks(unittest.TestCase):
    def run_job(
        self,
        job: str,
        names: dict[str, str],
        *,
        fail: bool = False,
        links: tuple[str, ...] = (),
        skipped: tuple[str, ...] = (),
    ) -> None:
        """Run the job's script; `links` are indexed as symlinks checked out as plain files."""
        block = WORKFLOW.split(f"\n  {job}:\n")[1].split("        run: |\n")[1]
        script = textwrap.dedent(block.split("\n\n  #")[0])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name, content in names.items():
                (root / name).write_text(content)
            if not fail:
                subprocess.run(["git", "init", "-q"], cwd=root, check=True)
                if names:
                    subprocess.run(["git", "add", "--", *names], cwd=root, check=True)
                for link in links:
                    blob = subprocess.check_output(
                        ["git", "hash-object", "-w", "--", link], cwd=root, text=True
                    ).strip()
                    subprocess.run(
                        ["git", "update-index", "--cacheinfo", f"120000,{blob},{link}"],
                        cwd=root,
                        check=True,
                    )
            for tool in ("uvx", "npx"):
                stub = root / tool
                stub.write_text('#!/bin/bash\nprintf "%s\\0" "$@" > args\n')
                stub.chmod(0o755)
            env = {
                key: value
                for key, value in os.environ.items()
                if not key.startswith("GIT_")
            }
            env["PATH"] = f"{directory}:{env['PATH']}"
            result = subprocess.run(
                ["/bin/bash", "-eo", "pipefail", "-c", script],
                cwd=root,
                env=env,
                capture_output=True,
                check=False,
            )
            if fail:
                assert result.returncode != 0
                return
            assert result.returncode == 0, result.stderr
            args = root / "args"
            if names:
                assert args.read_bytes().split(b"\0")[:-1] == self.prefix[job] + [
                    os.fsencode("./" + name)
                    for name in sorted(names)
                    if name not in links + skipped
                ]
            else:
                assert not args.exists()

    prefix: ClassVar[dict[str, list[bytes]]] = {
        "shellcheck": [b"--from", b"shellcheck-py==0.12.0.1", b"shellcheck"],
        "prettier": [
            b"--yes",
            b"prettier@3.9.10",
            b"--check",
            b"--ignore-path",
            b".prettierignore",
        ],
    }

    def test_empty_and_failed_discovery(self) -> None:
        for job in self.prefix:
            for fail in (False, True):
                with self.subTest(job=job, fail=fail):
                    self.run_job(job, {}, fail=fail)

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
        for job, name in (("shellcheck", "link.sh"), ("prettier", "link.js")):
            with self.subTest(job=job):
                self.run_job(
                    job, {name: "target", "real" + name[4:]: ""}, links=(name,)
                )

    def test_web_paths(self) -> None:
        self.run_job(
            "prettier", {"--ignore-path=x.js": "", "!skip.ts": "", "two\nlines.vue": ""}
        )


if __name__ == "__main__":
    unittest.main()

import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import build_deploy_bundle as bundle


class DeploymentBundle(unittest.TestCase):
    def test_bundle_contains_exact_sources_and_valid_bash(self):
        artifact = bundle.build()
        self.assertEqual(artifact, bundle.build())
        subprocess.run(["bash", "-n"], input=artifact, check=True)
        marker = re.escape(bundle.DELIMITER)
        entries = re.findall(
            rb"^cat > (\S+) <<'" + marker + rb"'\n(.*?)^" + marker + rb"$",
            artifact, re.MULTILINE | re.DOTALL,
        )
        names = list(bundle.REQUIRED) + [n for n in bundle.OPTIONAL if (bundle.ROOT / n).is_file()]
        self.assertEqual([n.decode() for n, _ in entries], names)
        for name, content in entries:
            self.assertEqual(content, (bundle.ROOT / name.decode()).read_bytes(), name)

    def test_local_unpack_of_inert_fixture(self):
        # Use only inert fixture files here. No real setup script enters this test.
        with TemporaryDirectory() as temp:
            root = Path(temp)
            for name in bundle.REQUIRED:
                (root / name).write_bytes(b"exit 99\n# $HOME `pwd` \\ $(pwd)\n")
            (root / ".env_gpu").write_bytes(b"unlisted\n")
            out = root / "out"
            out.mkdir()
            artifact = bundle.build(root)
            self.assertNotIn(b"unlisted", artifact)
            subprocess.run(["bash", "-s", "--", "--unpack-only"], cwd=out,
                           input=artifact, stdout=subprocess.PIPE, check=True)
            self.assertEqual({p.name for p in out.iterdir()}, set(bundle.REQUIRED))
            for name in bundle.REQUIRED:
                self.assertEqual((out / name).read_bytes(), (root / name).read_bytes())
            self.assertTrue((out / "run_all.sh").stat().st_mode & 0o100)

    def test_fail_closed_on_missing_sources_symlinks_and_delimiter(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            first = root / bundle.REQUIRED[0]
            with self.assertRaisesRegex(ValueError, "regular source file"):
                bundle.build(root)
            first.symlink_to(bundle.ROOT / bundle.REQUIRED[0])
            with self.assertRaisesRegex(ValueError, "regular source file"):
                bundle.build(root)
            first.unlink()
            for data in (b"missing newline", bundle.DELIMITER + b"\n", b"binary\0\n"):
                first.write_bytes(data)
                with self.assertRaisesRegex(ValueError, "Cannot embed"):
                    bundle.build(root)

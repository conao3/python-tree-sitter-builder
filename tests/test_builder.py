import ctypes
import os
import shlex
import shutil
import subprocess
import sys
import sysconfig
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tree_sitter_builder.lib.main import build, build_library, library_path
from tree_sitter_builder.subr import git

PARSER = "int fixture_parser(void) { return 7; }\n"


def has_compiler(variable, default):
    command = shlex.split(
        os.environ.get(variable) or sysconfig.get_config_var(variable) or default
    )
    return os.name == "posix" and bool(command and shutil.which(command[0]))


HAVE_CC = has_compiler("CC", "cc")
HAVE_CXX = has_compiler("CXX", "c++")
HAVE_GIT = shutil.which("git") is not None


class BuilderTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.home = self.root / "home"
        self.home.mkdir()
        self.data = self.root / "test data"
        self.repos = self.data / "repos"
        self.env = {
            **os.environ,
            "HOME": str(self.home),
            "USERPROFILE": str(self.home),
            "GIT_ALLOW_PROTOCOL": "file",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
        }

    def cli(self, *args, custom_data=True):
        command = [sys.executable, "-m", "tree_sitter_builder"]
        if custom_data:
            command += ["--data-dir", self.data.name]
        return subprocess.run(
            [*command, *args],
            cwd=self.root,
            env=self.env,
            capture_output=True,
            text=True,
            check=False,
        )

    def assert_success(self, result):
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def write_parser(self, checkout, text=PARSER):
        src = checkout / "src"
        src.mkdir(parents=True, exist_ok=True)
        (src / "parser.c").write_text(text, encoding="utf-8")
        return src

    def git(self, cwd, *args):
        subprocess.run(
            ["git", *args], cwd=cwd, env=self.env, check=True, capture_output=True
        )

    def dist(self, repository):
        return Path(self.assert_success(self.cli("dist", repository)).strip())

    def test_module_help_and_required_operands(self):
        self.assertIn("--data-dir", self.assert_success(self.cli("--help")))
        for subcommand in ("dist", "remove"):
            with self.subTest(subcommand=subcommand):
                result = self.cli(subcommand)
                self.assertEqual(result.returncode, 2)
                self.assertIn("repository", result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_default_data_directory_is_unchanged(self):
        self.assertEqual(self.assert_success(self.cli("list", custom_data=False)), "")
        self.assertTrue(
            (self.home / ".cache" / "tree-sitter-builder" / "repos").is_dir()
        )
        self.assertFalse(self.data.exists())

    def test_list_sorted_and_ignores_unmanaged_entries(self):
        (self.repos / "z__git" / ".git").mkdir(parents=True)
        self.write_parser(self.repos / "a__manual")
        (self.repos / "empty").mkdir()
        (self.repos / "notes.txt").touch()
        self.assertEqual(self.assert_success(self.cli("list")), "a/manual\nz/git\n")
        self.assertEqual(
            list(git.iter_repositories(self.repos, git_only=True)),
            [self.repos / "z__git"],
        )

    def test_list_keeps_names_with_ambiguous_separators(self):
        self.write_parser(self.repos / "org__my__grammar")
        library = self.data / "build" / "org__my__grammar.so"
        library.parent.mkdir()
        library.touch()
        listed = self.assert_success(self.cli("list")).strip()
        self.assertEqual(listed, "org__my__grammar")
        self.assertEqual(self.dist(listed), library)

    def test_cli_import_defers_setuptools(self):
        code = (
            "import sys, tree_sitter_builder.__main__ as cli\n"
            "assert 'setuptools' not in sys.modules\n"
            "assert issubclass(cli.CCompilerError, Exception)\n"
            "assert issubclass(cli.DistutilsError, Exception)\n"
        )
        result = subprocess.run(
            [sys.executable, "-c", code],
            env=self.env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assert_success(result)

    def test_build_library_uses_patched_compiler(self):
        checkout = self.repos / "org__grammar"
        self.write_parser(checkout)
        with patch("tree_sitter_builder.lib.main.new_compiler") as new_compiler:
            new_compiler.return_value.compile.return_value = ["parser.o"]
            build_library(self.root / "grammar.so", checkout)
        new_compiler.return_value.link_shared_object.assert_called_once()

    def test_worktree_metadata_file_counts_as_git(self):
        checkout = self.repos / "example"
        checkout.mkdir(parents=True)
        (checkout / ".git").write_text("gitdir: elsewhere\n", encoding="utf-8")
        self.assertEqual(
            list(git.iter_repositories(self.repos, git_only=True)), [checkout]
        )

    def test_no_clone_missing_checkout_is_actionable(self):
        result = self.cli("build", "--no-clone", "org/missing")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Repository is not available locally: org/missing", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_no_repository_build_and_update_ignore_junk(self):
        self.repos.mkdir(parents=True)
        (self.repos / "notes.txt").touch()
        (self.repos / "not-a-checkout").mkdir()
        self.assert_success(self.cli("build"))
        self.assert_success(self.cli("update"))

    def test_missing_parser_reports_filename_and_keeps_library(self):
        checkout = self.repos / "org__missing"
        checkout.mkdir(parents=True)
        target = self.data / "build" / "org__missing.so"
        target.parent.mkdir()
        target.write_text("previous library", encoding="utf-8")
        result = self.cli("build", "--no-clone", "org/missing")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Tree-sitter parser source not found:", result.stderr)
        self.assertIn("parser.c", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(target.read_text(encoding="utf-8"), "previous library")
        self.assertEqual(list(target.parent.iterdir()), [target])

    def test_atomic_build_keeps_existing_library_on_link_failure(self):
        build_dir = self.data / "build"
        build_dir.mkdir(parents=True)
        target = library_path("org/parser", build_dir)
        target.write_bytes(b"previous library")

        def fail_after_writing(partial, repo_path):
            partial.write_bytes(b"incomplete library")
            raise OSError("link failed")

        with patch(
            "tree_sitter_builder.lib.main.build_library", side_effect=fail_after_writing
        ):
            with self.assertRaisesRegex(OSError, "link failed"):
                build("org/parser", self.repos, build_dir)
        self.assertEqual(target.read_bytes(), b"previous library")
        self.assertEqual(list(build_dir.iterdir()), [target])

    def test_dist_requires_a_file(self):
        (self.data / "build" / "org__grammar.so").mkdir(parents=True)
        result = self.cli("dist", "org/grammar")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Parser library not found:", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_remove_clears_checkout_and_library_and_is_idempotent(self):
        checkout = self.repos / "org__grammar"
        self.write_parser(checkout)
        library = self.data / "build" / "org__grammar.so"
        library.parent.mkdir()
        library.touch()
        other = library.with_name("other.so")
        other.touch()
        self.assert_success(self.cli("remove", "org/grammar"))
        self.assertFalse(checkout.exists())
        self.assertFalse(library.exists())
        self.assertTrue(other.is_file())
        self.assert_success(self.cli("remove", "org/grammar"))

    def test_clean_preserves_checkouts(self):
        checkout = self.repos / "org__grammar"
        self.write_parser(checkout)
        library = self.data / "build" / "org__grammar.so"
        library.parent.mkdir()
        library.touch()
        self.assert_success(self.cli("clean"))
        self.assertTrue(checkout.is_dir())
        self.assertEqual(list(library.parent.iterdir()), [])

    @unittest.skipUnless(HAVE_CC, "requires a C compiler on POSIX")
    def test_build_all_with_c_external_scanner(self):
        src = self.write_parser(
            self.repos / "org__grammar",
            (
                '#include "grammar.h"\n'
                "int fixture_parser(void) { return fixture_scanner(); }\n"
            ),
        )
        (src / "grammar.h").write_text("int fixture_scanner(void);\n", encoding="utf-8")
        (src / "scanner.c").write_text(
            "int fixture_scanner(void) { return 29; }\n", encoding="utf-8"
        )
        (self.repos / "notes.txt").touch()
        self.assert_success(self.cli("build"))
        library = self.dist("org/grammar")
        self.assertEqual(library, self.data / "build" / "org__grammar.so")
        self.assertEqual(ctypes.CDLL(str(library)).fixture_parser(), 29)

    @unittest.skipUnless(HAVE_CC, "requires a C compiler on POSIX")
    def test_compile_failure_is_logged_without_traceback(self):
        self.write_parser(self.repos / "org__broken", "not C source\n")
        for args in (("build",), ("build", "--no-clone", "org/broken")):
            with self.subTest(args=args):
                result = self.cli(*args)
                self.assertEqual(result.returncode, 1)
                self.assertIn("[ERROR]", result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    @unittest.skipUnless(HAVE_CC and HAVE_CXX, "requires C and C++ compilers on POSIX")
    def test_cpp_scanner_extensions(self):
        for ext in ("cc", "cpp", "cxx"):
            with self.subTest(ext=ext):
                repo = f"org/grammar-{ext}"
                src = self.write_parser(
                    self.repos / git.get_repo_name(repo),
                    (
                        "int fixture_scanner(void);\n"
                        "int fixture_parser(void) { return fixture_scanner(); }\n"
                    ),
                )
                (src / f"scanner.{ext}").write_text(
                    "#include <string>\n"
                    'extern "C" int fixture_scanner(void) {\n'
                    '    return std::stoi(std::string("42"));\n'
                    "}\n",
                    encoding="utf-8",
                )
                self.assert_success(self.cli("build", "--no-clone", repo))
                self.assertEqual(ctypes.CDLL(str(self.dist(repo))).fixture_parser(), 42)

    @unittest.skipUnless(HAVE_CC and HAVE_GIT, "requires Git and a C compiler on POSIX")
    def test_local_git_clone_update_and_rebuild(self):
        origin = self.root / "origin.git"
        origin.mkdir()
        self.git(origin, "init", "--quiet")
        self.git(origin, "config", "user.name", "Test Fixture")
        self.git(origin, "config", "user.email", "fixture@example.invalid")
        self.write_parser(origin)
        self.git(origin, "add", "src/parser.c")
        self.git(origin, "commit", "--quiet", "-m", "Add fixture parser")

        repository = origin.as_uri()
        self.assert_success(self.cli("build", repository))
        target = self.dist(repository)
        original_bytes = target.read_bytes()

        self.write_parser(origin, "int fixture_parser(void) { return 13; }\n")
        self.git(origin, "commit", "--quiet", "-am", "Update fixture parser")
        self.assert_success(self.cli("update"))
        self.assert_success(self.cli("build", "--no-clone", repository))
        self.assertNotEqual(target.read_bytes(), original_bytes)
        self.assertEqual(ctypes.CDLL(str(target)).fixture_parser(), 13)

        self.assert_success(self.cli("remove", repository))
        self.assertFalse(target.exists())
        self.assertFalse((self.repos / git.get_repo_name(repository)).exists())


class RepositoryNameTests(unittest.TestCase):
    def test_existing_checkout_names(self):
        examples = {
            "org/grammar": "org__grammar",
            "org__grammar": "org__grammar",
            "https://github.com/org/grammar.git": "github.com__org__grammar",
            "ssh://git@example.org:22/org/grammar.git": "git@example.org__22__org__grammar",
        }
        for selector, expected in examples.items():
            with self.subTest(selector=selector):
                self.assertEqual(git.get_repo_name(selector), expected)

    def test_url_names_strip_only_git_suffix(self):
        examples = {
            "https://example.org/org/grammar.one": "example.org__org__grammar.one",
            "https://example.org/org/grammar.two.git": "example.org__org__grammar.two",
        }
        for selector, expected in examples.items():
            with self.subTest(selector=selector):
                self.assertEqual(git.get_repo_name(selector), expected)

    def test_reject_unusable_names(self):
        for selector in ("", " ", ".", "..", "https://"):
            with self.subTest(selector=selector):
                with self.assertRaises(ValueError):
                    git.get_repo_name(selector)

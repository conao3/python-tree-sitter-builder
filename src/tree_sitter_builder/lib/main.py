import importlib
import logging
import pathlib
import sys
import tempfile

from .. import subr

logger = logging.getLogger(__name__)

# Resolved on first use: importing setuptools is slow, and only builds need it.
_COMPILER_MODULES = {
    "new_compiler": "setuptools._distutils.ccompiler",
    "customize_compiler": "setuptools._distutils.sysconfig",
    "UnixCCompiler": "setuptools._distutils.unixccompiler",
}


def __getattr__(name: str):
    if name in _COMPILER_MODULES:
        return getattr(importlib.import_module(_COMPILER_MODULES[name]), name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def build_library(output_path: pathlib.Path, repo_path: pathlib.Path):
    src_path = repo_path / "src"
    parser = src_path / "parser.c"
    if not parser.is_file():
        raise FileNotFoundError(f"Tree-sitter parser source not found: {parser}")

    # Keep the established .cc then .c precedence before trying other suffixes.
    scanner = next(
        (
            src_path / name
            for name in ("scanner.cc", "scanner.c", "scanner.cpp", "scanner.cxx")
            if (src_path / name).is_file()
        ),
        None,
    )
    source_paths = [parser] if scanner is None else [parser, scanner]
    cpp = scanner is not None and scanner.suffix != ".c"

    # Look up through the module so that patched compiler symbols are honored.
    this = sys.modules[__name__]
    compiler = this.new_compiler()
    unix_compiler = isinstance(compiler, this.UnixCCompiler)
    if unix_compiler:
        this.customize_compiler(compiler)

    with tempfile.TemporaryDirectory(suffix="tree_sitter_language") as out_dir:
        object_paths = []
        for source_path in source_paths:
            flags = None
            if unix_compiler:
                flags = ["-fPIC"]
                if source_path.suffix == ".c":
                    flags.append("-std=c11")
            object_paths.extend(
                compiler.compile(
                    [str(source_path)],
                    output_dir=out_dir,
                    include_dirs=[str(src_path)],
                    extra_postargs=flags,
                )
            )
        compiler.link_shared_object(
            object_paths,
            str(output_path),
            target_lang="c++" if cpp else "c",
        )


def library_path(repository: str, build_dir: pathlib.Path) -> pathlib.Path:
    return build_dir / (subr.git.get_repo_name(repository) + ".so")


def build(repository: str, repo_dir: pathlib.Path, build_dir: pathlib.Path):
    clone_dir_name = subr.git.get_repo_name(repository)
    target_file = library_path(repository, build_dir)
    logger.info("Build tree-sitter module: %s", target_file)

    # Keep an existing library until the replacement is linked successfully.
    with tempfile.TemporaryDirectory(prefix=".build-", dir=build_dir) as temp_dir:
        pending_file = pathlib.Path(temp_dir) / target_file.name
        build_library(pending_file, repo_dir / clone_dir_name)
        pending_file.replace(target_file)

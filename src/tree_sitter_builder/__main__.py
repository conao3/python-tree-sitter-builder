import argparse
import logging
import logging.config
import pathlib
import shutil
import subprocess

import yaml

from . import lib, subr

logger = logging.getLogger("tree_sitter_builder.cli")


def __getattr__(name: str):
    # Importing setuptools dominates startup, and only builds need it.
    if name in {"CCompilerError", "DistutilsError"}:
        from setuptools._distutils import errors

        return getattr(errors, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def _data_dir(args: argparse.Namespace) -> pathlib.Path:
    return lib.dir.get_data_dir(getattr(args, "data_dir", None))


def main_build(args: argparse.Namespace):
    data_dir = _data_dir(args)
    repo_dir = lib.dir.get_repo_dir(data_dir)
    build_dir = lib.dir.get_build_dir(data_dir)

    if args.repository is not None:
        clone_dir_name = subr.git.get_repo_name(args.repository)
        if getattr(args, "no_clone", False):
            if not (repo_dir / clone_dir_name).is_dir():
                raise FileNotFoundError(
                    f"Repository is not available locally: {args.repository}"
                )
        else:
            subr.git.clone(
                url=subr.git.get_repo_url(args.repository),
                dir=repo_dir,
                name=clone_dir_name,
            )
        lib.main.build(args.repository, repo_dir, build_dir)
        return

    for repository in subr.git.iter_repositories(repo_dir):
        lib.main.build(repository.name, repo_dir, build_dir)


def main_dist(args: argparse.Namespace):
    build_dir = lib.dir.get_build_dir(_data_dir(args))
    target_file = lib.main.library_path(args.repository, build_dir)
    if not target_file.is_file():
        raise FileNotFoundError(f"Parser library not found: {target_file}")

    print(target_file)


def main_update(args: argparse.Namespace):
    repo_dir = lib.dir.get_repo_dir(_data_dir(args))
    for repository in subr.git.iter_repositories(repo_dir, git_only=True):
        subr.git.pull(repo_dir, repository.name)


def main_list(args: argparse.Namespace):
    repo_dir = lib.dir.get_repo_dir(_data_dir(args))
    for repository in subr.git.iter_repositories(repo_dir):
        name = repository.name
        # Several separators cannot be decoded reliably; the name itself is a selector.
        print(name.replace("__", "/") if name.count("__") == 1 else name)


def main_remove(args: argparse.Namespace):
    data_dir = _data_dir(args)
    repo_dir = lib.dir.get_repo_dir(data_dir)
    build_dir = lib.dir.get_build_dir(data_dir)
    checkout = repo_dir / subr.git.get_repo_name(args.repository)

    logger.info("Remove repository: %s", checkout)
    if not checkout.is_symlink() and checkout.is_dir():
        shutil.rmtree(checkout)
    else:
        checkout.unlink(missing_ok=True)
    lib.main.library_path(args.repository, build_dir).unlink(missing_ok=True)


def main_clean(args: argparse.Namespace):
    build_dir = lib.dir.get_build_dir(_data_dir(args))
    logger.info("Clean build directory: %s", build_dir)
    shutil.rmtree(build_dir)
    build_dir.mkdir()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--data-dir",
        type=pathlib.Path,
        metavar="PATH",
        help="Directory for checkouts and builds (default: ~/.cache/tree-sitter-builder).",
    )
    subparsers = parser.add_subparsers(dest="command")
    repository_help = "GitHub owner/repository or a full Git URL."

    parser_build = subparsers.add_parser("build", help="Build a tree-sitter parser.")
    parser_build.add_argument("repository", help=repository_help, nargs="?")
    parser_build.add_argument(
        "--no-clone", action="store_true", help="Only build existing local checkouts."
    )
    parser_build.set_defaults(handler=main_build)

    parser_dist = subparsers.add_parser("dist", help="Print a built parser's path.")
    parser_dist.add_argument("repository", help=repository_help)
    parser_dist.set_defaults(handler=main_dist)

    parser_update = subparsers.add_parser("update", help="Update Git checkouts.")
    parser_update.set_defaults(handler=main_update)

    parser_list = subparsers.add_parser("list", help="List managed repositories.")
    parser_list.set_defaults(handler=main_list)

    parser_remove = subparsers.add_parser(
        "remove", help="Remove a checkout and its built parser."
    )
    parser_remove.add_argument("repository", help=repository_help)
    parser_remove.set_defaults(handler=main_remove)

    parser_clean = subparsers.add_parser("clean", help="Remove all built parsers.")
    parser_clean.set_defaults(handler=main_clean)

    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        parser.exit(1)

    return args


def main(argv: list[str] | None = None):
    args = parse_args(argv)
    with (
        pathlib.Path(__file__).with_name("logging.conf.yml").open(encoding="utf-8") as f
    ):
        logging.config.dictConfig(yaml.safe_load(f))

    try:
        args.handler(args)
    except (OSError, ValueError, subprocess.CalledProcessError) as e:
        logger.error("%s", e)
        raise SystemExit(1) from None
    except Exception as e:
        from setuptools._distutils.errors import CCompilerError, DistutilsError

        if not isinstance(e, (CCompilerError, DistutilsError)):
            raise
        logger.error("%s", e)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()

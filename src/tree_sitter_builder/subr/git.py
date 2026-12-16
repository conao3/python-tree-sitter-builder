import logging
import pathlib
import re
import subprocess
from collections.abc import Iterator

logger = logging.getLogger(__name__)


def get_repo_url(repository: str) -> str:
    if "://" in repository:
        return repository

    return f"https://github.com/{repository}.git"


def get_repo_name(repository: str) -> str:
    if (
        not repository.strip()
        or "\\" in repository
        or any(ord(c) < 32 for c in repository)
    ):
        raise ValueError("Invalid repository name")

    if "://" in repository:
        match = re.search(r"://(.*?)(?:\.[^/.]*)?$", repository)
        if match is None or not match.group(1):
            raise ValueError("Invalid repository URL")
        repository = match.group(1)

    name = repository.replace("/", "__").replace(":", "__")
    if name in {".", ".."}:
        raise ValueError("Invalid repository name")

    return name


def iter_repositories(
    dir: pathlib.Path, *, git_only: bool = False
) -> Iterator[pathlib.Path]:
    """Yield managed checkouts in name order, skipping stray files and folders."""
    for checkout in sorted(dir.iterdir()):
        if not checkout.is_dir():
            continue
        git_metadata = checkout / ".git"
        if git_metadata.is_dir() or git_metadata.is_file():
            yield checkout
        elif not git_only and (checkout / "src" / "parser.c").is_file():
            yield checkout


def clone(url: str, dir: pathlib.Path, name: str):
    checkout = dir / name
    if checkout.is_dir():
        return
    if checkout.exists() or checkout.is_symlink():
        raise FileExistsError(f"Checkout path is not a directory: {checkout}")

    logger.info("Clone to %s", checkout)
    subprocess.run(["git", "clone", "--", url, name], cwd=dir, check=True)


def pull(dir: pathlib.Path, name: str):
    logger.info("Pull %s", dir / name)
    subprocess.run(["git", "pull"], cwd=dir / name, check=True)

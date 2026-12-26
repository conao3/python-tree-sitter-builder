<p align="center"><img src="docs/assets/banner.png" alt="tree-sitter-builder: Clone, build and manage tree-sitter parsers from the command line" width="880"></p>

<p align="center"><strong>Clone, build and manage tree-sitter parsers from the command line</strong></p>

<p align="center"><a href="https://github.com/conao3/python-tree-sitter-builder/stargazers"><img src="https://img.shields.io/github/stars/conao3/python-tree-sitter-builder?style=flat" alt="GitHub stars"></a></p>

<p align="center"><a href="#installation">Installation</a> | <a href="#usage">Usage</a> | <a href="#license">License</a></p>

<h1>tree-sitter-builder</h1>

A CLI tool to clone, build, and manage tree-sitter language parsers.

## Features

- Clone tree-sitter grammar repositories from GitHub or any Git URL
- Build parser shared libraries automatically
- Manage multiple grammars with simple commands
- Keep separate sets of checkouts and parsers in configurable data directories

## Requirements

- Python 3.11 or newer
- Git for cloning or updating checkouts
- A C compiler, and a C++ compiler for grammars with a C++ scanner

## Installation

Using [pipx](https://pypa.github.io/pipx/) (recommended):

```bash
pipx install tree-sitter-builder
```

Using pip:

```bash
pip install tree-sitter-builder
```

## Usage

### Build a parser

Clone a repository and build the tree-sitter language parser:

```bash
tree-sitter-builder build conao3/tree-sitter-sql
```

You can also specify a full Git URL:

```bash
tree-sitter-builder build https://github.com/tree-sitter/tree-sitter-python
```

Checkouts live in `~/.cache/tree-sitter-builder/repos/` by default.
Built libraries go in the sibling `build/` directory.
The checkout must include generated `src/parser.c`;
this tool compiles the generated source rather than running Tree-sitter’s generator.

To rebuild all existing parsers:

```bash
tree-sitter-builder build
```

To build a specific existing checkout without cloning or contacting its remote:

```bash
tree-sitter-builder build --no-clone conao3/tree-sitter-sql
```

A failed rebuild leaves the previous shared library in place.

### Use a separate data directory

Place `--data-dir PATH` before the subcommand to select another location.
Pass the same directory to each command that should use those checkouts and builds:

```bash
tree-sitter-builder --data-dir ./grammars build conao3/tree-sitter-sql
tree-sitter-builder --data-dir ./grammars dist conao3/tree-sitter-sql
```

### Get parser path

Retrieve the path to the built shared library:

```bash
tree-sitter-builder dist conao3/tree-sitter-sql
# Output: /home/user/.cache/tree-sitter-builder/build/conao3__tree-sitter-sql.so
```

### Update repositories

Pull the latest changes for all cloned repositories:

```bash
tree-sitter-builder update
```

### List repositories

Show all managed repositories:

```bash
tree-sitter-builder list
```

Checkout names with more than one `__` are printed unchanged, since the original
spelling is ambiguous. Other commands accept either form.

### Remove a repository

Delete a specific repository and its build artifacts:

```bash
tree-sitter-builder remove conao3/tree-sitter-sql
```

### Clean build files

Remove all built shared libraries:

```bash
tree-sitter-builder clean
```

You can also run the same CLI with `python -m tree_sitter_builder`.

## Development

With the project installed, run the test suite with:

```bash
python -m unittest discover -s tests -v
```

The tests use local Git and compiler fixtures; they do not fetch remote repositories.

## License

Apache-2.0

# Contributing to pydaraja

Thank you for showing interest to contribute to this project. Your contribution would be greatly appreciated.

## Description
This project's objective is to provide an intuitive way for python users to interact with Daraja Mpesa API to handle payments.

## Getting started
1. Fork the repo
2. Clone your repo
3. Create a branch for your changes
4. Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then run `uv sync`. It installs Python if needed, and everything else into `.venv`.

Run `make` to format, lint, type check and test. The `make` commands use uv, so you don't need to activate `.venv`.

To add a dependency, run `uv add <package>` if pydaraja's users need it, or `uv add --dev <package>` if only contributors do. Commit `uv.lock` with your change.

N/B -> Don't start developing from the main branch.

## Commits
Ensure your commit messages are clear and descriptive.

Examples:
```
git commit -m "feat: add api throttling"
git commit -m "fix: add ..."
```

## Branches
Ensure your branch name is clear, descriptive and meaningful

Examples:
```
git branch feature/issue-4/add-pagination
git branch bugfix/issue-8/<description>
```

## Tests
Run `make test`. It fails if any code in `pydaraja` isn't covered by a test, so add tests with your change.

## Releases
The package version comes from the git tag, so there is no version number to edit. Maintainers release with a script, which needs the [GitHub CLI](https://cli.github.com):

```
scripts/release.sh
```

1. The script pulls the latest `main` and suggests a version, or lets you enter one. It then updates `CHANGELOG.md` on a branch named after the tag, such as `v1.2.3`, and opens a pull request titled `Release v1.2.3 (merging publishes to PyPI)`.
2. Check the changelog and CI, then merge the pull request. **Merging publishes the release:** GitHub Actions runs the checks again, uploads the package to PyPI, creates the tag and GitHub release, and deletes the branch.

PyPI never accepts the same version twice. If publishing fails, fix the cause and rerun the failed jobs in the Actions tab.

Add `--dry-run` to see what it would do without changing anything.

The suggestion comes from commit messages: `feat:` raises the minor version, and `feat!:` or a `BREAKING CHANGE:` line raises the major version. Anything else raises the patch version.

## Issues
Ensure to search existing issues before opening new ones.

Include guidelines on reporting bugs, requesting new features or suggesting improvements.

## Style guide
This project follows the [PEP8](https://peps.python.org/pep-0008/) style guide.

Ensure your code adheres to the PEP8 style guide

## Code of Conduct
Refer [CODE_OF_CONDUCT.md](https://github.com/raykipkorir/pydaraja/blob/main/CODE_OF_CONDUCT.md)

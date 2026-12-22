#!/usr/bin/env bash
#
# Prepare a pydaraja release.
#
# Pulls main, suggests a version, updates CHANGELOG.md on a branch named after
# the tag, and opens a pull request. Merging that pull request publishes the
# release: see .github/workflows/python-publish.yml.
#
# Use --dry-run to see what it would do.

set -euo pipefail

MARKER='<!-- insertion marker -->'
DRY_RUN=false
TMP=''

die() {
    echo "Error: $*" >&2
    exit 1
}

usage() {
    echo "Usage: scripts/release.sh [--dry-run]"
}

# succeeds if version $1 is higher than version $2 (without the leading v)
is_higher() {
    local a1 a2 a3 b1 b2 b3
    IFS=. read -r a1 a2 a3 <<<"$1"
    IFS=. read -r b1 b2 b3 <<<"$2"
    ((a1 != b1)) && { ((a1 > b1)); return; }
    ((a2 != b2)) && { ((a2 > b2)); return; }
    ((a3 > b3))
}

# sort the commits since tag $1 into one file per changelog section
collect_commits() {
    local pattern='^([a-z]+)(\([^)]*\))?(!)?: (.+)$'
    local short full subject type breaking text section
    while IFS=$'\t' read -r short full subject; do
        type='' breaking='' text="$subject"
        if [[ $subject =~ $pattern ]]; then
            type="${BASH_REMATCH[1]}"
            breaking="${BASH_REMATCH[3]}"
            text="${BASH_REMATCH[4]}"
        fi
        [[ $subject == "chore: release v"* || $subject == "Release v"* ]] && continue
        if git log -1 --format=%b "$full" | grep -E '^BREAKING[ -]CHANGE:' >/dev/null; then
            breaking='!'
        fi
        case "$type" in
            feat) section=2-Features ;;
            fix) section=3-Bug\ Fixes ;;
            perf) section=4-Performance ;;
            refactor) section=5-Code\ Refactoring ;;
            docs) section=6-Docs ;;
            test) section=7-Tests ;;
            build | ci | deps | chore) section=8-Build\ and\ Chores ;;
            *) section=9-Other\ Changes ;;
        esac
        [[ -n $breaking ]] && section=1-Breaking\ Changes
        echo "- $text ([$short]($REPO_URL/commit/$full))" >>"$TMP/sections/$section"
    done < <(git log --no-merges --format='%h%x09%H%x09%s' "$1..origin/main")
}

suggest_version() {
    local major minor patch
    IFS=. read -r major minor patch <<<"$1"
    if [[ -f "$TMP/sections/1-Breaking Changes" ]]; then
        echo "$((major + 1)).0.0"
    elif [[ -f "$TMP/sections/2-Features" ]]; then
        echo "$major.$((minor + 1)).0"
    else
        echo "$major.$minor.$((patch + 1))"
    fi
}

write_entry() {
    local tag="$1" last_tag="$2" file name
    echo "## [$tag]($REPO_URL/releases/tag/$tag) - $(date +%Y-%m-%d)"
    echo
    echo "<small>[Compare with $last_tag]($REPO_URL/compare/$last_tag...$tag)</small>"
    echo
    for file in "$TMP"/sections/*; do
        name="$(basename "$file")"
        echo "### ${name#*-}"
        echo
        cat "$file"
        echo
    done
}

prepare_release() {
    local last_tag="$1" last="${1#v}" suggested version tag answer url

    mkdir "$TMP/sections"
    collect_commits "$last_tag"
    [[ -n "$(ls "$TMP/sections")" ]] || die "Nothing to release since $last_tag."

    echo "Changes since $last_tag:"
    git log --no-merges --format='  %h %s' "$last_tag..origin/main"
    echo
    if [[ ! -f "$TMP/sections/1-Breaking Changes" ]]; then
        echo "No commit is marked as breaking (feat!: or BREAKING CHANGE:)."
        echo "If something here breaks existing apps, enter the next major version."
        echo
    fi

    suggested="$(suggest_version "$last")"
    read -r -p "Version to release [v$suggested]: " version
    version="${version:-$suggested}"
    version="${version#v}"
    [[ $version =~ ^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$ ]] ||
        die "'$version' is not a version like 1.2.3."
    is_higher "$version" "$last" || die "v$version is not higher than $last_tag."
    tag="v$version"

    write_entry "$tag" "$last_tag" >"$TMP/entry.md"
    echo
    cat "$TMP/entry.md"

    if $DRY_RUN; then
        echo "Dry run: would add this to CHANGELOG.md and open a pull request from branch $tag."
        return
    fi

    if git show-ref --verify --quiet "refs/heads/$tag" ||
        [[ -n "$(git ls-remote origin "refs/heads/$tag")" ]]; then
        die "Branch $tag already exists. Delete it if it's left over from an earlier try."
    fi

    read -r -p "Edit this entry first? [y/N]: " answer
    if [[ $answer == [yY]* ]]; then
        ${VISUAL:-${EDITOR:-vi}} "$TMP/entry.md"
        grep -F "## [$tag]" "$TMP/entry.md" >/dev/null ||
            die "The entry must keep its '## [$tag]' heading."
    fi

    read -r -p "Push branch $tag and open a pull request? [y/N]: " answer
    [[ $answer == [yY]* ]] || die "Stopped. Nothing was changed."

    git switch --quiet -c "$tag"
    awk -v marker="$MARKER" -v entry="$TMP/entry.md" '
        { print }
        $0 == marker { while ((getline line < entry) > 0) print line }
    ' CHANGELOG.md >"$TMP/CHANGELOG.md"
    grep -F "## [$tag]" "$TMP/CHANGELOG.md" >/dev/null ||
        die "CHANGELOG.md has no '$MARKER' line. You are now on branch $tag."
    cat "$TMP/CHANGELOG.md" >CHANGELOG.md
    git add CHANGELOG.md
    git commit --quiet -m "chore: release $tag"
    git push --quiet -u origin "refs/heads/$tag"
    {
        echo "**Merging this publishes $tag to PyPI.**"
        echo
        sed 1d "$TMP/entry.md"
    } >"$TMP/body.md"
    url="$(gh pr create --base main --head "$tag" \
        --title "Release $tag (merging publishes to PyPI)" --body-file "$TMP/body.md")"
    git switch --quiet main

    echo
    echo "Opened $url"
    echo "Merging it publishes $tag to PyPI, so check the changelog and CI first."
}

main() {
    local arg last_tag newest open_pr
    for arg in "$@"; do
        case "$arg" in
            --dry-run) DRY_RUN=true ;;
            -h | --help) usage; exit 0 ;;
            *) usage >&2; exit 2 ;;
        esac
    done

    command -v gh >/dev/null || die "Install the GitHub CLI first: https://cli.github.com"
    cd "$(git rev-parse --show-toplevel)"
    $DRY_RUN || [[ -z "$(git status --porcelain)" ]] ||
        die "Commit or stash your changes first."

    TMP="$(mktemp -d)"
    trap 'rm -rf "$TMP"' EXIT

    REPO_URL="$(gh repo view --json url --jq .url)"
    git fetch --quiet --tags origin
    if ! $DRY_RUN; then
        git switch --quiet main
        git pull --quiet --ff-only origin main || die "Could not update main."
        [[ "$(git rev-parse main)" == "$(git rev-parse origin/main)" ]] ||
            die "Your main has commits that are not on GitHub."
    fi

    open_pr="$(gh pr list --state open --base main --json url,headRefName \
        --jq '[.[] | select(.headRefName | test("^v[0-9]+[.][0-9]+[.][0-9]+$"))][0].url // ""')"
    [[ -z $open_pr ]] || die "A release pull request is already open: $open_pr"

    last_tag="$(git describe --tags --abbrev=0 --match 'v[0-9]*.[0-9]*.[0-9]*' origin/main)"
    git show origin/main:CHANGELOG.md >"$TMP/main-changelog.md"
    newest="$(sed -n 's/^## \[\(v[0-9][0-9.]*\)\].*/\1/p' "$TMP/main-changelog.md" | sed -n 1p)"

    if [[ -n $newest ]] && is_higher "${newest#v}" "${last_tag#v}"; then
        die "$newest is in CHANGELOG.md but has no tag. Check $REPO_URL/actions for its publish run."
    fi
    prepare_release "$last_tag"
}

# everything is in functions so that switching branches can't change the script mid-run
main "$@"
exit

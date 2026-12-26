# Disposable Git LFS validation on Apple Silicon

Prepare the client in a **separate prerequisite step**, before starting a disposable fixture on macOS arm64. This is not an ingestion step or permission to install software. Use a fresh directory under the validation task's own temporary folder, never under the cache, personal workspace or a downloaded repository. Do not adopt a binary or expected hash supplied by a repository under analysis.

## Prepare the client

The [official Git LFS v3.8.1 release](https://github.com/git-lfs/git-lfs/releases/tag/v3.8.1) publishes the SHA-256 below for its Apple Silicon ZIP. The [release API](https://api.github.com/repos/git-lfs/git-lfs/releases/tags/v3.8.1) lists the same digest. Pin both the version and digest; stop if the release is unavailable, fails verification, is no longer appropriate, or the platform does not match. Review upstream before replacing the pin; do not silently use `latest` or another binary.

Set `TASK_TEMP` to the absolute path of the current validation task's assigned temporary folder. Run this block in a shell. Keep `LFS_FIXTURE` for the later fixture run.

```sh
LFS_FIXTURE=$(mktemp -d "${TASK_TEMP:?Set TASK_TEMP to the task temporary folder}/git-lfs-fixture.XXXXXXXX") &&
/bin/sh -eu -s "$LFS_FIXTURE" <<'PREPARE'
root=$1
if [ "$(/usr/bin/uname -sm)" != 'Darwin arm64' ]; then
    printf '%s\n' 'This release pin requires Apple Silicon macOS.' >&2
    exit 1
fi
asset=git-lfs-darwin-arm64-v3.8.1.zip
sha256=0ba10e897e0496412cd86eacaed4ed554c97ddc29bc5c709d28faa5eaaa2222c
mkdir -m 700 "$root/bin" "$root/home"
cd "$root"
trap 'rm -f -- "$asset"' EXIT
/usr/bin/env -i HOME="$root/home" PATH=/usr/bin:/bin /usr/bin/curl -q \
    --proto '=https' --proto-redir '=https' --max-redirs 3 \
    --max-time 45 --max-filesize 6000000 -fsSL -o "$asset" \
    "https://github.com/git-lfs/git-lfs/releases/download/v3.8.1/$asset"
printf '%s  %s\n' "$sha256" "$asset" | /usr/bin/shasum -a 256 -c
/usr/bin/env -i PATH=/usr/bin:/bin /usr/bin/unzip -p \
    "$asset" git-lfs-3.8.1/git-lfs > bin/git-lfs.new
chmod 700 bin/git-lfs.new
/usr/bin/env -i HOME="$root/home" PATH=/usr/bin:/bin ./bin/git-lfs.new version
mv bin/git-lfs.new bin/git-lfs
PREPARE
```

Only the verified `git-lfs` executable is staged. Do not run the archive's installer, `git lfs install`, a package manager, or change shell profiles, Git defaults, or platform security settings. If preparation fails, discard the scratch directory and report LFS unavailable for that run; do not fall back to installation or an ingestion-time download.

## Validate retrieval separately

Use only the client prepared above. This fixture uses a synthetic payload and Git LFS's built-in `file://` transport. It makes no external Git or LFS requests. Run it once per fresh fixture directory, in the shell that holds `LFS_FIXTURE`:

```sh
/bin/sh -eu -s "${LFS_FIXTURE:?Prepare the client first}" <<'LAUNCH'
root=$1
if [ ! -x "$root/bin/git-lfs" ]; then
    printf '%s\n' 'No prepared Git LFS client; fixture not run.' >&2
    exit 1
fi
git_path=$(command -v git)
case "$git_path" in
    /*) ;;
    *) printf '%s\n' 'A trusted Git executable is required.' >&2; exit 1 ;;
esac
/usr/bin/env -i PATH="$root/bin:${git_path%/*}:/usr/bin:/bin" \
    HOME="$root/home" XDG_CONFIG_HOME="$root/home" LC_ALL=C \
    GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 \
    GIT_ATTR_NOSYSTEM=1 GIT_TERMINAL_PROMPT=0 GIT_ALLOW_PROTOCOL=file \
    /bin/sh -eu -s "$root" <<'FIXTURE'
root=$1
remote="file://$root/remote.git"
git lfs version
git init -q --bare --initial-branch=main --template= "$root/remote.git"
git init -q --initial-branch=main --template= "$root/producer"
cd "$root/producer"
printf 'Disposable repository ingest LFS fixture\n' > "$root/payload"
printf 'sample.bin filter=lfs diff=lfs merge=lfs -text\n' > .gitattributes
git lfs clean -- sample.bin < "$root/payload" > sample.bin
oid=$(shasum -a 256 < "$root/payload" | cut -d ' ' -f 1)
size=$(wc -c < "$root/payload" | tr -d '[:space:]')
printf 'version https://git-lfs.github.com/spec/v1\noid sha256:%s\nsize %s\n' \
    "$oid" "$size" > "$root/expected.pointer"
cmp "$root/expected.pointer" sample.bin
git add -- .gitattributes sample.bin
git -c user.name='LFS fixture' -c user.email='lfs-fixture@example.invalid' \
    -c commit.gpgsign=false commit -qm 'Add fixture pointer'
rev=$(git rev-parse HEAD)
git remote add origin "$remote"
git -c core.hooksPath=/dev/null push -q origin main

cd "$root"
git clone -q --no-checkout --no-local --template= -- "$remote" consumer
cd consumer
[ "$(git rev-parse HEAD)" = "$rev" ]
git show "$rev:sample.bin" > "$root/consumer.pointer"
cmp "$root/expected.pointer" "$root/consumer.pointer"
object=".git/lfs/objects/$(printf '%.2s' "$oid")/$(printf '%s' "$oid" | cut -c 3-4)/$oid"
[ ! -e "$object" ]
if git lfs fetch origin "$rev" > "$root/missing.log" 2>&1; then
    printf '%s\n' 'Fetch unexpectedly succeeded before the remote had the object.' >&2
    exit 1
fi
grep -F "remote missing object $oid" "$root/missing.log" >/dev/null
[ ! -e "$object" ]
printf '%s\n' 'Confirmed fetch reports the missing object and leaves the consumer empty.'
git -C "$root/producer" lfs push --object-id origin "$oid"
git lfs fetch origin "$rev"
[ -f "$object" ]
[ "$(shasum -a 256 < "$object" | cut -d ' ' -f 1)" = "$oid" ]
[ "$(wc -c < "$object" | tr -d '[:space:]')" = "$size" ]
cmp "$root/payload" "$object"
printf 'Fetched and verified %s bytes, SHA-256 %s, from commit %s.\n' "$size" "$oid" "$rev"
FIXTURE
LAUNCH
```

## Clean up

After recording the result, delete the exact directory created by `mktemp` above, whether the test passed or failed. Do not retain or share the binary between tasks.

```sh
case ${LFS_FIXTURE-} in
    "${TASK_TEMP:?}"/git-lfs-fixture.*)
        rm -rf -- "$LFS_FIXTURE" && unset LFS_FIXTURE ;;
    *) printf '%s\n' 'No fixture directory to remove.' >&2 ;;
esac
```

The result proves local retrieval from a fresh clone of a pinned commit, not GitHub-hosted HTTPS transport, private repository access or adoption of the skill by a fresh agent session.

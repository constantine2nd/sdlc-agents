#!/usr/bin/env bash
# mms-api-check: compare an OpenAPI contract between two versions of the code and report breaking changes.
#
# Usage: api-check.sh [base-ref] [--from-code] [--runs N] [--fresh] [--keep-checkouts] [--no-generate] [--full]
#
# Default mode:
#   base = the spec file committed on base-ref (default: upstream/<default> in a fork, else origin/<default>),
#   head = the spec regenerated from the current working tree (flags a stale committed spec).
#
# --from-code [base-ref]  (base-ref default: HEAD)
#   Both sides are generated from code, the same way, in fresh isolated checkouts:
#     1. the current working tree (uncommitted + untracked, non-ignored files) is snapshotted into a git tree
#        through a temporary index; your index, branches and files are not touched
#     2. two temporary checkouts (git worktree): base commit and snapshot; dependencies (node_modules, .venv, ...)
#        are linked in, generator-files are copied in
#     3. each side is generated --runs times (default 2) and the runs must agree:
#          byte-identical            -> ok
#          only key order differs    -> warning (content is stable, output isn't sorted)
#          content differs           -> NON-DETERMINISTIC: stop, no comparison
#     4. results are kept in .api-check/ at the repo root (excluded via .git/info/exclude):
#          <spec>_<commit12>.yaml   base side (reused on later runs while the generator is unchanged; --fresh ignores it)
#          <spec>_current.yaml      current side
#          meta.json                commits, snapshot tree, generator hash, determinism, timestamps
#          report.txt               this run's full output
#   --runs N          generations per side (1 = no determinism check)
#   --fresh           regenerate the base side even if a cached file exists
#   --keep-checkouts  don't delete the temporary checkouts (for debugging a generator)
#
# --no-generate  default mode only: use the working-tree spec file as it is
# --full         also print the full changelog (every change, not only breaking ones)
#
# .api-contract.yml at the repo root (written by the sdlc-api-contract agent):
#   contracts:
#     - name: public-api
#       spec: api/openapi.yaml
#       generate: ./mvnw -B verify -q
#       fail-on: ERR
#       generator-files: [scripts/export-contract.mjs]   # copied into the checkouts (from the working tree)
# Without it: the first committed openapi/swagger file, no generation (default mode only).
# oasdiff runs in Docker (image: $OASDIFF_IMAGE, default tufin/oasdiff:latest).

IMAGE="${OASDIFF_IMAGE:-tufin/oasdiff:latest}"
BASE_ARG=""; GENERATE=1; FULL=0; FROMCODE=0; RUNS=2; FRESH=0; KEEP=0
ARGS=("$@")
while [ $# -gt 0 ]; do
  case "$1" in
    --from-code) FROMCODE=1 ;;
    --no-generate) GENERATE=0 ;;
    --full) FULL=1 ;;
    --fresh) FRESH=1 ;;
    --keep-checkouts) KEEP=1 ;;
    --runs) shift; RUNS="$1"; [[ "$RUNS" =~ ^[1-9][0-9]*$ ]] || { echo "--runs needs a positive number"; exit 2; } ;;
    -*) echo "unknown option: $1"; exit 2 ;;
    *) BASE_ARG="$1" ;;
  esac
  shift
done
[ "$FROMCODE" = 1 ] && [ "$GENERATE" = 0 ] && { echo "--from-code needs generation; drop --no-generate."; exit 2; }

git rev-parse --is-inside-work-tree >/dev/null 2>&1 || { echo "Not inside a git repository."; exit 0; }
TOP=$(git rev-parse --show-toplevel); cd "$TOP" || exit 0
OUT="$TOP/.api-check"

# --from-code: keep a copy of the whole output in .api-check/report.txt (re-run self through tee once)
if [ "$FROMCODE" = 1 ] && [ -z "$MMS_API_CHECK_TEED" ]; then
  mkdir -p "$OUT"
  EXCL="$(git rev-parse --git-common-dir)/info/exclude"; mkdir -p "$(dirname "$EXCL")"
  grep -qxF "/.api-check/" "$EXCL" 2>/dev/null || echo "/.api-check/" >> "$EXCL"
  MMS_API_CHECK_TEED=1 bash "$0" "${ARGS[@]}" 2>&1 | tee "$OUT/report.txt"
  exit 0
fi

TMP=$(mktemp -d "${TMPDIR:-/tmp}/mms-api-check.XXXXXX"); chmod 755 "$TMP"
CHECKOUTS=()
cleanup() {
  if [ "$KEEP" = 1 ] && [ ${#CHECKOUTS[@]} -gt 0 ]; then
    echo; echo "kept checkouts (remove with: git worktree remove --force <path>):"; printf '  %s\n' "${CHECKOUTS[@]}"
  else
    for w in "${CHECKOUTS[@]}"; do git -C "$TOP" worktree remove --force "$w" >/dev/null 2>&1; rm -rf "$w"; done
    git -C "$TOP" worktree prune >/dev/null 2>&1
  fi
  rm -rf "$TMP"
}
trap cleanup EXIT

# ---- base ref --------------------------------------------------------------------------------
ref_ok() { git rev-parse -q --verify "$1^{commit}" >/dev/null 2>&1; }
if [ -n "$BASE_ARG" ]; then BASE="$BASE_ARG"
elif [ "$FROMCODE" = 1 ]; then BASE="HEAD"
else
  if [ "$(git config --get workflow.maintainer)" != "true" ] && git remote get-url upstream >/dev/null 2>&1; then R=upstream; else R=origin; fi
  DEF=$(git symbolic-ref -q --short "refs/remotes/$R/HEAD" 2>/dev/null | sed 's#^[^/]*/##')
  if [ -z "$DEF" ]; then for c in main master; do ref_ok "$R/$c" && { DEF=$c; break; }; done; fi
  BASE="$R/${DEF:-main}"
  ref_ok "$BASE" || { for c in main master; do ref_ok "$c" && { BASE=$c; break; }; done; }
fi
ref_ok "$BASE" || { echo "Base '$BASE' not found. Pass one explicitly, e.g. api-check.sh origin/main"; exit 0; }
BASE_SHA=$(git rev-parse "$BASE^{commit}"); BASE_ID=$(git rev-parse --short=12 "$BASE_SHA")

# ---- contracts -------------------------------------------------------------------------------
# One line per contract: name, spec, generate, fail-on, generator-files (comma-separated), separated by \x1f.
CONTRACTS=$(python3 - <<'EOF'
import os, re
p = ".api-contract.yml"
if not os.path.exists(p):
    raise SystemExit(0)
items, cur = [], None
for raw in open(p, encoding="utf-8"):
    line = raw.split(" #", 1)[0].rstrip()
    if not line.strip() or line.strip().startswith("#") or line.strip() == "contracts:":
        continue
    m = re.match(r"^\s*-\s+(\w[\w-]*):\s*(.*)$", line)
    if m:
        cur = {}; items.append(cur); cur[m.group(1)] = m.group(2).strip().strip('"\'')
        continue
    m = re.match(r"^\s+(\w[\w-]*):\s*(.*)$", line)
    if m and cur is not None:
        cur[m.group(1)] = m.group(2).strip().strip('"\'')
for c in items:
    if c.get("format", "openapi") != "openapi":
        continue
    files = ",".join(x.strip().strip('"\'') for x in c.get("generator-files", "").strip("[]").split(",") if x.strip())
    print("\x1f".join([c.get("name", c.get("spec", "?")), c.get("spec", ""), c.get("generate", ""),
                       c.get("fail-on", "ERR"), files]))
EOF
)
SOURCE=".api-contract.yml"
if [ -z "$CONTRACTS" ]; then
  f=$(git ls-files | grep -E '(^|/)(openapi|swagger)[^/]*\.(ya?ml|json)$' | grep -v -E '(^|/)(node_modules|vendor|target|build|dist)/' | head -1)
  if [ -z "$f" ]; then
    echo "No API contract found: no .api-contract.yml and no committed openapi/swagger file."
    echo "Next: ask the sdlc-api-contract agent to set up contract checking for this repo."
    exit 0
  fi
  CONTRACTS=$(printf '%s\x1f%s\x1f\x1fERR\x1f' "$f" "$f"); SOURCE="auto-detected (no .api-contract.yml)"
fi
NCONTRACTS=$(printf '%s\n' "$CONTRACTS" | grep -c .)

# ---- docker ----------------------------------------------------------------------------------
if ! docker info >/dev/null 2>&1; then
  echo "Docker is not available (docker info failed). Start Docker, or install oasdiff and run it by hand."
  exit 0
fi
if ! docker image inspect "$IMAGE" >/dev/null 2>&1; then
  echo "(pulling $IMAGE …)"; docker pull -q "$IMAGE" >/dev/null 2>&1 || { echo "Could not pull $IMAGE."; exit 0; }
fi
# oasdiff_in DIR ARGS...: run oasdiff with DIR mounted at /specs
oasdiff_in() { local d=$1; shift; docker run --rm -v "$d":/specs:ro "$IMAGE" "$@" </dev/null; }

# ---- helpers ---------------------------------------------------------------------------------
# gen_spec DIR SPEC GEN OUT (default mode): run GEN in DIR, copy DIR/SPEC to OUT, restore DIR/SPEC.
# Sets GEN_STATE to same|changed|new relative to the file before generation.
gen_spec() {
  local dir=$1 spec=$2 gen=$3 out=$4 had=0
  GEN_STATE=""
  [ -f "$dir/$spec" ] && { cp -p "$dir/$spec" "$TMP/orig"; had=1; }
  if ! (cd "$dir" && bash -c "$gen" </dev/null) >"$TMP/gen.log" 2>&1; then
    echo "   ✗ generate command failed (last lines):"; tail -15 "$TMP/gen.log" | sed 's/^/     /'
    [ $had = 1 ] && cp -p "$TMP/orig" "$dir/$spec"
    return 1
  fi
  [ -f "$dir/$spec" ] || { echo "   ✗ generate ran but $spec does not exist"; return 1; }
  cp "$dir/$spec" "$out"
  if [ $had = 1 ]; then
    if cmp -s "$TMP/orig" "$out"; then GEN_STATE=same; else GEN_STATE=changed; fi
    cp -p "$TMP/orig" "$dir/$spec"
  else
    GEN_STATE=new; rm -f "$dir/$spec"
  fi
  return 0
}

# new_checkout COMMIT LABEL: temporary worktree at COMMIT with dependencies linked; prints its path
new_checkout() {
  local commit=$1 label=$2 dir="$TMP/checkout-$2"
  [ "$KEEP" = 1 ] && dir=$(mktemp -d "${TMPDIR:-/tmp}/mms-api-check-$label.XXXXXX") && rmdir "$dir"
  git worktree add --detach -q "$dir" "$commit" >"$TMP/wt.log" 2>&1 </dev/null || { sed 's/^/  /' "$TMP/wt.log" >&2; return 1; }
  for d in node_modules .venv venv vendor .gradle; do
    [ -e "$TOP/$d" ] && [ ! -e "$dir/$d" ] && ln -s "$TOP/$d" "$dir/$d"
  done
  echo "$dir"
}

# gen_runs DIR SPEC GEN OUT LABEL: generate RUNS times in DIR, check the runs agree, write run 1 to OUT.
# Sets DET to identical|order-only|single; returns 1 on failure or non-determinism.
gen_runs() {
  local dir=$1 spec=$2 gen=$3 out=$4 label=$5 i ext="${2##*.}" diff
  DET=""
  mkdir -p "$TMP/runs"; rm -f "$TMP"/runs/*
  for ((i = 1; i <= RUNS; i++)); do
    rm -f "$dir/$spec"
    if ! (cd "$dir" && bash -c "$gen" </dev/null) >"$TMP/gen.log" 2>&1; then
      echo "   ✗ $label: generate failed on run $i (last lines):"; tail -15 "$TMP/gen.log" | sed 's/^/     /'
      return 1
    fi
    [ -f "$dir/$spec" ] || { echo "   ✗ $label: generate ran but $spec does not exist"; return 1; }
    cp "$dir/$spec" "$TMP/runs/run$i.$ext"; chmod 644 "$TMP/runs/run$i.$ext"
  done
  DET=identical; [ "$RUNS" = 1 ] && DET=single
  for ((i = 2; i <= RUNS; i++)); do
    cmp -s "$TMP/runs/run1.$ext" "$TMP/runs/run$i.$ext" && continue
    diff=$(oasdiff_in "$TMP/runs" diff "/specs/run1.$ext" "/specs/run$i.$ext" 2>&1)
    t=$(printf '%s' "$diff" | tr -d '[:space:]')
    if [ -z "$t" ] || [ "$t" = "{}" ] || printf '%s' "$diff" | grep -qiE '^no changes'; then
      DET=order-only
    else
      echo "   ✗ $label: NON-DETERMINISTIC — run 1 and run $i produce different contracts:"
      printf '%s\n' "$diff" | head -20 | sed 's/^/     /'
      DET=non-deterministic; return 1
    fi
  done
  cp "$TMP/runs/run1.$ext" "$out"
  return 0
}

det_line() {
  case "$1" in
    identical)  echo "deterministic ($RUNS runs, byte-identical)" ;;
    order-only) echo "⚠ $RUNS runs give the same contract but not the same bytes (key order) — sort the generator's output" ;;
    single)     echo "1 run (determinism not checked)" ;;
    cached)     echo "cached (generated earlier for this commit and generator)" ;;
  esac
}

# compare BASEFILE HEADFILE FAILON: oasdiff breaking + changelog; updates OVERALL
compare() {
  local b=$1 h=$2 failon=$3 ext="${1##*.}" out rc nerr nwarn n
  mkdir -p "$TMP/cmp"; cp "$b" "$TMP/cmp/base.$ext"; cp "$h" "$TMP/cmp/head.$ext"; chmod 644 "$TMP"/cmp/*
  if cmp -s "$TMP/cmp/base.$ext" "$TMP/cmp/head.$ext"; then
    echo "   ✅ no changes: both specs are identical"; rm -f "$TMP"/cmp/*; return
  fi
  out=$(oasdiff_in "$TMP/cmp" breaking "/specs/base.$ext" "/specs/head.$ext" --fail-on "$failon" 2>&1); rc=$?
  nerr=$(printf '%s\n' "$out" | grep -ciE '^\s*error\b|\berror\s+\[')
  nwarn=$(printf '%s\n' "$out" | grep -ciE '^\s*warning\b|\bwarning\s+\[')
  if [ -z "$(printf '%s' "$out" | tr -d '[:space:]')" ] || printf '%s' "$out" | grep -qE '^(No breaking changes|No changes detected)'; then
    echo "   ✅ no breaking changes"
  else
    echo "   breaking-change report (oasdiff, fail-on $failon):"
    printf '%s\n' "$out" | sed 's/^/     /'
  fi
  if [ $rc -ne 0 ] && [ "$nerr$nwarn" = "00" ] && ! printf '%s' "$out" | grep -qiE 'error|warning'; then
    echo "   ✗ oasdiff failed (exit $rc)"; OVERALL="error"
  elif [ $rc -ne 0 ]; then OVERALL="breaking"
  elif [ "$nwarn" -gt 0 ] && [ "$OVERALL" = safe ]; then OVERALL="warnings"; fi
  if [ "$FULL" = 1 ]; then
    echo "   full changelog:"; oasdiff_in "$TMP/cmp" changelog "/specs/base.$ext" "/specs/head.$ext" 2>&1 | sed 's/^/     /'
  else
    n=$(oasdiff_in "$TMP/cmp" changelog "/specs/base.$ext" "/specs/head.$ext" 2>/dev/null | grep -cE '^\s*(error|warning|info)\b|\b(error|warning|info)\s+\[')
    echo "   changes in total (all levels): $n   (--full to list them)"
  fi
  rm -f "$TMP"/cmp/*
}

# ---- from-code: snapshot the working tree ------------------------------------------------------
if [ "$FROMCODE" = 1 ]; then
  IDX="$TMP/index"; cp "$(git rev-parse --git-path index)" "$IDX" 2>/dev/null
  GIT_INDEX_FILE="$IDX" git add -A >/dev/null 2>&1
  SNAP_TREE=$(GIT_INDEX_FILE="$IDX" git write-tree) || { echo "Could not snapshot the working tree."; exit 0; }
  SNAP_COMMIT=$(GIT_AUTHOR_NAME=mms-api-check GIT_AUTHOR_EMAIL=none GIT_COMMITTER_NAME=mms-api-check GIT_COMMITTER_EMAIL=none \
                git commit-tree "$SNAP_TREE" -m "mms-api-check snapshot") || { echo "Could not snapshot the working tree."; exit 0; }
  HEAD_SHA=$(git rev-parse HEAD 2>/dev/null)
  DIRTY=no; [ "$SNAP_TREE" != "$(git rev-parse HEAD^{tree} 2>/dev/null)" ] && DIRTY=yes
fi

# ---- run -------------------------------------------------------------------------------------
BR=$(git branch --show-current); BR=${BR:-"(detached)"}
if [ "$FROMCODE" = 1 ]; then
  echo "API contract check · $(basename "$TOP") · base $BASE ($BASE_ID) vs current code on $BR (uncommitted changes: $DIRTY)"
  echo "mode: both sides generated from code in fresh checkouts, $RUNS run(s) each · contracts from $SOURCE · files in .api-check/"
else
  echo "API contract check · $(basename "$TOP") · branch $BR vs $BASE ($BASE_ID)"
  echo "mode: committed spec on $BASE · contracts from $SOURCE"
fi
OVERALL="safe"; BASE_WT=""; CUR_WT=""; META="[]"

while IFS=$'\x1f' read -r NAME SPEC GEN FAILON GFILES; do
  echo; echo "== $NAME  ($SPEC)"
  FAILON=${FAILON:-ERR}; ext="${SPEC##*.}"

  if [ "$FROMCODE" = 1 ]; then
    [ -n "$GEN" ] || { echo "   ✗ --from-code needs a generate command for this contract in .api-contract.yml"; OVERALL="error"; continue; }
    stem=$(basename "$SPEC"); stem="${stem%.*}"; [ "$NCONTRACTS" -gt 1 ] && stem="${NAME}-${stem}"
    BFILE="$OUT/${stem}_${BASE_ID}.$ext"; CFILE="$OUT/${stem}_current.$ext"; BCACHE="$OUT/.${stem}_${BASE_ID}.cache"
    IFS=',' read -ra gf <<< "$GFILES"
    GENHASH=$( { printf '%s\n' "$GEN"; for g in "${gf[@]}"; do [ -f "$TOP/$g" ] && { echo "$g"; cat "$TOP/$g"; }; done; } | sha256sum | cut -c1-12)
    copy_gen() { for g in "${gf[@]}"; do [ -n "$g" ] && [ -e "$TOP/$g" ] && { mkdir -p "$(dirname "$1/$g")"; cp -p "$TOP/$g" "$1/$g"; }; done; }

    # base side (cached by commit + generator hash)
    if [ "$FRESH" = 0 ] && [ -f "$BFILE" ] && [ "$(cat "$BCACHE" 2>/dev/null)" = "$GENHASH" ]; then
      BDET=cached; echo "   base     $(basename "$BFILE") — $(det_line cached)"
    else
      [ -n "$BASE_WT" ] || { BASE_WT=$(new_checkout "$BASE_SHA" base) || { echo "   ✗ could not check out $BASE"; OVERALL="error"; continue; }; CHECKOUTS+=("$BASE_WT"); }
      copy_gen "$BASE_WT"
      echo "   base     generating from $BASE_ID: $GEN"
      gen_runs "$BASE_WT" "$SPEC" "$GEN" "$BFILE" "base ($BASE_ID)" || { OVERALL="error"; rm -f "$BCACHE"; continue; }
      BDET=$DET; echo "$GENHASH" > "$BCACHE"
      echo "   base     $(basename "$BFILE") — $(det_line "$BDET")"
    fi
    # current side (always regenerated)
    [ -n "$CUR_WT" ] || { CUR_WT=$(new_checkout "$SNAP_COMMIT" current) || { echo "   ✗ could not check out the snapshot"; OVERALL="error"; continue; }; CHECKOUTS+=("$CUR_WT"); }
    copy_gen "$CUR_WT"
    echo "   current  generating from the working-tree snapshot: $GEN"
    gen_runs "$CUR_WT" "$SPEC" "$GEN" "$CFILE" "current" || { OVERALL="error"; continue; }
    CDET=$DET; echo "   current  $(basename "$CFILE") — $(det_line "$CDET")"
    { [ "$BDET" = order-only ] || [ "$CDET" = order-only ]; } && [ "$OVERALL" = safe ] && OVERALL="warnings"

    META=$(python3 - "$META" <<EOF
import json, sys, datetime
m = json.loads(sys.argv[1])
m.append({"contract": "$NAME", "spec": "$SPEC", "generate": $(printf '%s' "$GEN" | python3 -c 'import json,sys;print(json.dumps(sys.stdin.read()))'),
  "generator_hash": "$GENHASH", "runs": $RUNS,
  "base": {"ref": "$BASE", "commit": "$BASE_SHA", "file": "$(basename "$BFILE")", "determinism": "$BDET"},
  "current": {"branch": "$BR", "head": "$HEAD_SHA", "snapshot_tree": "$SNAP_TREE", "uncommitted": "$DIRTY" == "yes",
              "file": "$(basename "$CFILE")", "determinism": "$CDET"},
  "checked_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds")})
print(json.dumps(m))
EOF
)
    compare "$BFILE" "$CFILE" "$FAILON"
  else
    # default mode: committed spec on BASE vs regenerated (or working-tree) spec
    if [ "$GENERATE" = 1 ] && [ -n "$GEN" ]; then
      echo "   generating: $GEN"
      gen_spec "$TOP" "$SPEC" "$GEN" "$TMP/head.$ext" || { OVERALL="error"; continue; }
      case "$GEN_STATE" in
        changed) echo "   ⚠ STALE: the committed/working $SPEC differs from what the code generates — regenerate and commit it"; [ "$OVERALL" = safe ] && OVERALL="stale" ;;
        new) echo "   ⚠ $SPEC is generated but not committed yet" ;;
      esac
    else
      [ -f "$SPEC" ] || { echo "   ✗ $SPEC not found in the working tree"; OVERALL="error"; continue; }
      cp "$SPEC" "$TMP/head.$ext"
      [ -n "$GEN" ] && echo "   (generation skipped: --no-generate)"
    fi
    [ -n "$(git status --porcelain -- "$SPEC")" ] && echo "   note: $SPEC has uncommitted changes; they are included in the comparison"
    if ! git cat-file -e "$BASE:$SPEC" 2>/dev/null; then
      echo "   $SPEC does not exist on $BASE: new contract, nothing to compare (everything is an addition)."
      echo "   (tip: --from-code generates the base side from $BASE's code instead)"
      continue
    fi
    git show "$BASE:$SPEC" > "$TMP/base.$ext"
    compare "$TMP/base.$ext" "$TMP/head.$ext" "$FAILON"
  fi
done <<< "$CONTRACTS"

[ "$FROMCODE" = 1 ] && printf '%s\n' "$META" | python3 -c 'import json,sys;print(json.dumps(json.load(sys.stdin),indent=2))' > "$OUT/meta.json"

echo
case "$OVERALL" in
  safe)     echo "Verdict: ✅ SAFE — no breaking API changes" ;;
  warnings) echo "Verdict: ⚠️ WARNINGS — no breaking errors, but see the ⚠ lines above" ;;
  stale)    echo "Verdict: ⚠️ STALE SPEC — regenerate and commit the spec, then re-run" ;;
  breaking) echo "Verdict: ❌ BREAKING — consumers can break; see the report above" ;;
  error)    echo "Verdict: ✗ CHECK FAILED — see the errors above" ;;
esac
[ "$FROMCODE" = 1 ] && echo "(saved: .api-check/report.txt, meta.json)"
exit 0

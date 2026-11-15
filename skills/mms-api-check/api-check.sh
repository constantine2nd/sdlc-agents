#!/usr/bin/env bash
# mms-api-check: compare this branch's OpenAPI contract with the target branch's and report breaking changes.
# Usage: api-check.sh [base-ref] [--no-generate] [--full]
#   base-ref       branch/commit to compare against (default: upstream/<default> in a fork, else origin/<default>)
#   --no-generate  don't run the contract's generate command; compare the spec file as it is in the working tree
#   --full         also print the full changelog (every change, not only breaking ones)
# Reads .api-contract.yml at the repo root if present (written by the sdlc-api-contract agent):
#   contracts:
#     - name: public-api
#       spec: api/openapi.yaml
#       generate: ./mvnw -B verify -q
#       fail-on: ERR
# Without it, uses the first committed openapi/swagger .yaml/.yml/.json file.
# The working tree is left as it was: a regenerated spec is compared from a temp copy and the original is restored.
# Runs oasdiff in Docker (image: $OASDIFF_IMAGE, default tufin/oasdiff:latest).

IMAGE="${OASDIFF_IMAGE:-tufin/oasdiff:latest}"
BASE_ARG=""; GENERATE=1; FULL=0
for a in "$@"; do
  case "$a" in
    --no-generate) GENERATE=0 ;;
    --full) FULL=1 ;;
    -*) echo "unknown option: $a"; exit 2 ;;
    *) BASE_ARG="$a" ;;
  esac
done

git rev-parse --is-inside-work-tree >/dev/null 2>&1 || { echo "Not inside a git repository."; exit 0; }
TOP=$(git rev-parse --show-toplevel); cd "$TOP" || exit 0
TMP=$(mktemp -d "${TMPDIR:-/tmp}/mms-api-check.XXXXXX"); chmod 755 "$TMP"
trap 'rm -rf "$TMP"' EXIT

# ---- base ref --------------------------------------------------------------------------------
ref_ok() { git rev-parse -q --verify "$1^{commit}" >/dev/null 2>&1; }
if [ -n "$BASE_ARG" ]; then BASE="$BASE_ARG"
else
  if [ "$(git config --get workflow.maintainer)" != "true" ] && git remote get-url upstream >/dev/null 2>&1; then R=upstream; else R=origin; fi
  DEF=$(git symbolic-ref -q --short "refs/remotes/$R/HEAD" 2>/dev/null | sed 's#^[^/]*/##')
  if [ -z "$DEF" ]; then for c in main master; do ref_ok "$R/$c" && { DEF=$c; break; }; done; fi
  BASE="$R/${DEF:-main}"
  ref_ok "$BASE" || { for c in main master; do ref_ok "$c" && { BASE=$c; break; }; done; }
fi
ref_ok "$BASE" || { echo "Base '$BASE' not found. Pass one explicitly, e.g. api-check.sh origin/main"; exit 0; }

# ---- contracts -------------------------------------------------------------------------------
# Emits one line per contract: name<TAB>spec<TAB>generate<TAB>fail-on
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
    print("\t".join([c.get("name", c.get("spec", "?")), c.get("spec", ""), c.get("generate", ""), c.get("fail-on", "ERR")]))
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
  CONTRACTS=$(printf '%s\t%s\t\tERR' "$f" "$f"); SOURCE="auto-detected (no .api-contract.yml)"
fi

# ---- docker ----------------------------------------------------------------------------------
if ! docker info >/dev/null 2>&1; then
  echo "Docker is not available (docker info failed). Start Docker, or install oasdiff and run it by hand."
  exit 0
fi
if ! docker image inspect "$IMAGE" >/dev/null 2>&1; then
  echo "(pulling $IMAGE …)"; docker pull -q "$IMAGE" >/dev/null 2>&1 || { echo "Could not pull $IMAGE."; exit 0; }
fi
oasdiff() { docker run --rm -v "$TMP":/specs:ro "$IMAGE" "$@"; }

echo "API contract check · $(basename "$TOP") · branch $(git branch --show-current || echo '(detached)') vs $BASE ($(git rev-parse --short "$BASE")) · contracts from $SOURCE"
OVERALL="safe"
while IFS=$'\t' read -r NAME SPEC GEN FAILON; do
  echo; echo "== $NAME  ($SPEC)"
  FAILON=${FAILON:-ERR}
  # head spec: regenerate if configured, else the working-tree file
  STALE=""
  if [ "$GENERATE" = 1 ] && [ -n "$GEN" ]; then
    had=0; [ -f "$SPEC" ] && { cp -p "$SPEC" "$TMP/orig"; had=1; }
    echo "   generating: $GEN"
    if ! bash -c "$GEN" >"$TMP/gen.log" 2>&1; then
      echo "   ✗ generate command failed (last lines):"; tail -15 "$TMP/gen.log" | sed 's/^/     /'
      [ $had = 1 ] && cp -p "$TMP/orig" "$SPEC"
      OVERALL="error"; continue
    fi
    [ -f "$SPEC" ] || { echo "   ✗ generate ran but $SPEC does not exist"; OVERALL="error"; continue; }
    cp "$SPEC" "$TMP/head"
    if [ $had = 1 ]; then
      cmp -s "$TMP/orig" "$TMP/head" || STALE="yes"
      cp -p "$TMP/orig" "$SPEC"              # leave the working tree as it was
    else
      STALE="new"; rm -f "$SPEC"
    fi
  else
    [ -f "$SPEC" ] || { echo "   ✗ $SPEC not found in the working tree"; OVERALL="error"; continue; }
    cp "$SPEC" "$TMP/head"
    [ -n "$GEN" ] && echo "   (generation skipped: --no-generate)"
  fi
  case "$STALE" in
    yes) echo "   ⚠ STALE: the committed/working $SPEC differs from what the code generates — regenerate and commit it"; [ "$OVERALL" = safe ] && OVERALL="stale" ;;
    new) echo "   ⚠ $SPEC is generated but not committed yet" ;;
  esac
  [ -n "$(git status --porcelain -- "$SPEC")" ] && echo "   note: $SPEC has uncommitted changes; they are included in the comparison"

  # base spec from the target branch
  if ! git cat-file -e "$BASE:$SPEC" 2>/dev/null; then
    echo "   $SPEC does not exist on $BASE: new contract, nothing to compare (everything is an addition)."
    continue
  fi
  git show "$BASE:$SPEC" > "$TMP/base"
  ext="${SPEC##*.}"; mv "$TMP/base" "$TMP/base.$ext"; mv "$TMP/head" "$TMP/head.$ext"
  chmod 644 "$TMP"/*.$ext

  out=$(oasdiff breaking "/specs/base.$ext" "/specs/head.$ext" --fail-on "$FAILON" 2>&1); rc=$?
  nerr=$(printf '%s\n' "$out" | grep -ciE '^\s*error\b|\berror\s+\[')
  nwarn=$(printf '%s\n' "$out" | grep -ciE '^\s*warning\b|\bwarning\s+\[')
  if [ -z "$(printf '%s' "$out" | tr -d '[:space:]')" ]; then
    echo "   ✅ no breaking changes"
  else
    echo "   breaking-change report (oasdiff, fail-on $FAILON):"
    printf '%s\n' "$out" | sed 's/^/     /'
  fi
  if [ $rc -ne 0 ] && [ "$nerr$nwarn" = "00" ] && ! printf '%s' "$out" | grep -qiE 'error|warning'; then
    echo "   ✗ oasdiff failed (exit $rc)"; OVERALL="error"
  elif [ $rc -ne 0 ]; then OVERALL="breaking"
  elif [ "$nwarn" -gt 0 ] && [ "$OVERALL" = safe ]; then OVERALL="warnings"; fi

  if [ "$FULL" = 1 ]; then
    echo "   full changelog:"
    oasdiff changelog "/specs/base.$ext" "/specs/head.$ext" 2>&1 | sed 's/^/     /'
  else
    n=$(oasdiff changelog "/specs/base.$ext" "/specs/head.$ext" 2>/dev/null | grep -cE '^\s*(error|warning|info)\b|\b(error|warning|info)\s+\[')
    echo "   changes in total (all levels): $n   (--full to list them)"
  fi
  rm -f "$TMP"/base.* "$TMP"/head.*
done <<< "$CONTRACTS"

echo
case "$OVERALL" in
  safe)     echo "Verdict: ✅ SAFE — no breaking API changes" ;;
  warnings) echo "Verdict: ⚠️ WARNINGS — no errors, but changes that can break strict clients" ;;
  stale)    echo "Verdict: ⚠️ STALE SPEC — regenerate and commit the spec, then re-run" ;;
  breaking) echo "Verdict: ❌ BREAKING — consumers can break; see the report above" ;;
  error)    echo "Verdict: ✗ CHECK FAILED — see the errors above" ;;
esac
exit 0

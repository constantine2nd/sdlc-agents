---
name: mms-api-check
description: Check whether the current branch breaks the project's REST API contract (OpenAPI) compared with the target branch - regenerates the spec, diffs it with oasdiff (Docker), explains each breaking change and suggests the non-breaking alternative. Use before opening a PR that touches controllers, DTOs, routes or the OpenAPI spec, or when the user asks whether a change breaks API consumers.
argument-hint: [base-ref] [--no-generate] [--full]
---

# API contract check

## 1. Run the check
From the repository root:
```
bash ~/.claude/skills/mms-api-check/api-check.sh $ARGUMENTS
```
- Without `.api-contract.yml` it uses the first committed `openapi*`/`swagger*` file and skips generation.
- With a `generate` command it runs the project build. That can take a while, and it starts the app if the
  build does. If you started this check on your own (the user didn't ask), say so first, or pass `--no-generate`.
- The script leaves the working tree as it was, and it prints a verdict line at the end.
- If it says no contract was found, suggest the `sdlc-api-contract` agent to set one up, and stop.

## 2. Report
Show the script's output in a code block. Then, **for each error or warning**, explain it:
- **What changed**, in plain words (endpoint, field, request or response side).
- **Who breaks and how.** For example: "clients reading `customerId` get `undefined`", "strict clients with an
  exhaustive switch fail on the new enum value", "clients that relied on the field always being there get null".
- **The non-breaking way to get the same result.** Look at the code to find where the change came from
  (`git diff <base>...HEAD`), and give the fix in the project's own stack:
  - Keep the wire name when renaming a field in code: Jackson `@JsonProperty("old")`, Pydantic
    `Field(alias="old")`, class-transformer `@Expose({ name: "old" })`, System.Text.Json `[JsonPropertyName("old")]`,
    Go struct tag `json:"old"`, zod `.transform`.
  - Deliberate change: **expand → deprecate → contract.** Add the new field next to the old one, mark the old one
    deprecated (`deprecated: true` in the spec), and remove it in a later release, which is then a recorded,
    justified breaking change.
  - Big changes: a new version (`/v2/...`), published as its own document.

### Reference: what breaks consumers
| Change | Request | Response |
|---|---|---|
| Add optional property/parameter | safe | safe |
| Add required property/parameter | **breaking** | safe |
| Remove property | safe if optional, breaking if relied on | **breaking** |
| Rename property | **breaking** | **breaking** |
| Change type or format | **breaking** | **breaking** |
| Optional → required | **breaking** | safe |
| Required → optional | safe | **breaking** (clients may get null) |
| Add enum value | safe | **breaking** for strict clients |
| Remove enum value | **breaking** | safe |
| Remove endpoint or method | **breaking** | – |
| Change success status (200 → 201) | – | **breaking** for exact checks |
| `nullable` false → true | – | **breaking** |

## 3. Finish
- End with the verdict: ✅ SAFE / ⚠️ WARNINGS / ⚠️ STALE SPEC / ❌ BREAKING / ✗ CHECK FAILED.
- For ❌ or ⚠️, offer a short block the user can paste into the PR description: each finding, whether it is
  intended, and the migration plan.
- Don't change code or specs yourself unless the user asks.

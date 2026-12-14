# Proposed release automation

This is the design for the next stage. Only the unit-test workflow is enabled
in this repository today; no scheduled release detector or AI agent is active.

## Normal release path

1. A daily scheduled workflow reads `https://ziglang.org/download/index.json`.
   It considers stable releases, excludes `master`, and compares versions with
   already published docset releases. A manual dispatch supports backfills.
2. Each candidate runs in an isolated, disposable build job. `fetch.py` obtains
   versioned official documentation, records asset fingerprints, and verifies
   the release archive checksum before extracting its license.
3. The version adapter performs a format/ABI preflight. `build.py` renders static
   HTML, reconstructs the search index, and runs the full link/anchor validator.
4. Successful builds produce a `.docset.tar.gz`, checksums, provenance, a build
   report, and validation results. GitHub Actions artifacts preserve build logs;
   GitHub Releases provide stable download URLs for users.
5. Publish a Dash XML feed pointing to the validated release archive. A rolling
   stable feed can track the latest release while version-specific feeds let
   users keep multiple Zig versions installed. Joining Dash’s built-in catalog
   remains a separate upstream contribution.

## Parser change path

Run the AI agent only when the existing adapter rejects a release or the build
or validation fails. The agent receives the failing version, reproducible logs,
old/new format samples, and this repository. Its task is to add/update an adapter,
add regression tests, and demonstrate a complete build for the candidate version.

The agent opens a pull request containing the patch and validation evidence.
It does not merge its own parser changes or publish releases. After merge, CI
rebuilds from official inputs and the ordinary successful-build path publishes
the resulting docset. Routine compatible releases need no AI call.

Unsupported versions currently fail explicitly. A candidate release requires a
version-registry entry in addition to passing the ABI and content checks; the
agent may propose that entry when the format is unchanged.

## Acceptance evidence

- Unit tests pass, including malformed/changed ABI and fragment-encoding cases.
- All generated search entries point to existing pages and anchors.
- All emitted local links resolve and every std page has Dash TOC anchors.
- Record declaration, field, source-page and index counts; surface coverage
  regressions and unresolved-reference changes for review.
- Preserve download provenance and upstream license notices.
- Check representative namespaces, generic types, functions and quoted enum
  fields. Changes to the shared renderer also rebuild the supported older version.

A zero-broken-link result alone is insufficient: unresolved source references are
retained as text and must remain visible in the build report rather than being
silently counted as working links.

## Credentials and job boundaries

The discovery/build jobs need read access. A separate publishing job receives
`contents: write` after build validation. A parser-update job needs an agent API
credential (for example `OPENAI_API_KEY`) stored as a repository secret and a
narrowly scoped PR-writing mechanism. Do not expose publishing credentials to the
agent’s build environment. Fork pull requests run tests without agent secrets.

Before enabling this design, implement and test version comparison, duplicate
run prevention, archive/feed creation, the agent PR workflow, and a failed-build
notification path. Use workflow concurrency to serialize publication per version.

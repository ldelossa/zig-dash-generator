# Release automation

## Enabled workflows

`Docset releases` runs daily at 03:23 UTC, on generator/adapter changes to `main`,
and through **Actions → Docset releases → Run workflow**. The optional `versions`
input accepts comma-separated stable versions, including backfills such as
`0.16.0,0.17.0`.

Discovery reads Zig's official release index, excludes development builds and
releases older than 0.16.0, and skips already published release revisions.
`release-policy.json` controls the minimum version and artifact revision. Bump
`artifact_revision` to publish rebuilt artifacts for an already published version.
Published release assets are immutable; interrupted draft releases can resume.

Supported releases run in separate build jobs. Each job downloads official
versioned documentation, verifies the source archive checksum, runs the tests,
builds static pages and native search/TOC metadata, validates all emitted local
links and index targets, and applies minimum coverage checks before packaging.
No Zig compiler or downloaded native binary is executed; the official autodoc
WASM engine runs inside Node during generation.

## Published outputs

Each `docset-VERSION-rREVISION` GitHub Release contains:

- `Zig-VERSION.tgz`: installable `.docset` archive
- `Zig.xml`: Dash feed for that version/revision
- `SHA256SUMS`, `release-manifest.json`, `provenance.json`
- `build-report.json` with coverage, unresolved-reference counts and validation
- `ZIG_LICENSE` from the checksum-verified official source archive

Build packages are also retained as GitHub Actions artifacts for 30 days.
A separate job verifies package checksums before publishing a complete release.
Only that job has release-writing permission; builds have read-only permissions.

The `feeds` branch contains stable subscription URLs:

- Latest stable: `https://raw.githubusercontent.com/ldelossa/zig-dash-generator/feeds/latest.xml`
- Version-specific: `https://raw.githubusercontent.com/ldelossa/zig-dash-generator/feeds/0.16.0.xml`
- Version-specific: `https://raw.githubusercontent.com/ldelossa/zig-dash-generator/feeds/0.17.0.xml`
- Version-specific: `https://raw.githubusercontent.com/ldelossa/zig-dash-generator/feeds/0.17.1.xml`

Feeds advance only after a validated archive is published. Numeric version
ordering prevents a backfill of an older release from moving the latest feed
backwards. Publication is serialized and feed ref updates reject conflicting
writes. A rerun can repair a failed feed update without rebuilding the archive.

## Parser repair path

Unsupported versions and failed builds create deduplicated GitHub issues linked
to the run/logs. The release workflow also saves a `repair-requests` artifact.
`Parser repair` runs after it completes, or through a manual version input.

When `OPENAI_API_KEY` is configured, OpenAI's Codex Action proposes the parser
change. It runs in a separate read-only-token job with no publishing credentials.
The agent cannot merge or publish. Parser patches are restricted to generator
code, adapters, documentation, and tests; workflow/publication-policy edits are
rejected by a fresh job before a draft PR is opened.

Independent steps rerun unit tests and a full build for the target. Changes to
shared parser code also rebuild the previously supported versions. Only validated
patches become draft PRs. Existing open repair PRs are not overwritten. After a
human merges a repair, the ordinary release workflow builds and publishes it.
Fork pull requests never receive agent credentials.

### One-time agent setup

1. Add `OPENAI_API_KEY` as a repository Actions secret. Do not put it in a file or
   paste it into an issue. Without it, repairs are reported and queued but no
   agent API call is made; ordinary release builds and backfills still work.
2. GitHub must permit the Actions bot to create PRs. In repository Settings →
   Actions → General, enable the setting allowing Actions to create PRs. GitHub
   groups this with PR approval permission; these workflows never approve PRs.
3. Manually run `Parser repair` for a queued version to verify the credential and
   PR path, then review its draft PR and evidence.

A zero-broken-link result alone does not prove every source reference resolved.
Unresolvable references remain readable text and are counted in the report.
Review coverage and unresolved-reference changes when reviewing parser repairs.

## Local release operations

```sh
python3 release_jobs.py discover --versions 0.16.0,0.17.0
python3 fetch.py --version 0.17.0 --output work/input.docset
python3 build.py --source work/input.docset --version 0.17.0 \
  --output 'work/Zig 0.17.0 Static.docset'
python3 release_jobs.py package --version 0.17.0 \
  --docset 'work/Zig 0.17.0 Static.docset' --directory work/package
```

Packaging requires the successful validation stamp emitted by `build.py` and
an official download provenance file. It deliberately rejects ad hoc viewer
copies. GitHub publication additionally requires an authenticated `gh` CLI.

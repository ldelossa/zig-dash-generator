# Static Zig documentation for Dash

This generator routes supported Zig releases through explicit version adapters.
It renders documentation at build time using the original WASM
engine, writes static HTML, rewrites internal links, and builds a Dash SQLite
search index. Generated page names use readable symbol names, such as
`std.mem.Allocator.html`, so Dash search results do not expose opaque IDs.
Case-insensitive collisions and very long names receive a short digest suffix
internally. Dash-specific display metadata keeps those suffixes out of search
results: symbols show a short name with their containing namespace in grey
(e.g. `Allocator` beside `std.mem`), while fully qualified names remain searchable.
No JavaScript, server, or network connection is needed to read
the resulting std documentation.

Requirements: Python 3.9+ and Node.js with WebAssembly support (tested with Node 26). No npm dependencies.

```sh
python3 build.py --source /path/to/unpacked/Zig.docset \
  --output '/path/to/Zig 0.16.0 Static.docset' --version 0.16.0
python3 validate.py '/path/to/Zig 0.16.0 Static.docset'
```

To acquire a fresh source from Zig's official documentation site:

```sh
python3 fetch.py --version 0.17.0 --output /path/to/Zig-0.17.0-input.docset
python3 build.py --version 0.17.0 --source /path/to/Zig-0.17.0-input.docset --check
python3 build.py --version 0.17.0 --source /path/to/Zig-0.17.0-input.docset \
  --output '/path/to/Zig 0.17.0 Static.docset'
python3 validate.py '/path/to/Zig 0.17.0 Static.docset'
```

`fetch.py` uses the official release index to select the documentation URL and
records download URLs and SHA-256 fingerprints. Downloads require network access.
It does not install or execute a Zig compiler.

`adapters.json` permits 0.16.0, 0.17.0, and 0.17.1. All route to the WASM autodoc
adapter; the input category constants and required WASM exports are checked.
The 0.16.0 and 0.17.0 archives were built and validated from official
release documentation. Local generated docsets were also verified in Dash,
including native tables of contents and source views. New versions must pass
the same full-build validation before publication. The preflight rejects changed ABIs; add a
new renderer/adapter when a release changes its documentation format.
Unsupported versions fail rather than falling back to a guessed parser.

Run the adapter and normalization tests with:

```sh
python3 -m unittest discover -s . -p 'test_*.py'
```

The input must contain `std/main.wasm`, `std/sources.tar`, the language reference,
and `docSet.dsidx`. Dash's compressed `tarix.tgz` can be unpacked to obtain this
input. The output directory must not already exist, preventing accidental
replacement of an installed docset.

When using `build.py` directly, the version argument must match source metadata
when available. An early local 0.16.0 build used the installed contributed docset; published
archives use freshly downloaded official documentation.
GitHub Releases and the `feeds` branch provide installable archives and Dash
subscription feeds. See [AUTOMATION.md](AUTOMATION.md).

The generator rebuilds the search index from resolved declarations. Stale names
in the supplied index are excluded and listed in `build-report.json`. References
that the bundled engine cannot resolve remain readable text with an explanatory
tooltip, rather than linking to an unrelated page. Compiler-generated `builtin`
namespaces are external to the source archive. The report includes source hashes,
page counts, excluded names, and unavailable-reference counts.

Dash's in-page table of contents uses `dashAnchor` elements and
`DashDocSetFamily=dashtoc`, following https://kapeli.com/docsets.

Keep the original Zig documentation license with redistributed builds.

## Release automation

Daily release discovery, validated artifact publishing, and manual backfills are
enabled. [AUTOMATION.md](AUTOMATION.md) describes the workflows, feed URLs, and
one-time credential setup for agent-assisted parser repair. Ordinary builds work
without an agent API key. Newly published unsupported versions create repair
requests instead of being silently assigned a guessed parser.

## License

The generator is MIT licensed. Autodoc interoperability code is derived from
Zig’s MIT-licensed renderer; see [THIRD_PARTY.md](THIRD_PARTY.md). Generated Zig
documentation retains its upstream license.

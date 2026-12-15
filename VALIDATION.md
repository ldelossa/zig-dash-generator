# Validation

The official-source releases are published as GitHub Releases:

| Input | HTML pages | Search entries | Dash anchors | Invalid links/anchors | Std pages without TOC |
| --- | ---: | ---: | ---: | ---: | ---: |
| Official Zig 0.16.0 docs | 26,248 | 45,241 | 120,733 | 0 | 0 |
| Official Zig 0.17.0 docs | 27,384 | 48,301 | 127,786 | 0 | 0 |

| Official Zig 0.17.1 docs | 27,396 | 48,326 | 127,843 | 0 | 0 |

The release workflow passed for all three versions. Downloaded packages passed all
SHA-256 checks, and their SQLite indexes contain native Dash short-name and
namespace metadata (for example, `Allocator` with `std.mem` as its description).
Fifteen unit tests pass, covering adapters, normalization, filenames, search
metadata, release discovery, packaging, and the agent patch boundary.

Both generated versions were verified in Dash. Search opens the expected
version, native table-of-contents entries scroll to members, and source views
load. Search descriptions show namespaces rather than generated filenames.

Unresolvable upstream references remain readable text and are counted in the
build report. Zero invalid links means all emitted links have valid targets;
it does not mean every upstream reference could be resolved.

Official input asset SHA-256 fingerprints are recorded, and the license is
extracted from the checksum-verified source archive. Agent repair jobs are
configured but have not executed an agent call: the repository needs the
`OPENAI_API_KEY` secret and Actions PR creation permission described in
[AUTOMATION.md](AUTOMATION.md).

# Validation

| Input | HTML pages | Search entries | Dash anchors | Invalid links/anchors | Std pages without TOC |
| --- | ---: | ---: | ---: | ---: | ---: |
| Installed docset labeled 0.16.0 | 26,710 | 46,657 | 122,383 | 0 | 0 |
| Official Zig 0.17.0 docs | 27,384 | 48,301 | 127,786 | 0 | 0 |

Six adapter and normalization tests pass. Both generated versions were verified
in Dash. Search opens the expected version, native table-of-contents entries
scroll to members, and source views load.

Unresolvable upstream references remain readable text and are counted in the
build report. Zero invalid links means all emitted links have valid targets;
it does not mean every upstream reference could be resolved.

The 0.16.0 input came from an installed user-contributed docset. The 0.17.0 input
came from Zig’s official versioned documentation, with asset SHA-256 fingerprints
recorded and the license extracted from the checksum-verified release archive.

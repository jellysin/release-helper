# Packaging

Packaging turns a directory of deterministic build outputs into a reproducible ZIP
archive, release metadata, SHA-256 checksums, and an SPDX 2.3 inventory.

## Plugin descriptor

Each plugin supplies `plugin.json`, a three-part `version.txt`, and a directory of
build outputs. Each part of the three-part SemVer version must be between `0` and
`65534`.

`plugin.json` requires nine fields:

- `guid`: canonical lowercase hyphenated UUID.
- `name`, `description`, `overview`, `owner`, `category`: non-empty strings up to
  4,096 characters without control characters.
- `targetAbi`: four-part Jellyfin 12 floor version written `12.x.y.0`.
- `assemblyFile`: main plugin DLL filename ending in `.dll`.
- `repository`: GitHub `owner/repo` name.

Two optional fields are accepted:

- `packageFiles`: list of additional plugin-owned filenames in the publish directory.
  Paths must be flat, regular files (no symbolic links), non-empty, case-insensitively
  unique, and up to 160 characters. Filenames starting with host-provided prefixes
  (`System.`, `Microsoft.`, `Jellyfin.`, `Emby.`, `MediaBrowser.`) are rejected.
- `imageUrl`: image Jellyfin displays for the plugin. Accepted form:
  `https://raw.githubusercontent.com/<repository>/<40-hex commit>/<path>` inside the
  plugin's own repository, with at most 8 path segments and 512 characters, ending in
  `.png`, `.jpg`, `.jpeg`, or `.webp`. Branch names, other hosts, and other
  repositories are rejected. The plugin repository copies `imageUrl` when it first
  lists the plugin and verifies it against the release source repository.

`targetAbi` is the compatibility floor: the oldest Jellyfin server release the plugin
supports. The supported major version is one constant, `JELLYFIN_ABI_MAJOR` (`12`) in
[`jellysin_tooling/common.py`](https://github.com/jellysin/release-helper/blob/main/jellysin_tooling/common.py);
descriptor validation and plugin repository validation both read it.

Run `package` from the plugin repository checkout so `git` inspects the plugin's own
commit, exact tag, and working tree:

```sh
python3 /path/to/release-helper/tools.py package --publish-directory artifacts/plugin --tag v1.0.0
```

Passing `--changelog-path CHANGELOG.md` adds release notes from a release-please
changelog. The packaged version's section becomes `release.json.changelog` and, after
import, the `changelog` text Jellyfin renders as Markdown. Notes are at most 4,096
characters without control characters or Unicode bidirectional controls; a longer
section is cut at a whole line boundary and closes with a `[Full changelog](...)` link
to the GitHub release page. Output depends on file contents only. A tagged package
fails when the version section is absent; an untagged check omits the field. Without
`--changelog-path`, the plugin repository entry links to the release page, matching
earlier entries. Listed entries never change.

## Package output

`package` writes four files into `--output-directory` (default `dist`):

- `<repo>-<version>.zip`: flat plugin archive containing `assemblyFile` and any
  `packageFiles`. Entry order, Unix permissions (`0644`), timestamp
  (`1980-01-01 00:00:00`), and `ZIP_STORED` storage are deterministic. Stored
  compression avoids zlib and deflate runtime differences across operating systems. The
  plugin DLL itself must be compiled deterministically.
- `release.json`: schema version 1 metadata recording `plugin`, three-part `semver`,
  four-part `version` (`<semver>.0`), `tag` (`v<semver>`), 40-hex `commit`, UTC
  `timestamp`, `archive` (`name`, `size`, `sha256`, `md5`, and canonical GitHub release
  download `url`), and optional `dependencyInventory` and `changelog`.
- `checksums.txt`: SHA-256 digests of the archive, `release.json`, and
  `sbom.spdx.json` in sorted filename order.
- `sbom.spdx.json`: SPDX 2.3 JSON inventory
  ([`jellysin_tooling/spdx.py`](https://github.com/jellysin/release-helper/blob/main/jellysin_tooling/spdx.py)).

MD5 in `release.json` serves Jellyfin's native plugin repository format only. SPDX's
required SHA-1 file digests and package verification code accompany SHA-256; security
verification uses SHA-256 and signed attestations. Shipped files and external
dependencies remain distinct in the SBOM, and unverified third-party package licenses
remain `NOASSERTION`.

If an output file already exists in `--output-directory`, `package` leaves identical
bytes in place and fails rather than overwriting differing bytes.

### Source archive packaging

[`jellysin_tooling/source.py`](https://github.com/jellysin/release-helper/blob/main/jellysin_tooling/source.py)
and `tools.py package-source` build deterministic source releases from a clean checkout
of the target repository at `--tag` (such as `release-helper` itself):

```sh
python3 tools.py package-source --repo jellysin/release-helper --tag v1.7.2
```

It runs `git archive` at the exact tag commit, compresses the tar stream with gzip
level 9 and `mtime=0` into `<name>-<version>.tar.gz` (removing a single leading dot
from repository names such as `.github`), and writes `release.json` (`kind: "source"`),
`checksums.txt`, and `sbom.spdx.json`.

## Limits

Every file count, byte size, and network operation is bounded:

| Resource | Bound |
| :--- | :--- |
| Files per plugin ZIP (`assemblyFile` + `packageFiles`) | 32 files (1 DLL + up to 31 extra files) |
| Assets per GitHub release | 32 assets |
| Members per source archive (`package-source`) | 2,048 entries |
| Package, archive, or release asset size | 64 MiB |
| Sigstore bundle size (`.sigstore.json`) | 64 KiB |
| JSON document or changelog file size | 4 MiB |
| Packaged plugin release notes (`release.json.changelog`) | 4,096 characters |
| Prepared GitHub draft release body | 65,536 characters |
| NuGet packages per dependency inventory | 512 packages |
| HTTPS download deadline | 90 seconds total, 20 seconds per request, up to 4 redirects |

HTTPS requests allow only `api.github.com` for API calls and `github.com`,
`release-assets.githubusercontent.com`, and `objects.githubusercontent.com` for
downloads. API tokens are never forwarded across download redirects.

## Dependency inventory

For .NET production builds, supply `nuget-lock-path`, `nuget-assets-path`, and
`runtime-dependencies-path` together; `global-json-path` defaults to `global.json`. The
CLI uses the same names prefixed by `--`
([`jellysin_tooling/inventory.py`](https://github.com/jellysin/release-helper/blob/main/jellysin_tooling/inventory.py)).
Runtime declarations use this JSON shape:

```json
{
  "schemaVersion": 1,
  "targetFramework": "net10.0",
  "runtimeDependencies": [
    {"id": "Jellyfin.Controller", "version": "12.0.0", "providedBy": "jellyfin"}
  ]
}
```

List every host NuGet package the plugin explicitly needs at runtime. Each entry must
match the production lock's exact resolved version. Run `dotnet restore --locked-mode`
first; metadata comparison supplements that restore check without executing package
scripts or loading assemblies. The tooling compares the complete target-framework graph
in the NuGet lock file (version 1) against `project.assets.json` (formats 3 and 4, up
to 512 packages): package identities, resolved versions, SHA-512 package hashes, and
dependency edges must agree.

Server packages stay at the ABI floor:

- Every host-provided `Jellyfin.*` package must match the exact `x.y.z` version named
  by `targetAbi`, and `Jellyfin.Controller` must be among them.
- A reference above the floor is disabled as incompatible by the floor server; a floor
  above the reference claims a server release that no build was compiled against.
- Every direct `Jellyfin.*` reference in the production lock must appear in
  `runtimeDependencies`, so it cannot escape the floor check.
- `package` refuses a mismatch before writing an artifact, and [plugin repository
  import](releases.md#plugin-repository-import) refuses any release whose metadata
  carries one. Raising the floor updates `targetAbi`, project references, and the lock
  file in one pull request.

When these inputs are supplied, the SBOM lists every locked production package as a
`BUILD_DEPENDENCY_OF` relationship with NuGet PURLs and SHA-512 archive hashes.
Declared host packages also carry `RUNTIME_DEPENDENCY_OF` relationships; their DLLs are
not bundled. The SBOM comment and `release.json.dependencyInventory` record the `.NET`
SDK pin from `global.json` and a SHA-256 fingerprint of canonical lock JSON, so
checkout paths and line endings do not alter the inventory. Both
[publication](releases.md#publication-and-recovery) and plugin repository import
cross-check `dependencyInventory` against `sbom.spdx.json`. Without the three
dependency inputs, the SBOM covers shipped files only. .NET SDK internals, the
installed host's full dependency tree, and frontend development tools remain outside
this production graph.

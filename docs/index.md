---
hide: [navigation, toc]
---

<div class="vx-hero" markdown>

<div class="vx-hero__intro" markdown>

# JellySin Release Helper

JellySin Release Helper packages and publishes Jellyfin 12 plugins from GitHub.
It is for people who maintain a plugin and runs only in the plugin's build.

[Get started](get-started.md){ .md-button .md-button--primary }
[GitHub Actions](actions.md){ .md-button }

</div>

<div class="vx-hero__command" markdown>

Package a deterministic plugin archive locally

```sh
python3 tools.py package \
  --publish-directory tests/data/plugin/publish \
  --metadata-path tests/data/plugin/plugin.json \
  --version-path tests/data/plugin/version.txt \
  --output-directory dist/sample
```

</div>

</div>

## Start here

<div class="vx-steps" markdown>

1. **Describe the plugin.** Add `plugin.json` and `version.txt` beside your
   deterministic .NET build outputs.

2. **Package and inventory.** Run `actions/package` or `tools.py package` to build the
   stored ZIP, `release.json`, `checksums.txt`, and SPDX 2.3 SBOM.

3. **Prepare and publish.** Create the exact tag and draft with `actions/prepare`,
   attest all four artifacts on the tag ref, and publish immutable assets.

4. **Import and check.** Reconcile allowlisted releases into `manifest.json` with
   `actions/catalog` and test the file in a real Jellyfin 12 container.

</div>

## What it does

<div class="grid cards vx-backends" markdown>

- [Deterministic packaging](packaging.md#plugin-descriptor)

    Build stored ZIP archives, checksums, and release metadata from plugin.json.

- [Dependency inventory](packaging.md#dependency-inventory)

    Verify locked NuGet graphs, ABI floors, and SPDX 2.3 package relationships.

- [Pinned GitHub Actions](actions.md#composite-actions)

    Run composite actions and shared release PR workflows from full commit SHAs.

- [Milestone and policy gates](actions.md#milestone-check)

    Check manifest-aligned milestones, action SHA pins, and repository documents.

- [Attested publication](releases.md#publication-and-recovery)

    Prepare tags and drafts, verify provenance or cosign bundles, and resume uploads.

- [Catalog and server check](releases.md#server-check)

    Import immutable releases into manifest.json and test them in real Jellyfin 12.

</div>

## From build to plugin repository

Each plugin builds in its own repository and enters the shared plugin repository only
after packaging, signed provenance verification, and server compatibility checks pass.

<div class="vx-figure" markdown>

![Build to plugin repository flow](assets/how-it-works.light.svg#only-light)
![Build to plugin repository flow](assets/how-it-works.dark.svg#only-dark)

</div>

See how maintainers [test a release in the sandbox](status.md#release-sandbox).

## The name

*JellySin* combines *Jellyfin* and *sin*, a little temptation for your media server,
pronounced *JELLY-sin*. *Release Helper* names what this repository does.

Current release state, platform bounds, and links to milestones and releases live on
the [Status](status.md) page.

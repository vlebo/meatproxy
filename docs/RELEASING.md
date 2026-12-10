# Releasing

One version for the whole repository (backend, frontend and HaaS move together), [Semantic Versioning](https://semver.org/),
tags `vMAJOR.MINOR.PATCH`. Before 1.0, a minor bump may break self-hosters (configuration or a manual step); say so in
the release notes.

## Where the version lives

- `backend/pyproject.toml` (`version`) and `backend/app/main.py` (`FastAPI(version=...)`)
- `frontend/package.json` and `haas/package.json` (`version`; run `npm install --package-lock-only` to update the lockfile)
- User-facing release notes: `frontend/src/data/changelog.ts`, shown on `/changelog` and in `/changelog.xml`. This is the
  changelog; there is no separate CHANGELOG.md. The GitHub release adds the generated list of merged pull requests.

## Steps

1. On an up-to-date `main` with green CI, bump the four version fields and add the entry to `changelog.ts`. Call out
   anything an operator must do: new or renamed settings (also in [configuration.md](configuration.md)), a migration
   that is not additive, a Postgres major upgrade.
2. Open a pull request, let CI pass, merge.
3. Tag the merge commit and push the tag:

   ```bash
   git switch main && git pull
   git tag -a v0.3.0 -m "v0.3.0" && git push origin v0.3.0
   ```

4. The [release workflow](../.github/workflows/release.yml) then, for backend, frontend and HaaS:
   - builds with `--pull --no-cache` (the pinned base image plus the OS security fixes published that day) for
     `linux/amd64` and `linux/arm64`;
   - pushes `ghcr.io/<owner>/meatproxy-<app>:<version>` with the workflow's own token (no stored credentials);
   - creates a CycloneDX SBOM per image and a signed build-provenance attestation;
   - creates the GitHub release with generated notes and the three SBOMs attached.
5. Check the release page, then paste the `changelog.ts` notes at the top of the release description.

Only a pushed `v*` tag runs the release workflow. A failed run can be re-run from the Actions tab; to redo a release,
delete the GitHub release and the tag, fix, and tag again (never move a tag that has published images).

## Published images

The images are generic, with two exceptions baked in at build time: the frontend and HaaS images use the default
`SITE_URL` (`https://meatproxy.space`) for canonical links and the sitemap, and HaaS is built for `/haas`. Self-hosters
on another domain build their own (see [self-hosting.md](self-hosting.md)). The backend
image has no build-time settings.

Verify an image's provenance:

```bash
gh attestation verify oci://ghcr.io/<owner>/meatproxy-backend:0.3.0 --repo <owner>/meatproxy
```

Every image contains `/app/THIRD_PARTY_NOTICES` (copyleft and attribution components); the SBOM on the release lists
every package with its licence. Update the notices file when a dependency with such a licence is added or removed.

## Base images

Dockerfiles pin base images as `image:tag@sha256:digest`. Dependabot proposes digest updates weekly (tested by CI like
any PR); the weekly scan workflow rebuilds the images from scratch and fails when a fixable HIGH/CRITICAL
vulnerability appears, which is the signal for a patch release.

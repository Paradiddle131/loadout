---
name: image-cache
description: Shares Docker build layers and heavy images between cloud sessions through the owner's ghcr.io. Use when a repo's image build is slow on cloud, when a session pulls or pushes ghcr.io images, or when a heavy tool image should be prebuilt once.
---

# Image cache on ghcr.io

A cloud session starts with an empty Docker cache. The owner's ghcr.io namespace is the shared cache: one session writes, the next reads.
`<owner>` and `<repo>` are the repo's GitHub owner and name, lower-cased (`git remote get-url origin`).

## Access

- The proxy signs ghcr.io requests for you. Use plain `docker`. Never run `docker login`.
- Check access with `curl -s -o /dev/null -w '%{http_code}' https://ghcr.io/v2/`. Expect `200`.
- A `403` with `invalid token` means the environment's ghcr.io secret is wrong. Make it a `You:` item for the owner. Do not work around it.

## Which shape

- **Layer cache**, the default for an image the repo builds. Add these flags, per image, to the repo's build entry point:
  `--cache-from type=registry,ref=ghcr.io/<owner>/<repo>/<image>:buildcache --cache-to type=registry,ref=ghcr.io/<owner>/<repo>/<image>:buildcache,mode=max,ignore-error=true`
  Give each image its own cache name. Cache is on by default in cloud. Elsewhere, run `docker login ghcr.io` first.
- **Prebuilt image**, for a heavy tool the session runs but does not build. Build it once and push an immutable version tag.
  Consumers pin the tag and its digest. A Dockerfile change needs a new tag. Never push over an existing tag.

Cache only builds that take minutes. Each cache write uploads new layers, which costs time on fast builds.

## Reference

- Read [GitHub Packages billing](https://docs.github.com/en/billing/concepts/product-billing/github-packages) before caching tens of GB.
- New packages are private to the owner's account. Name them `<repo>/<image>`.
- Builds that reach PyPI or npm still need the proxy CA. The cache does not replace it.

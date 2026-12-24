---
name: image-cache
description: Runs Docker, image builds and kind in a cloud session, and shares build layers and heavy images between sessions through the owner's ghcr.io. Use when Docker, a build or kind fails or is slow on cloud, or when a session pulls or pushes ghcr.io images.
---

# Docker and images on cloud

## What differs here

- The daemon does not outlive a snapshot. Session start starts it; otherwise run plain `dockerd`, since a flag that repeats `/etc/docker/daemon.json` stops it. `/tmp/dockerd.log` says why it failed.
- A stale `/var/run/docker.pid` stops `dockerd`: remove it when its pid is gone.
- Docker Hub rate-limits, so `dockerd` pulls through `mirror.gcr.io`.
- `docker build` steps that reach PyPI or npm fail TLS: build with `--network host`, the proxy build args, and `/root/.ccr/ca-bundle.crt` as a BuildKit secret. The cache below does not replace this.
- kind needs kubelet `failCgroupV1: false`, containerd `restrict_oom_score_adj = true`, and a relay from its nodes to the proxy with the proxy's CA.

## The shared cache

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

# Releasing

Publishing uses PyPI's [trusted publishing](https://docs.pypi.org/trusted-publishers/), so no password or token is stored in GitHub.

## Once, before the first release

1. Create a PyPI account and turn on two-factor authentication.
2. In PyPI, open **Your account > Publishing** and add a pending GitHub publisher:

   | Field | Value |
   | --- | --- |
   | PyPI project name | `media-guard-ai` |
   | Owner | `vivekiitb2708` |
   | Repository name | `media-guard-ai` |
   | Workflow name | `release.yml` |
   | Environment name | `pypi` |

## Each release

1. Set `__version__` in `mediaguard/__init__.py`, the version in the footer of `web/index.html` and the heading in `CHANGELOG.md`. Merge that change.
2. On GitHub, create a release with the tag `v` plus the version, such as `v0.9.0`, from `main`.
3. The release workflow tests, builds and publishes the package. It stops if the tag and version differ.

A version on PyPI can be withdrawn but never replaced. To fix a mistake, release a new version.

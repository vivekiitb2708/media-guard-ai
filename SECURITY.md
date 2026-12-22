# Security policy

MediaGuard is a local review tool for trusted files, not a hardened network service.

- Run the development API on 127.0.0.1. It lacks authentication, rate limits, sandboxing, and production tenancy controls.
- Keep FFmpeg and dependencies patched. Avoid untrusted or confidential media when filing reports.
- The browser dashboard processes selected files locally, but exported reports may contain file names and findings. Review them before sharing.
- Report suspected vulnerabilities using [GitHub private vulnerability reporting](https://github.com/vivekiitb2708/media-guard-ai/security/advisories/new) if available, or contact the maintainer privately. Do not post exploit details, secrets or private media in public issues.

Include versions, affected component, minimal non-sensitive reproduction and impact. There is no promised response SLA.

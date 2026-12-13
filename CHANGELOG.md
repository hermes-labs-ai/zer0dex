# Changelog

All notable changes to zer0dex are documented here.

## [0.1.4] - 2026-12-13

- Bound local HTTP request bodies and report invalid lengths and timeouts
  without passing the request to the memory store.
- Build with hash-verified tooling and publish only the validated
  distributions through the dedicated PyPI Trusted Publishing job.

## [0.1.3] - 2026-12-05

### Fixed

- Check, seed, and serve accept a bracketed IPv6 loopback address (`[::1]`)
  in `NO_PROXY` or `no_proxy`. The command uses the equivalent bare loopback
  form (`::1`) for the local Ollama client and preserves other proxy entries.

## [0.1.2] - 2026-09-20

### Added
- `zer0dex --version` prints the installed package version without starting a
  server, opening a store, or contacting the network.

### Fixed
- `zer0dex add` no longer reports a successful add when the server extracts
  zero memories. It exits nonzero and explains how to check, query, or
  rephrase the text.
- Machine-readable project metadata and the README release links align with
  the 0.1.2 package version.

### Changed
- CI builds the source and wheel distributions, validates them, and smoke-tests
  the installed wheel's CLI outside the checkout.

### Compatibility
- Additive within the 0.1.x developer-preview line: no existing command,
  configuration key, or HTTP route changed shape.

## [0.1.1] - 2026-09-09

### Added
- `zer0dex stop` stops a background server that this project started. Lifecycle
  state is persisted in the configured storage directory, and the command
  signals a recorded PID only after the loopback server proves the matching
  per-launch token and PID.

### Fixed
- A background start that never becomes ready is cleaned up instead of leaving
  a half-started server behind. State that cannot be verified is preserved for
  inspection rather than acted on, and repeating a successful `stop` is a
  no-op.

### Changed
- Declared build metadata completed for PEP 639, `chromadb>=1.5.9` required,
  the pinned development `pytest` raised to 9.1.1, and the checkout action
  updated. Documentation links now point at the `v0.1.1` tag.

### Compatibility
- Additive within the 0.1.x developer-preview line: no existing command,
  configuration key, or HTTP route changed shape.

### Evidence boundary
- This release ships the documented `stop` lifecycle command in an installable
  artifact. It makes no hosted-operation, benchmark-generalization, adoption,
  or production-readiness claim.

## [0.1.0] - 2026-08-04

### Changed
- Established 0.1.x as the first supported developer-preview compatibility
  line while retaining the Alpha development-status classifier.
- Aligned the package, runtime, changelog, and user-facing documentation on
  version 0.1.0.
- Declared the Ollama Python client used by the configured mem0 providers as a
  direct runtime dependency.
- Reworked the README around one local first-success path, explicit Ollama
  requirements, integration boundaries, non-goals, and benchmark limitations.
- Split exact CLI, HTTP, compatibility, and evaluation semantics into focused
  reference documentation.

### Fixed
- Updated user-scoped reads and searches for the current mem0 2.x API while
  retaining the legacy call shape as a compatibility fallback.
- Made background serving wait for its own health check and reject an occupied
  port instead of reporting a different local server as ready.
- Stopped content-free markdown headings from becoming extraction chunks.
- Kept the release-published PyPI job's repository read permission alongside
  its trusted-publishing identity-token permission.

### Compatibility
- Existing 0.0.x commands and local configuration remain the basis of 0.1.0.
- Migration notes will precede documented breaking changes during the 0.1.x
  developer-preview line.

### Evidence boundary
- This release establishes a supported developer-preview line and clarifies its
  documentation contract. It does not claim hosted operation, automatic agent
  integration, benchmark generalization, or production readiness.

## [0.0.10] - 2026-08-04

### Changed
- Improved the public README, package description, keywords, project links, and
  Hermes Labs attribution so the local dual-layer memory pattern is easier to
  understand and discover.
- Added GitHub CI, contribution and security guidance, issue templates,
  Dependabot configuration, and a pre-commit configuration.
- Replaced private evaluation fixtures and workspace examples with synthetic
  equivalents while preserving the public evaluation mechanics.
- Added credential-free PyPI publishing through GitHub Actions trusted
  publishing.

### Evidence boundary
- This release packages documentation, metadata, repository hygiene, and
  privacy improvements already present on `main`. It does not change the core
  memory runtime or extend the benchmark claims from 0.0.9.

## [0.0.9] - 2026-03-28

### Added
- `zer0dex check` command — validates Ollama connectivity, required models, and Python dependencies before init/seed
- Test suite (37 tests covering CLI, seed logic, and server endpoints)

### Changed
- README updated with CLI-based quick start (replaces direct `python` invocations)

## [0.0.8] - 2026-03-11

### Added
- Initial public release
- Dual-layer memory architecture (compressed index + vector store)
- CLI with `init`, `seed`, `serve`, `query`, `status`, `add` commands
- HTTP memory server with `/query`, `/add`, `/health` endpoints
- Evaluation suite (n=97): 91.2% recall, 87% pass rate, 80% cross-reference accuracy
- Markdown chunking and seeding pipeline

### Fixed
- Removed deprecated license classifier for setuptools PEP 639 compatibility (0.0.8 patch)

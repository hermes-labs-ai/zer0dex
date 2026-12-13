# Security policy

## Report a vulnerability

Email **roli@hermes-labs.ai** with the affected version, impact, and enough
information to reproduce the issue. Remove secrets and private memory from any
attachments. Keep suspected vulnerabilities out of public issues until disclosure
is coordinated.

Reports about the Python package, CLI, local HTTP server, seed command, example
hook, and release workflows are in scope.

## Supported versions

Security fixes target the latest published zer0dex release. See the
[PyPI release history](https://pypi.org/project/zer0dex/#history) for the current
developer-preview version.

## Trust boundaries

- The HTTP server binds to IPv4 loopback. Local processes can query or add
  memory without credentials. The per-launch token protects process identity
  checks for `zer0dex stop`. Keep the HTTP server on a trusted single-user
  machine and avoid forwarding its port.
- Notes, indexes, and derived records are stored on disk without
  application-level encryption. Protect the workspace, its backups, and
  the local account separately. Keep credentials out of seeded content.
- Embedding and extraction use the configured Ollama endpoint, which defaults to
  localhost. A remote endpoint can receive notes or queries. Run Ollama in a
  trusted environment and review the dependency and Ollama telemetry settings
  for your deployment.
- Retrieved text is untrusted data. Agent hosts must enforce their own policy
  before acting on recalled text.

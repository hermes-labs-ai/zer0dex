# Compatibility and migration (0.1.x developer preview)

The package metadata accepts Python 3.11 and later. CI runs the offline test
suite on Ubuntu with Python 3.11 and 3.12 and on Windows with Python 3.12.
The suite mocks background process management and the local model service.

The background server writes a launch token to `server.json` in the configured
storage directory. Keep this directory private. The tests check the saved
state and its location on both platforms. On POSIX they also require mode
`0600`. On Windows, access depends on the file's access control list, which
the suite does not verify.

The runtime needs local `mem0ai`, `chromadb`, the Python `ollama` client, and
an Ollama service with an embedding model plus an extraction model. The default
models are `nomic-embed-text` and `mistral:7b`. `zer0dex check` is the
authoritative local prerequisite test; `seed` and `serve` do not fall back to
a hosted provider.

Stores are local Chroma directories and `.zer0dex.json` configuration files.
Back up both before changing dependencies, models, collection names, or store
locations. A store produced with a different embedding model should be treated
as a migration boundary and re-seeded rather than assumed comparable.

Within the 0.1.x developer-preview line, changes should be additive where
practical. Before a breaking CLI option, configuration key, HTTP response
shape, default model, or on-disk-store expectation is removed or changed,
publish a migration note that states the affected versions, replacement, and
re-seed or rollback step. The preview makes no compatibility promise for
undocumented internal mem0 or Chroma implementation details.

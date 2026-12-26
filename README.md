<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/hermes-labs-ai/zer0dex/main/assets/zer0dex-hero-white-background.jpg">
  <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/hermes-labs-ai/zer0dex/main/assets/zer0dex-hero-black-background.jpg">
  <img src="https://raw.githubusercontent.com/hermes-labs-ai/zer0dex/main/assets/zer0dex-hero-black-background.jpg" alt="zer0dex by Hermes Labs" width="100%">
</picture>

# zer0dex

**Give an agent long-term recall without loading every note into its prompt.**

A readable Markdown index shows what the agent knows. A local vector store retrieves the details when they matter.

by [Hermes Labs](https://hermes-labs.ai)

[PyPI](https://pypi.org/project/zer0dex/) · [CLI reference](https://github.com/hermes-labs-ai/zer0dex/blob/main/docs/cli.md) · [HTTP API](https://github.com/hermes-labs-ai/zer0dex/blob/main/docs/http.md)

</div>

Your agent knows the project name, but the deployment decision it needs is buried in months of notes. Putting the entire archive in its context is expensive and hard to navigate; a vector store alone gives you no simple map of what's in it. zer0dex pairs a short index you can read and edit with semantic search over the underlying memories.

## Try it locally

Requires Python 3.11 or 3.12 and [Ollama](https://ollama.com/) running on your machine. Start Ollama first if it is not already serving at `http://localhost:11434`.

Mem0 enables usage telemetry by default in the current dependency resolution. Set `MEM0_TELEMETRY=false` in the environment before starting zer0dex to disable it. See the [security policy](https://github.com/hermes-labs-ai/zer0dex/blob/main/SECURITY.md#trust-boundaries) for what can be sent.

```bash
mkdir zer0dex-demo && cd zer0dex-demo
python3 -m venv .venv
source .venv/bin/activate
python -m pip install zer0dex
ollama pull nomic-embed-text
ollama pull mistral:7b

printf '# Memory\n## Project Atlas\n- Deployment target: staging\n' > MEMORY.md
zer0dex check
zer0dex init
zer0dex seed --source MEMORY.md
zer0dex serve --background
zer0dex query "Where does Project Atlas deploy?"
cat MEMORY.md
```

The query returns matching stored memories if extraction and retrieval succeeded. The extraction model can change or add details, so compare the retrieved facts with the original `MEMORY.md` before using them.

Run `zer0dex stop` when finished. The configuration and store live in the current directory (`.zer0dex.json` and `.zer0dex/`); use a disposable directory for a trial. If `check` fails, confirm that Ollama is running and both models were pulled before seeding.

**Using Pi?** [Install the Pi extension](https://github.com/hermes-labs-ai/zer0dex/tree/main/packages/pi#readme) and run `/zer0dex` while the server is running. Search for `Project Atlas deployment`, preview the matches and choose one excerpt for an unsent draft.

## Did a decision change after seeding?

Editing or deleting a note can leave an old decision in memory. Running `seed` again adds chunks through mem0 without reconciling them against the source files.

Try the [standalone source check](https://github.com/hermes-labs-ai/zer0dex/blob/main/examples/seed_drift.py) from a checkout with Python 3.11 or 3.12. This example needs no packages, model or store.

```bash
demo=$(mktemp -d ./seed-demo.XXXXXXXX) || exit 1
mkdir "$demo/notes"
printf 'Deploy to staging.\n' > "$demo/notes/atlas.md"
python3 examples/seed_drift.py snapshot "$demo/notes" "$demo/seed.json"
printf 'Deploy to production.\n' > "$demo/notes/atlas.md"
python3 examples/seed_drift.py check "$demo/notes" "$demo/seed.json"
```

The last command exits **1** and prints `{"added": [], "changed": ["atlas.md"], "removed": []}`. Exit **0** means the source files match. Exit **2** means the check could not run.

For real use, take the snapshot just after a successful `zer0dex seed --source notes` while the directory is unchanged. Use one dedicated directory of UTF-8 `*.md` files, including subfolders. Use plain paths without symlinks in the tree or parent directories. Relative paths like the ones above avoid macOS aliases such as `/tmp`. Keep the new JSON file outside the source directory and private. It contains relative names and SHA-256 hashes. The checker never opens the store, so matching files cannot prove what the agent will retrieve.

If a source changed, compare the answer with the current notes. To test a clean rebuild, run `zer0dex init` in a fresh directory, seed the current notes there and verify the affected queries before switching. Preserve your original store, especially if it also holds manually added memories.

## How the two layers work

| Layer | What it gives you |
| --- | --- |
| Markdown index | A compact, human-editable map of projects, categories, and durable pointers. Keep this in the agent's context. |
| Local memory store | The fuller details, retrieved by meaning when the agent needs them. |

The CLI can seed memories from Markdown, add more text, and query a loopback HTTP server. Your agent host calls `POST /query` before a model request and decides which matches to include. **zer0dex supplies the server and CLI; it does not install an automatic hook into your agent.** A small [TypeScript host adapter](https://github.com/hermes-labs-ai/zer0dex/blob/main/src/zer0dex/hook_example.ts) shows that integration point.

The default path uses local Ollama models for embeddings and memory extraction, with mem0 and Chroma for storage. You can inspect the index directly and keep the retrieval store on your machine. Keep the unauthenticated HTTP server on loopback. See the [security policy](https://github.com/hermes-labs-ai/zer0dex/blob/main/SECURITY.md) for storage and model endpoint boundaries.

## When to use it

zer0dex is a fit for developers building a local, long-running agent whose notes have outgrown one `MEMORY.md`, but who still want a readable map of what was saved. It is a reference implementation of this two-layer pattern, currently in the 0.1.x developer-preview line. The package is not a hosted team service or a complete agent framework.

In the [bundled 86-memory, 97-case evaluation](https://github.com/hermes-labs-ai/zer0dex/blob/main/eval/README.md), the combined approach reached 91.2% average recall and 80.0% cross-reference recall. This is one test workload; try your own notes and queries before choosing a retrieval strategy.

## Go further

- [CLI commands and defaults](https://github.com/hermes-labs-ai/zer0dex/blob/main/docs/cli.md)
- [HTTP endpoints and response fields](https://github.com/hermes-labs-ai/zer0dex/blob/main/docs/http.md)
- [Compatibility and migration policy](https://github.com/hermes-labs-ai/zer0dex/blob/main/docs/compatibility.md)
- [Evaluation and methodology](https://github.com/hermes-labs-ai/zer0dex/blob/main/eval/README.md)
- [Contributing](https://github.com/hermes-labs-ai/zer0dex/blob/main/CONTRIBUTING.md) · [Changelog](https://github.com/hermes-labs-ai/zer0dex/blob/main/CHANGELOG.md)

Apache-2.0. [Hermes Labs](https://hermes-labs.ai) builds agentic infrastructure for autonomous systems.

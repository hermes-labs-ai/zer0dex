# zer0dex Evaluation

## Methodology

The evaluation compares three memory retrieval approaches across n=97 test cases:

- **Mode A (Flat File):** MEMORY.md compressed index only, no vector retrieval
- **Mode B (zer0dex):** MEMORY.md index + mem0 vector store retrieval (the dual-layer approach)
- **Mode C (Full RAG):** mem0 vector store only, no compressed index

### Test Case Generation

97 test cases across 3 categories:
- **Direct recall** (n=82): Single-fact retrieval ("What is X?")
- **Cross-reference** (n=10): Multi-fact connections ("How does X relate to Y?")
- **Negative** (n=5): Questions about facts NOT in memory (counted as 100%, see Scoring)

Test cases are generated from the actual memory store contents, then manually verified for correctness.

### Scoring

Each test case is scored on recall (0-100%): the share of its expected terms
that appear in the context, by case-insensitive text match.

Negative questions have no expected terms. The script gives every mode 100% on
them without checking what was retrieved, so they do not measure false positive
rejection.

### Hardware

Tested on MacBook Pro M-series, 48GB RAM:
- **Ollama:** nomic-embed-text for embeddings, mistral:7b for extraction
- **ChromaDB:** Local vector store, 86 memories
- **Latency:** Measured per-query, averaged across all test cases

## Results

| Metric | Flat File (A) | Full RAG (C) | zer0dex (B) |
|---|---|---|---|
| Average recall | 52.2% | 80.3% | **91.2%** |
| ≥75% pass rate | 41% (40/97) | 77% (75/97) | **87% (84/97)** |
| Avg latency | 0ms | 13.2ms | **13.6ms** |
| Token overhead per question (estimated) | 782 | 104 | **886** |

Average recall and token overhead both cover all 97 questions, including the
five negatives. Tokens are estimated as characters divided by 4. On this
workload zer0dex averaged 91.2% recall against 80.3% for vector search alone,
and added about 886 tokens per question instead of 104. The difference is the
782-token index, which is included every time.

### By Question Type

| Type | Flat File | Full RAG | zer0dex |
|---|---|---|---|
| Direct recall (n=82) | 47.2% | 84.3% | **92.1%** |
| Cross-reference (n=10) | 70.0% | 37.5% | **80.0%** |
| Negative (n=5) | 100% | 100% | **100%** |

### Head-to-Head

- zer0dex vs Flat File: **47 wins, 50 ties, 0 losses**
- zer0dex vs Full RAG: **14 wins, 83 ties, 0 losses**

Note: The 80.3% overall vs 84.3% direct recall difference is because overall includes cross-reference (37.5%) and negative (100%) categories which pull the average in different directions.

## Running the Evaluation

A checkout cannot regenerate the table above. The original index and 86-memory
store are not in the repository, and some expected answers in the scripts were
replaced with synthetic values. You can run the same comparison on your own
notes, with Ollama serving `nomic-embed-text` and `mistral:7b`.

1. In `eval/evaluate.py`, replace the `cross_ref` list with questions and
   expected terms from your notes, or empty it. The shipped questions are about
   the original store and would distort your averages.
2. Set the two paths below and run the block from the checkout. It needs
   Python 3.12, or change `python3.12` to `python3.11`.

```bash
(
  set -eu
  repo="$PWD"
  index="/absolute/path/to/your/MEMORY.md"
  notes="/absolute/path/to/your/notes"

  root="$(mktemp -d "${TMPDIR:-/tmp}/zer0dex-eval.XXXXXXXX")"
  work="$root/.zer0dex/eval-workspace"
  mkdir -p "$work"
  cp "$index" "$work/MEMORY.md"

  python3.12 -m venv "$root/venv"
  export PATH="$root/venv/bin:$PATH"
  python -m pip install -e "$repo" "mem0ai<2"

  export HOME="$root" MEM0_DIR="$root/.mem0" MEM0_TELEMETRY=false
  cd "$work"
  zer0dex init --collection demo_memory --chroma-path "$work/.mem0_chroma" --user-id demo_agent
  zer0dex seed --source "$notes"
  PYTHONHASHSEED=0 python "$repo/eval/evaluate.py" > "$work/results.txt"
  cat "$work/results.txt"
  printf 'Results: %s\n' "$work/results.txt"
)
```

Each run uses a new temporary `HOME`, so your existing stores, configuration
and mem0 history are not used or changed. The block stops at the first failed
step. The last line shows where the results are saved. That temporary folder
also holds your index and extracted memories, so delete it when you are done.

The script needs the mem0 1.x API and stops with a `ValueError` on 2.x. The
fixed hash seed keeps the question wording the same for the same memories.

To read the results:

- Compare `Avg recall` with `Avg tokens`. Both cover every test case, including
  negatives, which always score 100%. The `direct_recall` rows cover fewer
  questions, so do not pair them with `Avg tokens`.
- Take the denominators from `Test cases generated` and the counts below it.
  The script reads at most 100 memories, shuffles all the questions and keeps
  at most 100, so a larger store can lose questions from any category.
- Ignore the `n=97` title and the verdict. The verdict calls zer0dex best even
  when it ties with vector search, and it ignores token overhead.

`eval/evaluate_small.py` asks ten fixed questions about the original store.
To use it on your notes, replace its `TEST_CASES` and change the filename in the
block above.

## Benchmark workload and transfer limits

The published workload is the 97 manually verified questions described above,
drawn from one agent's 86-memory local store. It describes the reported
comparison on that source and hardware setup; it is not a general
benchmark of all agent-memory workloads. The questions overlap the evaluated
store, so the result does not establish performance on an unseen corpus,
different agents, larger stores, another embedding/extraction model, or a
hosted deployment.

To compare a changed runtime, record the exact store, question set, models,
hardware, and run count. Do not transfer the table's recall, latency, token,
or head-to-head values into a claim about another domain without a separately
reproduced evaluation.

## Limitations

- Single agent's memory store (86 memories)
- Test cases derived from the same memory store (potential overfitting)
- Not tested at scale (thousands of memories)
- Hardware-specific latency numbers
- No confidence intervals (single-run evaluation)
- Results are workload-specific and should not be treated as a universal
  retrieval, safety, or production-performance guarantee

We encourage replication on different memory stores and welcome contributions to the evaluation suite.

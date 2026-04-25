#!/usr/bin/env python3
"""Interactive RLM kernel — use when you (the agent) want to BE the root LM.

Starts a Jupyter kernel with the corpus loaded and all RLM helpers
(list_papers, search, get_paper, get_section, llm_query). You drive it by
piping Python code into stdin; results come back on stdout, separated by
the marker '===END===' so you can parse turns cleanly.

Usage:
    python3 interactive.py --corpus ~/.hermes/rlm-cache/svt-test

Then send code via stdin, terminated by '===EXEC===' on its own line:

    list_papers()[:3]
    ===EXEC===

Output is everything the kernel printed, then '===END===' on its own line.

Type '===QUIT===' to shut down cleanly.

This bypasses the root-LLM loop entirely — the agent calling this script
takes the role of the root model, so no API key / OAuth quota is consumed
for the planning/synthesis turns. llm_query() inside the kernel still uses
whatever sub-LLM is configured (typically OMLX).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import RLMConfig  # noqa: E402
from corpus_loader import load_corpus  # noqa: E402
from rlm_engine import RLMEngine  # noqa: E402


def main() -> int:
    p = argparse.ArgumentParser(description="Interactive RLM kernel (no root LLM)")
    p.add_argument("--corpus", required=True, type=Path,
                   help="Path to ingested cache dir")
    args = p.parse_args()

    config = RLMConfig()
    corpus = load_corpus(args.corpus.expanduser().resolve())
    if not corpus:
        print(f"error: no documents in {args.corpus}", file=sys.stderr)
        return 1

    sub_spec = {
        "endpoint": config.sub_llm_endpoint,
        "model": config.sub_model,
        "base_url": config.sub_llm_base_url,
    }

    # We pass a None root_llm because we're not using the agent loop.
    engine = RLMEngine(corpus, root_llm=None, sub_llm_spec=sub_spec, config=config)
    engine.start()

    print(f"[ready: {len(corpus)} docs, sub-LLM={config.sub_model} via {config.sub_llm_endpoint}]",
          file=sys.stderr, flush=True)
    print("===READY===", flush=True)

    try:
        buffer: list[str] = []
        for line in sys.stdin:
            line_stripped = line.rstrip("\n")
            if line_stripped == "===QUIT===":
                break
            if line_stripped == "===EXEC===":
                code = "\n".join(buffer)
                buffer = []
                if not code.strip():
                    print("===END===", flush=True)
                    continue
                result = engine._exec(code)
                if result.output:
                    print(result.output, end="" if result.output.endswith("\n") else "\n",
                          flush=True)
                if result.error:
                    print("TRACEBACK:", flush=True)
                    print(result.error, flush=True)
                print("===END===", flush=True)
            else:
                buffer.append(line_stripped)
    finally:
        engine.stop()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

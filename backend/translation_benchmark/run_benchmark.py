import argparse
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

BENCHMARK_DIR = Path(__file__).resolve().parent
SRC_DIR = BENCHMARK_DIR.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from config import load_env_file  # noqa: E402
from translate import OllamaHinglishTranslator, create_translator  # noqa: E402

DATASET_PATH = BENCHMARK_DIR / "dataset.json"
DEFAULT_RESULTS_PATH = BENCHMARK_DIR / "results.json"
REPORT_PATH = BENCHMARK_DIR / "report.md"
COMPARISON_REPORT_PATH = BENCHMARK_DIR / "comparison_report.md"


def slugify_model_name(name: str) -> str:
    """Convert a provider/model string into a safe filename slug."""
    cleaned = name.strip().lower().replace("ollama:", "")
    return re.sub(r"[^a-z0-9]+", "_", cleaned).strip("_")


def _has_devanagari(text: str) -> bool:
    return bool(re.search(r"[\u0900-\u097F]", text))


def _check_expected_terms(text: str, terms: list[str]) -> tuple[list[str], list[str]]:
    lowered = text.lower()
    present = [t for t in terms if t.lower() in lowered]
    missing = [t for t in terms if t.lower() not in lowered]
    return present, missing


def create_benchmark_translator(model_override: str | None = None):
    """Create translator using CLI model override or .env default (no fallback)."""
    load_env_file()
    if model_override:
        return OllamaHinglishTranslator(model=model_override)
    return create_translator()


def run_benchmark(
    model_override: str | None = None,
    output_path: Path | None = None,
    dataset_path: Path = DATASET_PATH,
) -> tuple[dict, Path]:
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    translator = create_benchmark_translator(model_override=model_override)
    provider_name = translator.provider_name

    if output_path is None:
        if model_override:
            output_path = BENCHMARK_DIR / f"results_{slugify_model_name(model_override)}.json"
        else:
            output_path = DEFAULT_RESULTS_PATH

    results: list[dict] = []
    succeeded = 0
    failed = 0

    for item in dataset:
        start = time.perf_counter()
        try:
            actual = translator.translate_window(
                [{"text": item["english"]}],
                context_before=item.get("context_before", []),
                context_after=item.get("context_after", []),
            )[0]
            latency = round(time.perf_counter() - start, 3)
            present_terms, missing_terms = _check_expected_terms(
                actual, item.get("expected_english_terms", [])
            )
            results.append(
                {
                    "id": item["id"],
                    "category": item["category"],
                    "english": item["english"],
                    "context_before": item.get("context_before", []),
                    "context_after": item.get("context_after", []),
                    "expected_hinglish": item["expected_hinglish"],
                    "must_preserve_meaning": item["must_preserve_meaning"],
                    "expected_english_terms": item.get("expected_english_terms", []),
                    "actual_output": actual,
                    "status": "ok",
                    "error": None,
                    "latency_sec": latency,
                    "checks": {
                        "non_empty": bool(actual.strip()),
                        "has_devanagari": _has_devanagari(actual),
                        "retained_terms": present_terms,
                        "missing_terms": missing_terms,
                    },
                }
            )
            succeeded += 1
        except Exception as exc:
            latency = round(time.perf_counter() - start, 3)
            results.append(
                {
                    "id": item["id"],
                    "category": item["category"],
                    "english": item["english"],
                    "context_before": item.get("context_before", []),
                    "context_after": item.get("context_after", []),
                    "expected_hinglish": item["expected_hinglish"],
                    "must_preserve_meaning": item["must_preserve_meaning"],
                    "expected_english_terms": item.get("expected_english_terms", []),
                    "actual_output": None,
                    "status": "error",
                    "error": str(exc),
                    "latency_sec": latency,
                    "checks": None,
                }
            )
            failed += 1

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "provider_used": provider_name,
        "total_tests": len(dataset),
        "succeeded": succeeded,
        "failed": failed,
        "results": results,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return payload, output_path


def _summarize_payload(payload: dict) -> dict:
    ok_results = [r for r in payload["results"] if r["status"] == "ok"]
    avg_latency = (
        round(sum(r["latency_sec"] for r in ok_results) / len(ok_results), 2)
        if ok_results
        else None
    )
    total_latency = round(sum(r["latency_sec"] for r in ok_results), 2) if ok_results else None
    devanagari_ok = sum(1 for r in ok_results if (r.get("checks") or {}).get("has_devanagari"))
    terms_total = sum(len(r.get("expected_english_terms", [])) for r in ok_results)
    terms_retained = sum(len((r.get("checks") or {}).get("retained_terms", [])) for r in ok_results)
    return {
        "provider": payload["provider_used"],
        "total": payload["total_tests"],
        "succeeded": payload["succeeded"],
        "failed": payload["failed"],
        "avg_latency": avg_latency,
        "total_latency": total_latency,
        "devanagari_ok": devanagari_ok,
        "terms_retained": terms_retained,
        "terms_total": terms_total,
    }


def generate_comparison_report(
    result_paths: list[Path],
    comparison_path: Path = COMPARISON_REPORT_PATH,
) -> str:
    payloads: list[dict] = []
    for path in result_paths:
        if path.is_file():
            payloads.append(json.loads(path.read_text(encoding="utf-8")))

    if not payloads:
        raise FileNotFoundError("No benchmark result JSON files found to compare.")

    model_list = ", ".join(f"`{p['provider_used']}`" for p in payloads)
    lines = [
        "# DubVoice Multi-Model Translation Benchmark Comparison",
        "",
        f"- **Generated at:** `{datetime.now(timezone.utc).isoformat()}`",
        f"- **Models compared:** {model_list}",
        "",
        "> **Scoring note:** Models are **never** asked to grade their own translations. Automated columns report objective signals only (success count, latency, Devanagari script, expected English terms retained). Fill in the 1–5 human rubric scores after reading the outputs side by side.",
        "",
        "## Model Summary (Objective Metrics + Human Scores)",
        "",
        "| Model | Succeeded | Avg Latency | Total Latency | Devanagari | English Terms Retained | Meaning (/5) | Naturalness (/5) | Completeness (/5) | Hinglish (/5) |",
        "| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]

    for payload in payloads:
        s = _summarize_payload(payload)
        avg_lat = f"{s['avg_latency']}s" if s["avg_latency"] is not None else "N/A"
        tot_lat = f"{s['total_latency']}s" if s["total_latency"] is not None else "N/A"
        lines.append(
            f"| `{s['provider']}` | {s['succeeded']}/{s['total']} | {avg_lat} | {tot_lat} | "
            f"{s['devanagari_ok']}/{s['succeeded']} | {s['terms_retained']}/{s['terms_total']} | "
            "_pending_ | _pending_ | _pending_ | _pending_ |"
        )

    lines.extend(
        [
            "",
            "## Side-by-Side Outputs",
            "",
        ]
    )

    by_id: dict[str, dict] = {}
    ordered_ids: list[str] = []
    for p in payloads:
        for r in p["results"]:
            rid = r["id"]
            if rid not in by_id:
                ordered_ids.append(rid)
                by_id[rid] = {
                    "meta": r,
                    "outputs": {},
                }
            by_id[rid]["outputs"][p["provider_used"]] = r

    for rid in ordered_ids:
        entry = by_id[rid]
        meta = entry["meta"]
        lines.append(f"### `{rid}` (`{meta['category']}`)")
        lines.append(f"- **English:** {meta['english']}")
        lines.append(f"- **Expected Hinglish:** {meta['expected_hinglish']}")
        lines.append(f"- **Must preserve:** {meta['must_preserve_meaning']}")
        lines.append("")
        lines.append("| Model | Actual Output | Latency | Checks | Meaning | Naturalness | Completeness | Hinglish |")
        lines.append("| --- | --- | :---: | --- | :---: | :---: | :---: | :---: |")

        for p in payloads:
            pname = p["provider_used"]
            r = entry["outputs"].get(pname)
            if r is None:
                lines.append(f"| `{pname}` | _missing_ | N/A | N/A | _/5 | _/5 | _/5 | _/5 |")
            elif r["status"] == "ok":
                out = r["actual_output"].replace("|", "\\|")
                missing = (r.get("checks") or {}).get("missing_terms", [])
                checks = f"missing={','.join(missing)}" if missing else "terms=ok"
                lines.append(
                    f"| `{pname}` | {out} | {r['latency_sec']}s | {checks} | _/5 | _/5 | _/5 | _/5 |"
                )
            else:
                err = str(r["error"]).replace("|", "\\|")
                lines.append(f"| `{pname}` | **ERROR:** {err} | {r['latency_sec']}s | failed | _/5 | _/5 | _/5 | _/5 |")
        lines.append("")

    lines.extend(
        [
            "## Critical Meaning-Changing Errors",
            "",
            "- _Record any hallucinated words, literal idiom translations, reversed meanings, or dropped technical terms per model after reviewing the side-by-side table above._",
            "",
            "## Recommendation",
            "",
            "- _Select the winning model (or prompt update) once all candidate models have completed and been scored._",
            "",
        ]
    )

    report = "\n".join(lines)
    comparison_path.write_text(report, encoding="utf-8")
    return report


def _default_compare_files() -> list[Path]:
    files: list[Path] = []
    if DEFAULT_RESULTS_PATH.is_file():
        files.append(DEFAULT_RESULTS_PATH)
    for path in sorted(BENCHMARK_DIR.glob("results_*.json")):
        if path not in files:
            files.append(path)
    return files


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run DubVoice translation benchmarks across Ollama models."
    )
    parser.add_argument(
        "--model",
        type=str,
        default=None,
        help="Optional Ollama model override (e.g. qwen3:4b, aya-expanse:8b). Does not modify .env.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional output JSON path. Defaults to results_<model>.json when --model is set.",
    )
    parser.add_argument(
        "--compare",
        type=Path,
        nargs="+",
        default=None,
        help="Specific result JSON files to include in comparison_report.md.",
    )
    parser.add_argument(
        "--compare-only",
        action="store_true",
        help="Only regenerate comparison_report.md from saved result files without running inference.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)

    if not args.compare_only:
        payload, out_path = run_benchmark(
            model_override=args.model,
            output_path=args.output,
        )
        print(f"Provider used: {payload['provider_used']}")
        print(
            f"Executed: {payload['total_tests']} | "
            f"Succeeded: {payload['succeeded']} | Failed: {payload['failed']}"
        )
        print(f"Saved results: {out_path}")

    compare_files = args.compare if args.compare else _default_compare_files()
    if compare_files:
        generate_comparison_report(compare_files, COMPARISON_REPORT_PATH)
        print(f"Saved comparison report: {COMPARISON_REPORT_PATH}")


if __name__ == "__main__":
    main()

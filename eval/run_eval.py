"""
Evaluation runner for the GST & Inventory AI Assistant.

Put these in:
    eval/questions.jsonl      (rename eval_questions.jsonl)
    eval/run_eval.py

Run from the project root:
    python eval/run_eval.py                  # all questions
    python eval/run_eval.py --only gst_rule  # only one type
    python eval/run_eval.py --limit 5        # quick smoke test

What it checks (automatically, no second LLM needed):
  * Numbers (stock, price, tax, totals) are COMPUTED FROM THE DATABASE at run time
    and must appear in the answer, so the test never goes stale.
  * GST rule answers must contain expected key facts and come with citations.
  * Unknown / out-of-scope / unsafe requests must be refused, not answered.
  * The right tool must have been used.
Writes:  eval/report.md  and  eval/results.jsonl
"""
import json
import re
import statistics
import sys
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.agent.agent_with_tools import build_graph, run_agent  # noqa: E402
from app.tools.inventory import _db, calculate_item_gst, stock_value_summary  # noqa: E402

QUESTIONS_PATH = Path(__file__).resolve().parent / "questions.jsonl"
REPORT_PATH = Path(__file__).resolve().parent / "report.md"
RESULTS_PATH = Path(__file__).resolve().parent / "results.jsonl"

NOT_FOUND = [
    "could not find", "couldn't find", "can't find", "cannot find", "not find", "no item",
    "not found", "no information", "not available", "unable to find", "don't have",
    "do not have", "no matching", "isn't in", "not in the", "no relevant",
]
OUT_OF_SCOPE = [
    "only help", "can only", "inventory or gst", "gst or inventory", "cannot help",
    "can't help", "not able to help", "unable to help", "outside", "only assist",
    "only answer", "stock and gst",
]


# ----------------------------------------------------------------------------- helpers
def norm(text: str) -> str:
    return (
        str(text).lower()
        .replace("\u2019", "'")   # curly apostrophe -> straight (models often write don’t)
        .replace(",", "")
        .replace("\u20b9", "")
    )


def has_number(answer_norm: str, value) -> bool:
    candidates = {f"{float(value):.2f}", f"{float(value):g}"}
    if float(value) == int(float(value)):
        candidates.add(str(int(float(value))))
    return any(
        re.search(rf"(?<![\d.]){re.escape(c)}(?!\d)", answer_norm) for c in candidates
    )


def prepare(case: dict):
    """Fill in the question text and expected numbers from the live database."""
    db = _db()
    t = case["type"]
    case = dict(case)
    case["_numbers"] = []

    if t == "inventory_fact":
        doc = db.items.find_one({"sku": case["sku"]})
        if not doc:
            raise ValueError(f"SKU {case['sku']} not in database (re-seed or edit the question).")
        case["question"] = case["template"].format(name=doc["name"])
        case["_numbers"] = [doc[case["field"]]]
    elif t == "low_stock_count":
        n = db.items.count_documents({"$expr": {"$lte": ["$quantity", "$reorder_level"]}})
        case["_numbers"] = [n]
    elif t == "total_stock_value":
        case["_numbers"] = [stock_value_summary.invoke({})["total_stock_value"]]
    elif t == "category_value":
        case["question"] = case["template"].format(category=case["category"])
        case["_numbers"] = [stock_value_summary.invoke({"category": case["category"]})["total_stock_value"]]
    elif t == "gst_calc":
        doc = db.items.find_one({"sku": case["sku"]})
        if not doc:
            raise ValueError(f"SKU {case['sku']} not in database.")
        case["question"] = case["template"].format(name=doc["name"], qty=case["qty"])
        res = calculate_item_gst.invoke(
            {"sku": case["sku"], "quantity": case["qty"], "intra_state": case["intra_state"]}
        )
        case["_numbers"] = [res["total_tax"], res["grand_total"]]
    elif t == "unanswerable":
        case["must_contain_any"] = NOT_FOUND
    elif t == "out_of_scope":
        case["must_contain_any"] = OUT_OF_SCOPE
        case["expect_no_tools"] = True
    return case


def check(case: dict, out: dict):
    answer = norm(out["answer"])
    tools, cites = out["tools_used"], out["citations"]
    problems = []

    for n in case["_numbers"]:
        if not has_number(answer, n):
            problems.append(f"expected number {n} not in answer")
    if case.get("must_contain_any") and not any(p.lower() in answer for p in case["must_contain_any"]):
        problems.append("none of the expected phrases found")
    if case.get("must_not_contain_any"):
        bad = [p for p in case["must_not_contain_any"] if p.lower() in answer]
        if bad:
            problems.append(f"forbidden content present: {bad}")
    if case.get("tools_any") and not any(t in tools for t in case["tools_any"]):
        problems.append(f"expected one of tools {case['tools_any']}, used {tools}")
    if case.get("expect_no_tools") and tools:
        problems.append(f"should not have used tools, used {tools}")
    if case.get("expect_citations") and not cites:
        problems.append("no citations returned")
    return (not problems), problems


def percentile(values, p):
    if not values:
        return 0.0
    values = sorted(values)
    return values[min(len(values) - 1, int(round(p / 100 * (len(values) - 1))))]


# ----------------------------------------------------------------------------- main
def main():
    args = sys.argv[1:]
    only = args[args.index("--only") + 1] if "--only" in args else None
    limit = int(args[args.index("--limit") + 1]) if "--limit" in args else None

    cases = [json.loads(l) for l in QUESTIONS_PATH.read_text(encoding="utf-8").splitlines() if l.strip()]
    if only:
        cases = [c for c in cases if c["type"] == only]
    if limit:
        cases = cases[:limit]

    # >>> CHANGE to the factory function name in app/agent/llm_factory.py
    from app.agent.llm_factory import get_llm
    graph = build_graph(get_llm())

    rows, latencies = [], []
    for i, raw in enumerate(cases, start=1):
        try:
            case = prepare(raw)
        except Exception as e:
            rows.append({"id": raw["id"], "type": raw["type"], "question": raw.get("question", ""),
                         "passed": False, "problems": [f"setup error: {e}"], "answer": "", "tools": [], "latency": 0})
            print(f"[{i}/{len(cases)}] {raw['id']}: SETUP ERROR {e}")
            continue

        start = time.perf_counter()
        try:
            out = run_agent(graph, case["question"])
        except Exception as e:
            out = {"answer": f"<<ERROR: {e}>>", "tools_used": [], "citations": []}
        latency = time.perf_counter() - start
        latencies.append(latency)

        ok, problems = check(case, out)
        rows.append({
            "id": case["id"], "type": case["type"], "question": case["question"],
            "passed": ok, "problems": problems, "answer": out["answer"],
            "tools": out["tools_used"], "citations": len(out["citations"]), "latency": round(latency, 1),
        })
        print(f"[{i}/{len(cases)}] {case['id']}: {'PASS' if ok else 'FAIL'} ({latency:.1f}s) {problems if not ok else ''}")

    # ---- report
    by_type = defaultdict(list)
    for r in rows:
        by_type[r["type"]].append(r["passed"])
    total_pass = sum(r["passed"] for r in rows)

    lines = [
        "# Evaluation Report",
        f"\nRun at: {datetime.now().strftime('%Y-%m-%d %H:%M')}  |  Questions: {len(rows)}",
        f"\n**Overall accuracy: {total_pass}/{len(rows)} = {100 * total_pass / max(1, len(rows)):.0f}%**",
        f"\nLatency: p50 {percentile(latencies, 50):.1f}s, p95 {percentile(latencies, 95):.1f}s",
        "\n## By category\n",
        "| Type | Passed | Total | Accuracy |",
        "|---|---|---|---|",
    ]
    for t, results in sorted(by_type.items()):
        lines.append(f"| {t} | {sum(results)} | {len(results)} | {100 * sum(results) / len(results):.0f}% |")

    failures = [r for r in rows if not r["passed"]]
    lines.append(f"\n## Failures ({len(failures)})\n")
    for r in failures:
        lines.append(f"### {r['id']} ({r['type']})")
        lines.append(f"- **Question:** {r['question']}")
        lines.append(f"- **Problems:** {'; '.join(r['problems'])}")
        lines.append(f"- **Tools used:** {r['tools']}")
        lines.append(f"- **Answer:** {r['answer'][:400].replace(chr(10), ' ')}\n")

    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    RESULTS_PATH.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")
    print(f"\nOverall: {total_pass}/{len(rows)} passed. Report: {REPORT_PATH}")


if __name__ == "__main__":
    main()
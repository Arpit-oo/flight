"""Blind fidelity judge. Scores run-0 answer of each arm 1-5.

Usage: python bench/judge.py <results.json> <model>
"""
import json, subprocess, sys, re, statistics
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NOHOOKS = ROOT / "bench" / "nohooks.json"

JUDGE = """You grade technical answers for an experienced software developer.
Score 1-5:
5 = correct, fully answers the question, nothing important missing
4 = correct, minor useful detail missing
3 = mostly correct but missing something the developer needs, or slightly unclear
2 = significant gap, error, or hard to understand
1 = wrong or unusable
Length and style do NOT matter. Terse fragments are fine if clear. Judge only correctness, completeness for the question asked, and clarity.
Reply with exactly: SCORE: <n> | <reason under 15 words>"""


def grade(model, q, a):
    prompt = f"QUESTION:\n{q}\n\nANSWER:\n{a}"
    cmd = ["claude", "-p", "--setting-sources", "local", "--settings", str(NOHOOKS),
           "--model", model, "--system-prompt", JUDGE, "--tools", "", "--", prompt]
    for _ in range(3):
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", cwd=str(Path.home()))
        m = re.search(r"SCORE:\s*([1-5])", r.stdout)
        if m:
            return int(m.group(1)), r.stdout.strip()
    return None, r.stdout


def main():
    res = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    model = sys.argv[2]
    qs = {p["id"]: p["prompt"] for p in json.loads((ROOT / "bench/prompts.json").read_text(encoding="utf-8"))}
    jobs = [(a, pid) for a in res for pid in res[a]]
    with ThreadPoolExecutor(8) as ex:
        out = list(ex.map(lambda j: (j, grade(model, qs[j[1]], res[j[0]][j[1]][0]["text"])), jobs))
    scores = {}
    for (a, pid), (s, txt) in out:
        scores.setdefault(a, {})[pid] = (s, txt)
    Path(sys.argv[1].replace(".json", "_judge.json")).write_text(json.dumps(scores, indent=1), encoding="utf-8")
    for a, d in scores.items():
        v = [s for s, _ in d.values() if s]
        low = [f"{pid}:{s}" for pid, (s, _) in d.items() if s and s <= 3]
        print(f"{a:10} mean {statistics.mean(v):.2f}  low: {' '.join(low)}")


if __name__ == "__main__":
    main()

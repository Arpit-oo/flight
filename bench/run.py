"""Benchmark output tokens per arm using real Claude usage counts.

Usage: python bench/run.py <model> <out.json> [arms comma list] [runs]
Arms: baseline, terse, caveman, flight (+ any skills/<name>/SKILL.md).
Append :level to pick a tier, e.g. flight:max, caveman:ultra.
Set CAVEMAN_SKILL to the caveman SKILL.md path to benchmark caveman.
"""
import json, subprocess, sys, statistics, os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CAVEMAN = Path(os.environ.get("CAVEMAN_SKILL", Path.home() / ".claude/plugins/cache/caveman/caveman/84cc3c14fa1e/skills/caveman/SKILL.md"))
NOHOOKS = ROOT / "bench" / "nohooks.json"
NOHOOKS.write_text('{"disableAllHooks":true}')

TERSE = "Answer concisely."
BASE = "You are Claude, a helpful AI assistant."


def skill_text(name):
    p = CAVEMAN if name == "caveman" else (ROOT / "skills" / name / "SKILL.md") if (ROOT / "skills" / name).exists() else ROOT / "bench/variants" / name / "SKILL.md"
    return p.read_text(encoding="utf-8")


def system_for(arm):
    if arm == "baseline":
        return BASE
    if arm == "terse":
        return TERSE
    name, _, level = arm.partition(":")
    extra = f"\n\nActive level: {level}." if level else ""
    return TERSE + "\n\n" + skill_text(name) + extra


def prompts():
    ps = json.loads((ROOT / "bench" / "prompts.json").read_text(encoding="utf-8"))
    return ps


def call(model, system, prompt):
    cmd = ["claude", "-p", "--setting-sources", "local", "--settings", str(NOHOOKS),
           "--model", model, "--system-prompt", system, "--output-format", "json",
           "--tools", "", "--", prompt]
    for _ in range(3):
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", cwd=str(Path.home()))
        try:
            d = json.loads(r.stdout)
            if not d.get("is_error"):
                u = d["usage"]
                return {"out": u["output_tokens"],
                        "in": u["input_tokens"] + u.get("cache_read_input_tokens", 0) + u.get("cache_creation_input_tokens", 0),
                        "text": d["result"]}
        except Exception:
            pass
    return {"out": None, "in": None, "text": "ERROR " + r.stdout[:300] + r.stderr[:300]}


def main():
    model, outp = sys.argv[1], sys.argv[2]
    arms = sys.argv[3].split(",") if len(sys.argv) > 3 else ["baseline", "terse", "caveman", "flight"]
    runs = int(sys.argv[4]) if len(sys.argv) > 4 else 1
    ps = prompts()
    jobs = [(a, p, k) for a in arms for p in ps for k in range(runs)]
    with ThreadPoolExecutor(8) as ex:
        res = list(ex.map(lambda j: (j, call(model, system_for(j[0]), j[1]["prompt"])), jobs))
    out = {}
    for (a, p, k), r in res:
        out.setdefault(a, {}).setdefault(p["id"], []).append(r)
    Path(outp).write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    report(out)


def report(out):
    base = "terse" if "terse" in out else None
    print(f"{'arm':10} {'sum_out':>8} {'median':>7} {'sys_in':>7} {'vs_terse':>9}")
    tsum = None
    if base:
        tsum = sum(statistics.mean(x["out"] for x in v if x["out"]) for v in out[base].values())
    for a, d in out.items():
        s = sum(statistics.mean(x["out"] for x in v if x["out"]) for v in d.values())
        med = statistics.median(statistics.mean(x["out"] for x in v if x["out"]) for v in d.values())
        sin = statistics.median(x["in"] for v in d.values() for x in v if x["in"])
        rel = f"{(s / tsum - 1) * 100:+.0f}%" if tsum else ""
        print(f"{a:10} {s:8.0f} {med:7.0f} {sin:7.0f} {rel:>9}")
        if sin > 10000:
            print(f"  WARNING: {a} system input {sin:.0f} tokens; run looks contaminated (tools/hooks/CLAUDE.md leaked). Discard.")


if __name__ == "__main__":
    if sys.argv[1] == "report":
        report(json.loads(Path(sys.argv[2]).read_text(encoding="utf-8")))
    else:
        main()

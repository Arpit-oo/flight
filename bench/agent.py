"""Agentic benchmark: fix bug in fixture repo with tools. Measures total tokens.

Usage: python bench/agent.py <model> <runs> <arm,arm,...>
Arm 'none' = default Claude Code prompt only. Others append skill text.
"""
import json, os, subprocess, sys, shutil, tempfile, statistics
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "bench" / "fixture" / "shop"
NOHOOKS = ROOT / "bench" / "nohooks.json"
CAVEMAN = Path(os.environ.get("CAVEMAN_SKILL", Path.home() / ".claude/plugins/cache/caveman/caveman/84cc3c14fa1e/skills/caveman/SKILL.md"))
TASK = "Tests in test_pricing.py fail. Find the bug and fix it. Verify."


def skill(arm):
    if arm == "none":
        return None
    name, _, level = arm.partition(":")
    p = CAVEMAN if name == "caveman" else ROOT / "skills" / name / "SKILL.md"
    return p.read_text(encoding="utf-8") + (f"\n\nActive level: {level}." if level else "")


def run(model, arm):
    d = Path(tempfile.mkdtemp(prefix="flt_"))
    shutil.copytree(FIX, d / "shop")
    w = d / "shop"
    cmd = ["claude", "-p", "--setting-sources", "local", "--settings", str(NOHOOKS),
           "--model", model, "--output-format", "json", "--dangerously-skip-permissions",
           "--tools", "Bash,Read,Edit,Grep,Glob"]
    s = skill(arm)
    if s:
        cmd += ["--append-system-prompt", s]
    cmd += ["--", TASK]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", cwd=str(w))
    try:
        j = json.loads(r.stdout)
        u = j["usage"]
    except Exception:
        return None
    t = subprocess.run([sys.executable, "test_pricing.py"], capture_output=True, text=True, cwd=str(w)).stdout
    ok = "FAIL" not in t and "PASS" in t
    shutil.rmtree(d, ignore_errors=True)
    return {"out": u["output_tokens"],
            "in_new": u["input_tokens"] + u.get("cache_creation_input_tokens", 0),
            "in_cached": u.get("cache_read_input_tokens", 0),
            "turns": j.get("num_turns"), "ok": ok, "cost": j.get("total_cost_usd"),
            "final": j.get("result", "")}


def main():
    model, runs, arms = sys.argv[1], int(sys.argv[2]), sys.argv[3].split(",")
    jobs = [a for a in arms for _ in range(runs)]
    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(lambda a: (a, run(model, a)), jobs))
    by = {}
    for a, r in res:
        if r:
            by.setdefault(a, []).append(r)
    Path(ROOT / "bench" / f"agent_{model}.json").write_text(json.dumps(by, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{'arm':10} {'n':>2} {'ok':>3} {'out':>6} {'in_new':>7} {'in_cache':>8} {'turns':>5} {'final_len':>9}")
    for a, v in by.items():
        m = lambda k: statistics.mean(x[k] for x in v)
        fl = statistics.mean(len(x["final"]) for x in v)
        print(f"{a:10} {len(v):2} {sum(x['ok'] for x in v):3} {m('out'):6.0f} {m('in_new'):7.0f} {m('in_cached'):8.0f} {m('turns'):5.1f} {fl:9.0f}")


if __name__ == "__main__":
    main()

# flight

**Flight protocol for Claude Code: answer first, say it once, short and correct.**

`flight` is a token-saving response style built from two real-world brevity standards:

- **ICAO air traffic control phraseology** (Doc 9432 / Doc 4444): radio time is scarce, so every transmission is short, standard, and said once. Fixed prowords replace sentences. Critical instructions get a readback.
- **ASD-STE100 Simplified Technical English**: the aerospace maintenance writing standard. One word = one meaning, short common words, same term every time, max 20 words per sentence.

It is a direct alternative to [caveman](https://github.com/JuliusBrussee/caveman). On our benchmark it produced fewer output tokens than caveman at every tier. Its quality scores were close to caveman's, slightly lower in most comparisons. See [Results](#results) and [Is it better than caveman?](#is-it-better-than-caveman).

## Install

As a plugin:

```
/plugin marketplace add Arpit-oo/flight
/plugin install flight@flight
```

Or copy the skill by hand:

```bash
mkdir -p ~/.claude/skills/flight
curl -o ~/.claude/skills/flight/SKILL.md https://raw.githubusercontent.com/Arpit-oo/flight/main/skills/flight/SKILL.md
```

## Use

| Command | Effect |
|---|---|
| `/flight` | Turn on at level `full` (default) |
| `/flight lite` | Full grammatical STE sentences, ≤8-line explanations. For human-facing text |
| `/flight max` | ≤2-line explanations, code-only code answers, abbreviations |
| `stop flight` / `normal mode` | Turn off |

Use only one brevity skill at a time. Running flight and caveman together wastes the instruction tokens of both.

## How it works

Most of caveman's savings come from word-level compression: it drops articles and filler. Our tests showed that most waste is at the **content level**: answers include background, alternatives, extra tips, recaps, setup steps, and code comments that nobody asked for. Flight attacks that first.

| Mechanism | Source | What it cuts |
|---|---|---|
| Line 1 = answer, no preamble | ATC: message content first | Intro sentences, restated questions |
| Scope = question, one best solution | ATC: transmit only what receiver needs | Background, alternatives, "also consider" |
| Length budget (≤4 lines + code) | ATC: short transmissions | Over-explaining. **Biggest single gain in tests** |
| Think before keying mic | ATC radio discipline | Visible "wait, actually…" self-corrections |
| Prowords: AFFIRM, NEGATIVE, WILCO, UNABLE, CONFIRM, CORRECTION | ICAO phraseology | Whole sentences for yes/no/will-do/can't |
| Short common words, one meaning, same term each time | STE dictionary rules | Long words, synonym drift |
| Cablese: drop articles/filler, `→` `=` `vs` | Telegraph style | Grammar overhead |
| Sterile cockpit: no narration between tool calls | Aviation sterile-cockpit rule | "Let me now…" chatter in agent work |
| Read narrow, never re-read, quiet commands, batch calls | — | **Input** tokens from tool results |
| Readback before destructive steps | ATC readback | Nothing. It stays verbose on purpose, for safety |

**What we kept from STE and what we didn't.** Full STE grammar keeps articles and complete sentences. In our tests (v2 → v3) that made answers about 25% *longer*. Flight keeps the STE vocabulary rules and drops the grammar rules, except at the `lite` level.

**Smaller instructions.** The skill adds about 1,000 tokens to each call. Caveman adds about 1,450. Flight ships no always-on hook: it loads when you invoke it.

## Results

All numbers come from real Claude usage counts (`output_tokens` in `claude -p --output-format json`), not a tokenizer estimate. They use 20 developer prompts (caveman's own benchmark set) and 2–3 runs per prompt per arm. The control arm is `Answer concisely.`: every skill gets that same instruction plus its own text, so the delta isn't inflated by comparing against a verbose baseline. Quality is a blind 1–5 judge (Sonnet) that scores correctness and completeness only, not length.

### Default level vs caveman default

| Model | Arm | Output tokens vs terse | Judge (1–5) |
|---|---|---|---|
| Haiku | caveman | −36% | 4.30 |
| Haiku | flight | −58% | 4.20 |
| Sonnet | caveman | −18% | 4.55 |
| Sonnet | flight | −44% | 4.30 |

### Tiers

Haiku, 2 runs. Flight tiers come from `tiers3_haiku`; caveman tiers come from `tiers_haiku`. Each is measured against the terse control in its own run.

| Tier pair | caveman: tokens / judge | flight: tokens / judge |
|---|---|---|
| lite vs lite | −26% / 4.40 | **−54%** / 4.10 |
| full vs full (default) | −30% / 4.10 | **−53%** / 4.20 |
| ultra vs max | −38% / 4.30 | **−67%** / 3.95 |
| plain "Answer concisely." | 0% / 4.55–4.70 | — |

Flight `lite` saves about as much as `full`. The two differ in readability (full sentences), not in token count.

### Agent work (tools on)

Task: fix a real bug in a small Python repo (`bench/fixture/shop`). Haiku, 3 runs per arm, with Claude Code's default system prompt and the skill appended.

| Arm | Bug fixed | Turns | New input tokens | Output tokens |
|---|---|---|---|---|
| no skill | 3/3 | 9.3 | 744k | 2,647 |
| caveman | 3/3 | 10.7 | 676k | 2,974 |
| flight (pre-tier version) | 3/3 | 7.3 | 430k | 2,277 |

Fewer turns came from fewer reads and re-reads. This test has only 3 runs on one task, so treat the agent numbers as directional.

## Is it better than caveman?

The claim we think the data supports:

> **Flight uses roughly 1.5–2× fewer output tokens than caveman at every tier, on two models. Its answer-quality scores are close to caveman's: slightly lower in most comparisons, higher in one.**

Not supported yet:

- **"Better quality."** Caveman scored higher in most pairs: lite 4.40 vs 4.10, ultra/max 4.30 vs 3.95, Sonnet default 4.55 vs 4.30–4.45. Flight scored higher only at Haiku default: 4.20 vs 4.10. Gaps are 0.1–0.35 points on single judge runs, so many may be noise. Both skills score below a plain "Answer concisely." prompt, which is the usual price of compression.
- **"Better everywhere."** We tested 20 single-turn dev questions and one small agent task, with Haiku and Sonnet only. Long sessions, other models, and non-coding work are untested.
- **"`max` is safe for everything."** `max` loses the most quality (judge about 4.0). Use it for quick lookups, not for code reviews or design questions.

## Reproduce

Requires the `claude` CLI, logged in. Runs use your plan's usage.

```bash
# text benchmark: arms are terse, baseline, caveman[:level], flight[:level]
CAVEMAN_SKILL=/path/to/caveman/skills/caveman/SKILL.md \
  python bench/run.py haiku bench/results/my_run.json terse,caveman,flight,flight:max 2

# blind quality judge for that run
python bench/judge.py bench/results/my_run.json sonnet

# agent benchmark: fix bug in fixture repo with tools on
python bench/agent.py haiku 3 none,caveman,flight
```

Runs disable hooks and user settings (`--setting-sources local`, `disableAllHooks`), so caveman/flight hooks or your CLAUDE.md can't contaminate the arms. If a run reports system input above 10k tokens, the isolation failed. Discard that run.

`bench/variants/` keeps earlier versions of the skill. `bench/results/` keeps raw outputs and judge scores for every run in this README.

## Limitations

- The judge is one model with one rubric. It does not replace a human reading the answers.
- The skill is tuned for coding work. Prose-heavy tasks (writing docs, emails) should use `lite` or turn flight off.
- Skill text is instructions, not enforcement. Long sessions can drift. Re-invoke `/flight` if answers grow.

## License

MIT

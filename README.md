# Verification-first agent loop on open-weight models, through OpenMausBot

A small, complete loop: a product owner's spec and acceptance checks are frozen first,
a writer bot writes the code, the checks run in a sandbox, and a judge bot on a different
model family audits the result. Nothing merges unless every gate passes. Both bots run in
[OpenMausBot](https://github.com/milind-soni/OpenMausBot) on local open-weight models.
No hosted model API is called anywhere in the loop.

Everything below was measured on one desktop. The raw logs are in `runs/`.

## What runs where

| Part | Choice |
|---|---|
| Bot harness | OpenMausBot 0.1.186, headless (`openmausbot serve`, `team apply`, `run`) |
| Engines | two `openai-compat` instances in OpenMausBot's `config.json`, pointing at local servers |
| Model server | llama.cpp build b12823, Vulkan backend, all layers on the GPU, context 8192, one slot |
| Writer | Qwen2.5-Coder 14B Instruct, Q4_K_M (Alibaba) |
| Judge | Gemma 3 12B it, Q4_K_M (Google) |
| Hardware | AMD Radeon RX 9070 16 GB (RADV, Mesa 25.2.8), Ryzen 7 5800X, 62 GB RAM, Linux Mint 22.3 |
| Check sandbox | Docker, `python:3.12-slim`, `--network none --read-only`, checks mounted read-only |

The two models do not fit on the card together, so the loop loads one at a time.

## The gates

1. **Lock.** `checks.lock` is a SHA-256 over the spec, the checks and the planted defect.
   The loop verifies it at the start and again right before the checks run. A changed file blocks the run.
2. **Canary.** Before any real work, the judge is shown a planted defect that passes all
   visible checks. It must reject it 3 times out of 3, or the run is blocked.
3. **Checks.** 6 visible and 7 hidden checks. A failed, skipped or missing check blocks merge
   (the loop compares the number of checks that ran with the number expected).
   The writer sees the visible checks. It only learns how many hidden checks failed.
4. **Independent audit.** The judge did not write the code and is a different model family.
   It must mark every spec rule and quote the code that implements it. The harness, not the
   judge, decides: every rule must be `ok` and every quote must really be in the file.
   Two audits must pass.
5. **Stops.** Attempt limit (5), token budget (150,000), and a stall stop (the same failure 3 times in a row).

Every step writes artifacts: prompt, reply, OpenMausBot export with transcript, check output,
and one ledger row per model call (`runs/<run>/ledger.jsonl`).

## Measured numbers

Generation speed, from llama.cpp's own `/metrics` counters, calls with 50 or more output tokens:

| Model | Calls | Tokens per second (median) | Range |
|---|---|---|---|
| Gemma 3 12B Q4_K_M | 34 | 58.9 | 58.4 to 59.7 |
| Qwen2.5-Coder 14B Q4_K_M | 17 | 55.6 | 55.1 to 56.8 |

Model load: 24 to 46 s cold, 3 to 5 s once the file is in the page cache.

The merged run (`run-7`): 22,904 tokens in and out, about 76 s of model time including loads,
1 writer attempt, 3 canary audits, 2 real audits. All 12 runs together: 52 model calls, 178,973 tokens.
The cost was electricity only.

Planted defect, rejected by the judge:

| Judge version | Rejected |
|---|---|
| v1: "reply with a verdict" | 0 of 5 |
| v2 and later: rule-by-rule audit with quoted code, checked by the harness | 21 of 23 |

## Failed loops and the fixes

All of these are in the git history and in `runs/`.

1. **`run-1` (and `run-1b` to `run-1e`): the judge accepted the planted defect, 5 of 5.**
   It answered `{"verdict": "accept"}` in 20 tokens. Fix: the judge no longer gives a verdict.
   It audits each rule and quotes code, and the harness checks the quotes and decides.
2. **`run-2`: the writer repeated one bug 4 times.** Each attempt is a new OpenMausBot
   conversation, so the writer never saw the code it was asked to fix. Fix: the retry prompt
   includes the rejected code. The stall stop fired as designed.
3. **`run-3`: visible checks passed, hidden checks failed 3 times.** "2 hidden checks failed"
   gave the writer nothing to act on. Fix: on a hidden failure the judge audits the code and
   the rule numbers it suspects go back to the writer. The hidden checks stay hidden.
4. **`run-4`: blocked at the canary.** The judge accepted the planted defect in 1 of 3 trials.
   No fix: this is the gate doing its job. This is why one reject is not enough.
5. **`run-5`: one visible check failed 3 times in a row.** The check output did not show the
   input that broke the code. Fix: the retry prompt includes the source of the failing visible check.
6. **`run-6`: all 12 checks passed on attempt 1, and the judge rejected 5 times.**
   A false reject: for a rule that only describes the input, the judge quoted the spec, not the code.
   Fix: the audit prompt says where evidence for such rules comes from.
7. **`run-7`: merged.** Canary 3 of 3, 12 of 12 checks, 2 of 2 audits.

## What this loop still gets wrong

- **The merged code had a bug that every gate missed (fixed after the run).** The spec says two
  readings with the same timestamp and value count as one reading, and fewer than two readings give `{}`.
  `daily_energy([("2026-03-01T10:00:00", 5), ("2026-03-01T10:00:00", 5)])` returned
  `{"2026-03-01": 0}`. No check covered it and both audits marked the rule `ok`.
  A seventh hidden check now covers it and the checks were re-locked. That check failed on the
  run-7 code first, then `merged/solution.py` was fixed by hand to drop exact duplicates before
  the "fewer than two readings" rule. That hand fix did not go through the loop, so
  `merged/verification.json` still records run-7 against the old lock.
- **The judge misses.** 21 of 23 is not 23 of 23. Quote checking proves the quote exists, not that it implements the rule.
- **The writer does not use tools.** It returns the file in its reply and the loop writes it.
  The engines are set with `tools: false`. Tool calling on these models through OpenMausBot is untested here.
- **One task, one machine, small models.** The numbers say nothing about larger tasks.
- **"Merge" is a file copy** to `merged/` with `verification.json`, not a pull request in CI.

## Runbook: rebuild from a clean clone

Needs: Linux, a Vulkan GPU with about 11 GB free, Docker, Python 3.10+, Node 24+.

```bash
git clone <this repo> agent-loop-demo && cd agent-loop-demo

# 1. Model server (official llama.cpp Vulkan build)
mkdir -p tools/llama models logs
curl -fL -o tools/llama.tar.gz https://github.com/ggml-org/llama.cpp/releases/download/b12823/llama-b12823-bin-ubuntu-vulkan-x64.tar.gz
tar -xzf tools/llama.tar.gz -C tools/llama
tools/llama/llama-b12823/llama-server --list-devices      # must show your GPU

# 2. Models (16.3 GB)
curl -fL -C - -o models/qwen2.5-coder-14b-instruct-q4_k_m.gguf https://huggingface.co/Qwen/Qwen2.5-Coder-14B-Instruct-GGUF/resolve/main/qwen2.5-coder-14b-instruct-q4_k_m.gguf
curl -fL -C - -o models/gemma-3-12b-it-Q4_K_M.gguf https://huggingface.co/unsloth/gemma-3-12b-it-GGUF/resolve/main/gemma-3-12b-it-Q4_K_M.gguf

# 3. OpenMausBot, with its data kept in this folder
npm install -g openmausbot@0.1.186
mkdir -p omb-data && cp team/omb-config.instances.json omb-data/config.json && chmod 600 omb-data/config.json
nohup openmausbot serve --port 18799 --data-dir "$PWD/omb-data" --no-open --no-pair --local > logs/omb-serve.log 2>&1 &
sleep 25 && openmausbot models --port 18799               # must list local-writer and local-judge
openmausbot team apply team/team.yaml --port 18799        # creates the Writer and Judge bots

# 4. Run the loop
docker pull python:3.12-slim
python3 loop/loop.py --name my-run                        # exit code 0 only when merged
python3 loop/loop.py --name my-canary --canary-trials 5   # only measure the judge
```

**Resume after a failed run.** Runs are independent and keep no state except their artifacts.
Read `runs/<run>/result.json` for the stop reason, then start a new run with a new `--name`.
If a run was killed, a model server may still be loaded: `cat runs/.writer.pid runs/.judge.pid` and stop those processes.

**Change the checks.** Edit files under `task/`, `checks/` or `planted/`, update the counts in
`loop/config.json` (`expected_checks`), then re-lock:

```bash
python3 -c "import importlib.util as u;s=u.spec_from_file_location('l','loop/loop.py');m=u.module_from_spec(s);s.loader.exec_module(m);open('checks.lock','w').write(m.tree_hash()+'\n')"
```

Re-locking is a product owner action. The loop never does it.

## Layout

```
task/spec.md              the spec, frozen
checks/visible, hidden    acceptance checks, frozen
planted/solution.py       the planted defect for the canary
checks.lock               SHA-256 over the three folders above
loop/loop.py              the loop (Python standard library only)
loop/config.json          models, ports, limits
team/team.yaml            the OpenMausBot team file (Writer, Judge)
team/omb-config.instances.json   the two local engines
runs/                     every run: prompts, replies, transcripts, check output, ledger
merged/                   the merged file and its verification record
```

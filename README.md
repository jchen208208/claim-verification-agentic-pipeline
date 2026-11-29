# Verifying Financial Claims with On-Device Models

**Accepted to NeurIPS 2026** as a poster at the workshop *On-Device Intelligence: Foundation Models
under Real-World Constraints* (ODI 2026), Sydney, 12 December 2026. The workshop is non-archival.

**Small on-device models with a cloud fallback match cloud-only accuracy at about half the cloud
cost.** On 1,700 held-out claims, our system verifies 76.8% correctly against 77.4% for the cloud
model alone (p = 0.583, not significant). It keeps 55.1% of claims on the device, and its cloud fees
are 51.9% of the cloud-only cost.

[Paper (PDF)](paper/accepted-poster-paper.pdf) · [Poster (PDF)](poster/poster.pdf)

## What it does

Our system checks financial claims about a company against its SEC filing and answers ENTAILED (the
filing supports the claim) or REFUTED. It is evaluated on the FINDVER benchmark
([yilunzhao/FinDVer](https://github.com/yilunzhao/FinDVer)). Small models on the device answer most
claims, and only the hard ones go to a cloud model. No model is trained or fine-tuned.

## How it works

1. **Retrieval on the device.** A BM25 keyword retriever picks 10 passages from the filing. Its
   recall is 75.16%, 5.4 points above the best retriever reported with FINDVER.
2. **Two local models.** `qwen2.5-coder:3b` and `qwen2.5-coder:7b`, run through Ollama, each give a
   verdict. If they agree, the claim stays local.
3. **Routing rules** decide which claims go to the cloud model, `deepseek-v4-flash`:
   - **Arithmetic claim → cloud.** A Python regex flags claims that need a calculation. Both local
     models fail these the same way, so they go straight to the cloud.
   - **Local models disagree → cloud**, unless the disagreement recheck keeps the claim local.
   - **Agreement recheck → cloud.** When both models say ENTAILED, the claim goes to the cloud if any
     of its numbers is missing from the filing or the 7B finds an unsupported detail.
   - **Disagreement recheck → local.** The 7B is called again. If it agrees with its original
     answer, the claim stays local and that answer is kept.

In the code, the agreement recheck is `src/audit_skill.py` and the disagreement recheck is
`src/arbiter.py`.

## Results

All 1,700 claims of the held-out `test.json` split, measured on one machine (AMD RX 7600 XT GPU,
Ollama 0.32.9). Full tables and caveats: `docs/paper_numbers.md` §2.31.

| system | accuracy | claims sent to the cloud | cost vs cloud only |
|---|---|---|---|
| Cloud model alone | 77.4% | 100% | 100% |
| Gate only (arithmetic rule + disagreement) | 75.8% | 53.4% | 56.6% |
| Our system (+ both rechecks) | **76.8%** | **44.9%** | **51.9%** |

- **Agreement can hide shared mistakes.** Both local models are Qwen, so they can agree on the same
  wrong answer. With the gate only, information-extraction (IE) claims kept on the device score 8.7
  points below the cloud, and IE is significantly below the cloud overall (p = 0.007). The agreement
  recheck cuts the gap to 4.1 points, and IE is no longer significantly below (p = 0.055).
- **It is slower.** Median 26.7 s per claim against 8.0 s for the cloud alone, on the GPU machine,
  because both local models run before routing can decide.
- **Measured and dropped:** an on-device arithmetic tool, splitting claims into sub-claims, embedding
  search, 20 passages instead of 10, and Qwen3 4B as the local model. Evidence in
  `docs/paper_numbers.md` §4.5.

## Next steps

- Pair local models from two families, such as Qwen with Llama or Gemma.
- Test on a second benchmark to see whether the results generalize.
- Re-run every arm on a new machine. Verdicts differ across machines, so this is a full re-run, not
  an extension of the workshop table.

## Setup

The benchmark data is not committed (1.3 GB, public). Clone it into the project root at the commit
this project used:

```bash
git clone https://github.com/yilunzhao/FinDVer.git
cd FinDVer && git checkout e8bb237 && cd ..
```

Turn Ollama auto-update off before any run. Each config carries `expect_ollama_version`, so a run
stops if the version changed. The cloud client reads its API key from the environment.

Run the test harness, then one config:

```bash
python3 test_scripts/test_harness.py && \
python3 run.py configs/<name>.json 2>&1 | tee logs/<name>.txt
```

## Layout

```
src/            pipeline: loader, retriever, routed loop, rechecks, clients
run.py          entry point, takes one config path
configs/        one config file per experiment
prompts/        versioned prompt templates
test_scripts/   test harness and one measurement script per reported number
docs/           working state, paper numbers, architecture plan, build log
paper/          LaTeX source, numbers as macros, accepted PDF
poster/         workshop poster: HTML source, render script, number check
FinDVer/        benchmark data, not tracked, see Setup
```

## License

Code: MIT, see `LICENSE`. Paper text, figures and tables in `paper/`: CC BY 4.0, see
`paper/LICENSE`. The NeurIPS style files are not covered by either. FINDVER carries its own MIT
license.

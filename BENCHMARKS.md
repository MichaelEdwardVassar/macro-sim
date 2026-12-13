# CPU benchmark controls

The one-step file contains 40 consecutive blocks of 60 quarters. The default 600-row budget used to select only the first ten worlds. It now draws one quarter per four-row interval with a fixed local random seed, covering all 40 worlds and different quarters of the year. An optional adversarial set is appended after sampling.

```sh
export PYTHONHASHSEED=0
python3 build_dataset_v51.py
python3 eval_v51_benchmarks.py --backend baselines_only --max-eval 2400 --mc-runs 0
python3 eval_v51_rollout_80q.py --backend baselines_only --horizon 80 --mc-runs 0
```

For the conditional Monte Carlo comparison, omit `--mc-runs 0`. The one-step evaluator replays the original history up to each selected quarter. It checks the four states, policy and target against the file before comparing any predictions. Use the standard file layout and the same simulator revision and hash seed for data generation and replay. For custom or reordered files, disable Monte Carlo. A Monte Carlo run observes the microstate, while the regressions see only the macro history and policy.

The additional ridge control uses the same training rows, feature normalization and selected penalty. It fits changes in dollars for land and house prices and converts those predictions back to percentages at the last observed price. All other predictions stay the same. Compare violation rates and per-variable errors alongside the mean scaled error. The stability horizon counts quarters before the first mean scaled level error above two. The scales are chosen by the model author.

The normal and stress suites measure prediction quality under different mixtures of worlds and policy settings. To isolate the effect of a single policy, start from matched worlds and hold the other policies fixed.

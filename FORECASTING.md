# Forecast data and scoring

Choose a format before building data. Use the same environment for all stages.

```sh
export SFC_FORECAST_SCHEMA=v51  # or housing
export PYTHONHASHSEED=0
python3 build_dataset_v51.py
python3 eval_v51_benchmarks.py --backend baselines_only --mc-runs 0
python3 eval_v51_rollout_80q.py --backend baselines_only --mc-runs 0
python3 -m unittest discover -s tests -p 'test_forecasting.py'
```

The default `v51-v2` keeps the 11 target names. Its legacy foreclosure total includes firm defaults. The optional `housing-v2` replaces that total with separate home foreclosures and firm defaults, and adds posted quarterly rent in dollars, active tenant count and entry purchases. Entry refers to a buyer holding less than 0.2 units. Prior lifetime ownership is unknown. The extra scales in `HOUSING_TARGETS` are proposed weights for the simulation and need calibration.

Regenerate all three JSONL files after changing simulator code. Each format has its own subdirectory in `data/` and `results/` and a distinct default checkpoint prefix. Existing unversioned datasets have incompatible labels. Use a fresh prefix if overriding `CKPT_PREFIX` or `--out`. The one-step and episode rows identify the format so a misplaced dataset fails before use.

## What the score measures

For valid predictions, the proposed reward is 0.60 times the exponential of negative mean scaled absolute error, plus up to 0.25 for direction and 0.15 for the complete response format (0.05 without the explanation). The direction term uses changes of at least 15% of each target scale. A zero guess misses a nonzero move. If no change is large enough, all predictions get the same direction credit. Missing fields, extra keys, booleans and non-finite values get zero reward.

For a fixed response format, matching the simulation maximizes reward. The unemployment–vacancy product and the medical frontier check remain descriptive diagnostics. Sector composition can lower average productivity, so mean productivity changes are signed. The supervised example describes only visible inputs before giving the answer.

## State updates

For a noisy anchor, the target removes 80% of the anchor error from the true one-quarter change. With a true price unchanged at $1,000 and a noisy reading of $1,100, the target next price is $1,020. Both price changes are percentages relative to the displayed anchor, rounded to two decimal places. Expect small price reconstruction errors. Other changes are additive.

Training and evaluation use the same transition. The rollout records violations before applying feedback constraints, including nonnegative stocks. No upper cap is imposed on the bank capital ratio. These checks establish simulator consistency. Forecast quality still requires out-of-sample evaluation.

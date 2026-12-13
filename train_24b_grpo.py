"""
train_24b_grpo.py
3-Stage 24B Trainer (SFT -> 1-Step Perturbed GRPO -> 4-Quarter Chained GRPO)
Includes native TRL 1.19 / vLLM 0.34 rollout compatibility shim & checkpoint resume.
"""
from __future__ import annotations
import argparse
import copy
import json
import math
import random
import re
from pathlib import Path
from typing import Any, Dict, List, Tuple

from build_dataset_v51 import (
    SYSTEM_PROMPT_V51,
    SCALES_V51_FULL,
    TARGET_KEYS_V51,
    compute_deltas_v51,
    integrate_step_v51,
)

DEFAULT_MODEL = "mistralai/Magistral-Small-2507"

LEVEL_ANCHOR_SCALES: Dict[str, float] = {
    "unemployed": 15.0,
    "unfilled_vacancies": 12.0,
    "land_price_usd": 220.0,
    "house_price_usd": 140.0,
    "mortgages_total_k": 18.0,
    "foreclosures": 3.0,
    "inflation_ann_pct": 2.5,
    "capex_rd_k": 14.0,
    "bank_car_pct": 0.9,
    "med_frontier_tfp": 0.018,
    "economy_mean_tfp": 0.015,
}


def parse_pred_v51(text: str) -> Tuple[Dict[str, float] | None, bool]:
    has_cot = bool(re.search(r"(\[THINK\].*?\[/THINK\]|<think>.*?</think>)", text, flags=re.DOTALL))
    m = re.search(r"```json\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
    if not m:
        return None, has_cot
    try:
        obj = json.loads(m.group(1))
        if all(k in obj and isinstance(obj[k], (int, float)) for k in TARGET_KEYS_V51):
            return {k: float(obj[k]) for k in TARGET_KEYS_V51}, has_cot
    except Exception:
        pass
    return None, has_cot


def score_single_delta(pred: Dict[str, float] | None, has_cot: bool, truth: Dict[str, float]) -> float:
    if pred is None:
        return 0.0
    r_fmt = 0.15 if has_cot else 0.05
    mean_err = sum(abs(pred[k] - truth[k]) / SCALES_V51_FULL[k] for k in TARGET_KEYS_V51) / len(TARGET_KEYS_V51)
    r_acc = 0.45 * math.exp(-mean_err)

    hits, active = 0, 0
    for k, s in SCALES_V51_FULL.items():
        if abs(truth[k]) >= 0.15 * s:
            active += 1
            if (pred[k] >= 0) == (truth[k] >= 0):
                hits += 1
    r_dir = 0.25 * (hits / max(1, active))

    r_bev = 0.075 if (pred["d_unemployed"] * pred["d_vacancies"] <= 2.0) else 0.0
    tfp_viol = max(0.0, -pred["d_mean_tfp"]) + max(0.0, -pred["d_med_tfp"])
    r_tfp = 0.075 * math.exp(-tfp_viol / 0.002)
    return round(r_fmt + r_acc + r_dir + r_bev + r_tfp, 5)


def sfc_v51_1step_reward(completions: List[Any], ground_truth: List[Dict[str, float]], **kwargs) -> List[float]:
    out: List[float] = []
    for comp, truth in zip(completions, ground_truth):
        txt = comp[0]["content"] if isinstance(comp, list) else str(comp)
        pred, has_cot = parse_pred_v51(txt)
        out.append(score_single_delta(pred, has_cot, truth))
    return out


def passthrough_chained_reward(completions: List[Any], chained_4q_reward: List[float], **kwargs) -> List[float]:
    return [float(r) for r in chained_4q_reward]


def _load_gpu_stack():
    from datasets import load_dataset
    from unsloth import FastLanguageModel
    from trl import SFTTrainer, SFTConfig, GRPOTrainer, GRPOConfig
    try:
        from trl.experimental.openenv import generate_rollout_completions
    except ImportError:
        from vllm import SamplingParams

        def generate_rollout_completions(trainer, prompt_texts: List[str]) -> List[Dict[str, Any]]:
            sp = SamplingParams(
                temperature=getattr(trainer.args, "temperature", 0.9),
                top_p=getattr(trainer.args, "top_p", 0.95),
                max_tokens=trainer.args.max_completion_length,
                logprobs=1,
            )
            vllm_engine = getattr(trainer, "llm", None) or trainer.vllm_client
            outs = vllm_engine.generate(prompt_texts, sampling_params=sp, use_tqdm=False)
            results: List[Dict[str, Any]] = []
            for o in outs:
                seq = o.outputs[0]
                comp_ids = list(seq.token_ids)
                lps = [
                    float(step_dict[tok_id].logprob) if (step_dict and tok_id in step_dict) else 0.0
                    for tok_id, step_dict in zip(comp_ids, seq.logprobs or [])
                ]
                results.append({
                    "prompt_ids": list(o.prompt_token_ids),
                    "completion_ids": comp_ids,
                    "logprobs": lps,
                })
            return results

    return load_dataset, FastLanguageModel, SFTTrainer, SFTConfig, GRPOTrainer, GRPOConfig, generate_rollout_completions


def make_4q_chained_rollout_func(tokenizer, generate_rollout_completions, gamma: float = 0.92):
    step_rng = random.Random(2026)

    def chained_4q_rollout(prompts: List[Any], trainer) -> Dict[str, Any]:
        G = trainer.args.num_generations
        raw_meta = trainer._current_4q_meta
        if len(prompts) == len(raw_meta):
            prompts = [p for p in prompts for _ in range(G)]
            meta_batch = [m for m in raw_meta for _ in range(G)]
        else:
            meta_batch = raw_meta
        N = len(prompts)
        B = max(1, N // G)

        buffers: List[List[Dict[str, Any]]] = []
        for p in prompts:
            user_str = p[-1]["content"] if isinstance(p, list) else str(p)
            m_arr = re.search(
                r"TRAILING_4Q_STATE:\s*(\[.*?\])\s*ANNOUNCED_NEXT_QUARTER_POLICY:",
                user_str,
                flags=re.DOTALL,
            )
            buffers.append(json.loads(m_arr.group(1)))

        group_h_grad = [step_rng.choices([0, 1, 2, 3], weights=[0.15, 0.25, 0.30, 0.30])[0] for _ in range(B)]

        saved_prompt_ids: List[List[int]] = [[] for _ in range(N)]
        saved_comp_ids: List[List[int]] = [[] for _ in range(N)]
        saved_logprobs: List[List[float]] = [[] for _ in range(N)]
        step_parsed_preds: List[List[Tuple[Dict[str, float] | None, bool]]] = [[] for _ in range(N)]
        final_states: List[Dict[str, Any]] = [{} for _ in range(N)]
        parse_broken = [False] * N

        for h in range(4):
            step_prompt_texts: List[str] = []
            for i in range(N):
                pol_h = meta_batch[i]["policies_4q"][h]
                msgs = [
                    {"role": "system", "content": SYSTEM_PROMPT_V51},
                    {
                        "role": "user",
                        "content": (
                            f"TRAILING_4Q_STATE:\n{json.dumps(buffers[i], indent=2)}\n\n"
                            f"ANNOUNCED_NEXT_QUARTER_POLICY:\n{json.dumps(pol_h, indent=2)}"
                        ),
                    },
                ]
                step_prompt_texts.append(
                    tokenizer.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
                )

            rollout_outs = generate_rollout_completions(trainer, step_prompt_texts)

            for i, out in enumerate(rollout_outs):
                b_idx = i // G
                txt = tokenizer.decode(out["completion_ids"], skip_special_tokens=True)
                pred_d, has_cot = parse_pred_v51(txt)
                step_parsed_preds[i].append((pred_d, has_cot))

                if h == group_h_grad[b_idx]:
                    saved_prompt_ids[i] = out["prompt_ids"]
                    saved_comp_ids[i] = out["completion_ids"]
                    saved_logprobs[i] = out["logprobs"]

                pol_h = meta_batch[i]["policies_4q"][h]
                if pred_d is None:
                    parse_broken[i] = True
                    used_d = {k: 0.0 for k in TARGET_KEYS_V51}
                else:
                    used_d = pred_d

                next_s = integrate_step_v51(buffers[i][-1], pol_h, used_d)
                buffers[i] = buffers[i][1:] + [next_s]
                if h == 3:
                    final_states[i] = next_s

        chained_rewards: List[float] = []
        weight_norm = sum(gamma ** h for h in range(4))

        for i in range(N):
            true_seq = meta_batch[i]["true_states_4q"]
            sim_prev = copy.deepcopy(meta_batch[i]["init_window_4q"][-1])
            disc_sum = 0.0
            for h in range(4):
                pred_d, has_cot = step_parsed_preds[i][h]
                step_truth_d = compute_deltas_v51(sim_prev, true_seq[h], damping=1.0)
                disc_sum += (gamma ** h) * score_single_delta(pred_d, has_cot, step_truth_d)
                used_d = pred_d if pred_d is not None else {k: 0.0 for k in TARGET_KEYS_V51}
                sim_prev = integrate_step_v51(sim_prev, meta_batch[i]["policies_4q"][h], used_d)

            r_traj = disc_sum / weight_norm
            if parse_broken[i]:
                r_terminal = 0.0
            else:
                true_q4 = true_seq[3]
                pred_q4 = final_states[i]
                lvl_mae = sum(
                    abs(float(pred_q4[k]) - float(true_q4[k])) / LEVEL_ANCHOR_SCALES[k]
                    for k in LEVEL_ANCHOR_SCALES
                ) / len(LEVEL_ANCHOR_SCALES)
                r_terminal = 0.25 * math.exp(-lvl_mae)

            chained_rewards.append(round((0.80 * r_traj) + r_terminal, 5))

        return {
            "prompt_ids": saved_prompt_ids,
            "completion_ids": saved_comp_ids,
            "logprobs": saved_logprobs,
            "chained_4q_reward": chained_rewards,
        }

    return chained_4q_rollout


def _latest_ckpt(out_dir: str) -> str | None:
    p = Path(out_dir)
    if not p.exists():
        return None
    ckpts = sorted(p.glob("checkpoint-*"), key=lambda x: int(x.name.split("-")[-1]))
    return str(ckpts[-1]) if ckpts else None


def load_24b_lora(FastLanguageModel, model_path: str, max_seq_len: int = 3072):
    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=model_path,
        max_seq_length=max_seq_len,
        load_in_4bit=True,
        fast_inference=True,
        gpu_memory_utilization=0.45,
    )
    if not hasattr(model, "peft_config"):
        model = FastLanguageModel.get_peft_model(
            model,
            r=32,
            target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
            lora_alpha=32,
            lora_dropout=0.0,
            use_gradient_checkpointing="unsloth",
            random_state=42,
        )
    return model, tokenizer


def run_stage1_sft(base_model: str, out_dir: str) -> None:
    load_dataset, FastLanguageModel, SFTTrainer, SFTConfig, _, _, _ = _load_gpu_stack()
    if (Path(out_dir) / "adapter_config.json").exists():
        print(f"[Skip] SFT adapter already completed at {out_dir}")
        return
    model, tokenizer = load_24b_lora(FastLanguageModel, base_model)
    ds = load_dataset("json", data_files={"train": "data/train_sfc_v51.jsonl"}, split="train")
    ds = ds.select(range(min(3500, len(ds))))

    def _fmt(ex):
        return {
            "text": tokenizer.apply_chat_template(
                ex["messages"] + [{"role": "assistant", "content": ex["completion_sft"]}],
                tokenize=False,
            )
        }

    trainer = SFTTrainer(
        model=model,
        processing_class=tokenizer,
        train_dataset=ds.map(_fmt),
        args=SFTConfig(
            output_dir=out_dir,
            dataset_text_field="text",
            per_device_train_batch_size=2,
            gradient_accumulation_steps=8,
            learning_rate=2e-5,
            num_train_epochs=1,
            bf16=True,
            logging_steps=10,
            save_strategy="steps",
            save_steps=100,
        ),
    )
    trainer.train(resume_from_checkpoint=_latest_ckpt(out_dir))
    model.save_pretrained(out_dir)
    tokenizer.save_pretrained(out_dir)


def run_stage2_grpo_1step(sft_dir: str, out_dir: str) -> None:
    load_dataset, FastLanguageModel, _, _, GRPOTrainer, GRPOConfig, _ = _load_gpu_stack()
    if (Path(out_dir) / "adapter_config.json").exists():
        print(f"[Skip] Stage-2 1Q-GRPO adapter already completed at {out_dir}")
        return
    model, tokenizer = load_24b_lora(FastLanguageModel, sft_dir)
    train_ds = load_dataset("json", data_files={"train": "data/train_sfc_v51.jsonl"}, split="train")
    eval_ds = load_dataset("json", data_files={"eval": "data/eval_sfc_v51.jsonl"}, split="eval")
    eval_ds = eval_ds.select(range(min(200, len(eval_ds))))

    trainer = GRPOTrainer(
        model=model,
        processing_class=tokenizer,
        reward_funcs=[sfc_v51_1step_reward],
        args=GRPOConfig(
            output_dir=out_dir,
            learning_rate=1e-5,
            beta=0.001,
            num_generations=8,
            per_device_train_batch_size=1,
            gradient_accumulation_steps=8,
            max_prompt_length=1856,
            max_completion_length=896,
            use_vllm=True,
            vllm_mode="colocate",
            bf16=True,
            logging_steps=5,
            save_steps=100,
            max_steps=400,
        ),
        train_dataset=train_ds,
        eval_dataset=eval_ds,
    )
    trainer.train(resume_from_checkpoint=_latest_ckpt(out_dir))
    model.save_pretrained(out_dir)
    tokenizer.save_pretrained(out_dir)


def run_stage3_grpo_4q_chained(grpo_1q_dir: str, out_dir: str) -> None:
    load_dataset, FastLanguageModel, _, _, GRPOTrainer, GRPOConfig, generate_rollout_completions = _load_gpu_stack()
    if (Path(out_dir) / "adapter_config.json").exists():
        print(f"[Skip] Stage-3 4Q-GRPO adapter already completed at {out_dir}")
        return

    class Chained4QGRPOTrainer(GRPOTrainer):
        def _prepare_inputs(self, generation_batch):
            if isinstance(generation_batch, list) and "policies_4q" in generation_batch[0]:
                self._current_4q_meta = generation_batch
            elif isinstance(generation_batch, dict) and "policies_4q" in generation_batch:
                n = len(generation_batch["policies_4q"])
                self._current_4q_meta = [
                    {
                        "init_window_4q": generation_batch["init_window_4q"][i],
                        "policies_4q": generation_batch["policies_4q"][i],
                        "true_states_4q": generation_batch["true_states_4q"][i],
                    }
                    for i in range(n)
                ]
            return super()._prepare_inputs(generation_batch)

    model, tokenizer = load_24b_lora(FastLanguageModel, grpo_1q_dir)
    ep_ds = load_dataset("json", data_files={"train": "data/train_episodes_4q_v51.jsonl"}, split="train")

    trainer = Chained4QGRPOTrainer(
        model=model,
        processing_class=tokenizer,
        reward_funcs=[passthrough_chained_reward],
        rollout_func=make_4q_chained_rollout_func(tokenizer, generate_rollout_completions, gamma=0.92),
        args=GRPOConfig(
            output_dir=out_dir,
            learning_rate=5e-6,
            beta=0.002,
            num_generations=8,
            per_device_train_batch_size=1,
            gradient_accumulation_steps=8,
            max_prompt_length=1856,
            max_completion_length=896,
            use_vllm=True,
            vllm_mode="colocate",
            bf16=True,
            logging_steps=5,
            save_steps=50,
            max_steps=250,
        ),
        train_dataset=ep_ds,
    )
    trainer.train(resume_from_checkpoint=_latest_ckpt(out_dir))
    model.save_pretrained(out_dir)
    tokenizer.save_pretrained(out_dir)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=["sft", "grpo_1q", "grpo_4q"], required=True)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--out", default="checkpoints/magistral_24b_sfc")
    args = parser.parse_args()

    if args.stage == "sft":
        run_stage1_sft(args.model, f"{args.out}_sft")
    elif args.stage == "grpo_1q":
        run_stage2_grpo_1step(f"{args.out}_sft", f"{args.out}_grpo_1q")
    else:
        run_stage3_grpo_4q_chained(f"{args.out}_grpo_1q", f"{args.out}_grpo")

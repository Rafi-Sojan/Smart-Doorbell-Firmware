"""Compare the door's default and one-setting improvements on synthetic days.

This runs the Python twin. Hardware measurements require play_scene.py and
board_check.py on an ESP32-S3.
"""
import json
import time
from pathlib import Path

import numpy as np

from door_scene import make_scene
from doorbell_twin import run_twin, Model, Detector, Door
from features import features
from score_scene import score, show

OUT = Path("reports")
WORD = "model_word.npz"
GESTURE = "model_gesture.npz"


def f1(result):
    a = result["actions"]
    return 2 * a["precision"] * a["recall"] / max(a["precision"] + a["recall"], 1e-12)


def day(number):
    audio, imu, truth = make_scene(24, 300, number)
    t = time.perf_counter()
    mfcc = features(audio.astype(np.float32) / 32767, 16000, 480, 320, 512, 40, 13).astype(np.float32)
    feature_seconds = time.perf_counter() - t
    return audio, imu, truth, mfcc, feature_seconds


def evaluate(data, settings):
    audio, imu, truth, mfcc, _ = data
    start = time.perf_counter()
    run = run_twin(24, WORD, GESTURE, settings, audio, imu, mfcc)
    elapsed = time.perf_counter() - start
    return run, score(run, truth), elapsed


def main():
    OUT.mkdir(exist_ok=True)
    # Select on day 1 only. Every candidate changes a single setting.
    d = day(1)
    base, baseline, base_time = evaluate(d, {})
    print("Day 1 baseline", flush=True)
    show(baseline)
    candidates = [{"word_thr": .9}, {"gest_thr": .9}, {"word_need": 3},
                  {"gest_need": 3}, {"word_thr": .7}, {"gest_thr": .7},
                  {"gest_thr": .85}, {"gest_thr": .95}, {"gest_cool": 3},
                  {"gest_cool": 4}, {"gest_cool": 5}, {"gest_hop": 5},
                  {"gest_hop": 15}, {"gest_hop": 20}, {"word_hop": 15},
                  {"word_hop": 20}, {"awake": 8}]
    best = ({}, base, baseline, base_time)
    trials = []
    for setting in candidates:
        run, result, elapsed = evaluate(d, setting)
        trials.append(dict(settings=setting, action_f1=f1(result), scores=result))
        # Maximize action F1 while keeping false wakes at or below baseline.
        def rank(s):
            acceptable = s["false_wakes_per_hour"] <= baseline["false_wakes_per_hour"]
            return (acceptable, f1(s), -s["false_wakes_per_hour"])
        if rank(result) > rank(best[2]):
            best = setting, run, result, elapsed
    settings, final, final_score, final_time = best
    print("Selected on day 1:", settings, flush=True)
    show(final_score)
    records = {"day1": dict(baseline=baseline, final=final_score,
                            host_feature_seconds=d[4], host_inference_seconds=[base_time, final_time])}
    for tag, run in (("baseline", base), ("final", final)):
        (OUT / f"twin_day1_{tag}.json").write_text(json.dumps(run, indent=2), encoding="utf-8")
    del d
    d = day(2)
    for tag, setting in (("baseline", {}), ("final", settings)):
        run, result, elapsed = evaluate(d, setting)
        print("Day 2", tag, flush=True)
        show(result)
        records.setdefault("day2", {})[tag] = result
        records["day2"][f"host_{tag}_seconds"] = elapsed
        (OUT / f"twin_day2_{tag}.json").write_text(json.dumps(run, indent=2), encoding="utf-8")
    records.update(selected_settings=settings, day1_trials=trials,
                   scope="Python twin on synthetic scenes; host timings are not ESP32 timings")
    (OUT / "stream_evaluation.json").write_text(json.dumps(records, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()

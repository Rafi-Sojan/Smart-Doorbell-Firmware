"""Measure host reference stages and estimate firmware memory and wire costs.

With --board-run, also calculate energy from actual board stage timings.
Energy uses datasheet currents and is an estimate, not a power measurement.
"""
import argparse
import json
import os
import time
from pathlib import Path

import numpy as np

from doorbell_twin import Model, Detector, Door
from features import features
from team_audio import get_clip
from team_motion import get_window

DATASHEET = "https://documentation.espressif.com/esp32_s3_datasheet_en.pdf"
VOLTAGE, IDLE_MA, ACTIVE_MA = 3.3, 32.9, 51.2


def timed(fn, n=100):
    fn()
    samples = []
    for _ in range(n):
        t = time.perf_counter_ns()
        fn()
        samples.append((time.perf_counter_ns() - t) / 1000)
    return dict(median_us=float(np.median(samples)), p95_us=float(np.percentile(samples, 95)), repetitions=n)


def model_bytes(path):
    with np.load(path, allow_pickle=False) as a:
        keys = [k for k in a.files if any(k.startswith(prefix) and k[len(prefix):].isdigit()
                                          for prefix in ("Wq", "bq", "W", "b"))]
        return sum(a[k].nbytes for k in keys)


def model_layer_count(path):
    with np.load(path, allow_pickle=False) as a:
        return sum(k.startswith("Wq") and k[2:].isdigit() for k in a.files)


def twin_wire_estimates():
    estimates = {}
    for day in (1, 2):
        run = json.loads(Path(f"reports/twin_day{day}_final.json").read_text(encoding="utf-8"))
        detections, actions = len(run["events"]), len(run["actions"])
        estimates[f"day{day}_final"] = dict(
            detections=detections,
            actions=actions,
            event_action_frame_bytes=detections * 27 + actions * 20,
            frames_per_second=(detections + actions) / 300.0,
            note="Python-twin estimate; board ESP-NN counts and final summary frame are not included",
        )
    return estimates


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--board-run", help="A valid play_scene.py run JSON")
    args = p.parse_args()
    audio = get_clip(24, 0, 16000, True)
    mf = features(audio, 16000, 480, 320, 512, 40, 13).astype(np.float32)
    imu = get_window(24, 0)
    word, gesture = Model("model_word.npz"), Model("model_gesture.npz")
    detector = Detector(["visitor", "other"], (), .8, 2, 1)
    door = Door(6)
    os.environ["HUB_LM"] = "none"
    from hub.app import battery_days
    from hub.reply import make_reply
    reading = dict(battery_v=3.7, temp_c=28, rings_per_day=12, wifi_rssi_dbm=-60, age_months=8)
    stages = {
        "mfcc_one_frame": timed(lambda: features(audio[:480], 16000, 480, 320, 512, 40, 13)),
        "word_inference": timed(lambda: word(mf)),
        "gesture_inference": timed(lambda: gesture(imu)),
        "detection_and_rules": timed(lambda: (detector.step(1, np.array([.9, .1])), door.on_event(1, "gesture", "wave"))),
        "battery_inference": timed(lambda: battery_days(reading)),
        "template_reply": timed(lambda: make_reply("ring", "word:go", 52, 12)),
    }
    runs_per_second = dict(mfcc=50.0, word=50 / 10, gesture=50 / 10,
                           detection=50 / 10 + 50 / 10)
    host_cpu_share_percent = {
        "mfcc": stages["mfcc_one_frame"]["median_us"] * runs_per_second["mfcc"] / 10000,
        "word": stages["word_inference"]["median_us"] * runs_per_second["word"] / 10000,
        "gesture": stages["gesture_inference"]["median_us"] * runs_per_second["gesture"] / 10000,
        "detection_and_rules_upper_bound": stages["detection_and_rules"]["median_us"]
        * runs_per_second["detection"] / 10000,
    }
    word_bytes, gesture_bytes = model_bytes("model_word.npz"), model_bytes("model_gesture.npz")
    word_layers, gesture_layers = model_layer_count("model_word.npz"), model_layer_count("model_gesture.npz")
    try:
        firmware = json.loads(Path("reports/firmware_build.json").read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        firmware = {}
    static_global = firmware.get("global_ram_bytes")
    feature_heap = (480 + 512 + 512 + 257 + 40 * 257 + 40 + 256 + 256 + 13 * 40) * 4
    aligned_model_copies = word_bytes + 32 * word_layers + gesture_bytes + 32 * gesture_layers
    # Array payloads only. Firmware, allocator, stacks, alignment and SDK overhead are additional.
    memory = dict(word_weight_bias_flash_bytes=word_bytes,
                  word_weight_bias_sram_request_bytes=word_bytes + 32 * word_layers,
                  gesture_weight_bias_flash_bytes=gesture_bytes,
                  gesture_weight_bias_sram_request_bytes=gesture_bytes + 32 * gesture_layers,
                  battery_float32_parameter_bytes=1281 * 4,
                  mlp_static_scratch_bytes=2 * 1024 + 2 * 1024 * 4,
                  audio_window_bytes=480 * 4, word_window_bytes=49 * 13 * 4,
                  gesture_window_bytes=100 * 6 * 4, crc_table_bytes=256 * 4,
                  feature_float_arrays_dynamic_bytes=feature_heap,
                  compiled_static_global_ram_bytes=static_global,
                  estimated_static_plus_feature_plus_sram_models_bytes=(static_global + feature_heap + aligned_model_copies)
                  if static_global is not None else None,
                  estimate_note="Static globals come from the compiler; MFCC heap and model-copy values are source/NPZ estimates. Excludes task stacks, fragmentation and SDK runtime allocations.")
    out = dict(scope="Host timings and estimated firmware array sizes; board measurements are included only with --board-run",
               host_stages=stages, host_runs_per_second=runs_per_second,
               host_cpu_share_percent=host_cpu_share_percent, memory=memory,
               wire=dict(input_bytes_per_20ms_tick=640 + 12 + 2 * 13,
                         input_bytes_per_300s=15000 * (640 + 12 + 2 * 13) + 13,
                         raw_audio_bytes_per_300s=16000 * 2 * 300,
                         raw_six_axis_int16_motion_bytes_per_300s=50 * 6 * 2 * 300,
                         raw_audio_and_motion_bytes_per_300s=16000 * 2 * 300 + 50 * 6 * 2 * 300,
                         detection_frame_bytes=27, action_frame_bytes=20,
                         twin_final_output_estimates=twin_wire_estimates(),
                         output_note="Board output includes the final summary frame; twin counts exclude it. Host control text is also excluded."),
               energy=dict(source=DATASHEET, voltage_v=VOLTAGE, idle_ma=IDLE_MA, active_ma=ACTIVE_MA,
                           assumptions="240 MHz modem-sleep WAITI vs single-core 32-bit access; radio clock gated. Board peripherals and flash/PSRAM may change current.",
                           formula="E = 3.3 * (0.0329 * duration_s + (0.0512 - 0.0329) * busy_s) joules"))
    if args.board_run:
        run = json.loads(Path(args.board_run).read_text(encoding="utf-8"))
        if run.get("source") != "board" or not run.get("valid"):
            raise SystemExit("A valid board run is required")
        s = run["summary"]
        duration = run["seconds"]
        busy = s["busy_total_us"] / 1e6
        if not 0 <= busy <= duration:
            raise SystemExit("Invalid busy duration")
        stage_keys = {"features": "feat_total_us", "word": "word_total_us",
                      "gesture": "gest_total_us", "detection": "detect_total_us",
                      "sending": "send_total_us"}
        stage_seconds = {name: s.get(key, 0) / 1e6 for name, key in stage_keys.items()}
        stage_seconds["framing_and_buffers"] = max(0, busy - sum(stage_seconds.values()))
        stage_counts = dict(features=s.get("feat_frames", 0), word=s.get("word_runs", 0),
                            gesture=s.get("gest_runs", 0), detection=s.get("word_runs", 0) + s.get("gest_runs", 0),
                            sending=s.get("events", 0) + s.get("actions", 0),
                            framing_and_buffers=s.get("frames_ok", 0))
        stage_avg_us = {name: (stage_seconds[name] * 1e6 / count if count else None)
                        for name, count in stage_counts.items()}
        stage_rates = {name: count / duration for name, count in stage_counts.items()}
        stage_rates["total_busy"] = 1 / duration
        stage_avg_us["total_busy"] = busy * 1e6
        cpu_share_percent = {name: seconds / duration * 100 for name, seconds in stage_seconds.items()}
        cpu_share_percent["total_busy"] = busy / duration * 100
        extra_watts = VOLTAGE * (ACTIVE_MA - IDLE_MA) / 1000
        replies = [r for r in run.get("hub_replies", []) if "error" not in r]
        reply_ms = [float(r["from_board_ms"]) for r in replies if "from_board_ms" in r]
        battery_ms = [float(r["timings_ms"]["battery"]) for r in replies if r.get("timings_ms", {}).get("battery") is not None]
        template_ms = [float(r["timings_ms"]["reply"]) for r in replies if r.get("timings_ms", {}).get("reply") is not None]
        summary_bytes = int(run.get("summary", {}).get("summary_frame_bytes", 0))
        total_bytes_out = int(s.get("bytes_out", 0)) + summary_bytes
        out["board"] = dict(source_run=str(Path(args.board_run)),
                            summary=s, stage_seconds=stage_seconds,
                            duration_s=duration, stage_counts=stage_counts,
                            stage_avg_us=stage_avg_us, stage_runs_per_second=stage_rates,
                            cpu_share_percent=cpu_share_percent,
                            memory=dict(sram_free_after_startup=run.get("info", {}).get("sram_free"),
                                        sram_largest_after_startup=run.get("info", {}).get("sram_largest"),
                                        psram_free_after_startup=run.get("info", {}).get("psram_free"),
                                        word_place=run.get("info", {}).get("word_place"),
                                        gesture_place=run.get("info", {}).get("gesture_place"),
                                        word_kernel=run.get("info", {}).get("word_kernel"),
                                        gesture_kernel=run.get("info", {}).get("gesture_kernel")),
                            wire=dict(bytes_into_board=s.get("bytes_in"),
                                      event_action_frame_bytes=s.get("bytes_out"),
                                      summary_frame_bytes=summary_bytes,
                                      total_bytes_out_including_summary=total_bytes_out,
                                      laptop_binary_bytes_sent=run.get("laptop", {}).get("bytes_sent")),
                            hub=dict(decisions=len(run.get("actions", [])),
                                     replies=len(reply_ms),
                                     decision_to_reply_avg_ms=float(np.mean(reply_ms)) if reply_ms else None,
                                     decision_to_reply_p95_ms=float(np.percentile(reply_ms, 95)) if reply_ms else None,
                                     battery_avg_ms=float(np.mean(battery_ms)) if battery_ms else None,
                                     template_avg_ms=float(np.mean(template_ms)) if template_ms else None,
                                     template_reply_host_median_us=stages["template_reply"]["median_us"]),
                            incremental_energy_j={k: v * extra_watts for k, v in stage_seconds.items()},
                            idle_baseline_j=VOLTAGE * IDLE_MA / 1000 * duration,
                            energy_j=VOLTAGE * (IDLE_MA / 1000 * duration
                            + (ACTIVE_MA - IDLE_MA) / 1000 * busy))
    Path("reports").mkdir(exist_ok=True)
    Path("reports/cost_estimates.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()

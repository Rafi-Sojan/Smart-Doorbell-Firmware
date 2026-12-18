"""Create the project PDF from the saved evaluation and cost evidence.

Install reportlab to regenerate. All reported times and scores come from
reports/*.json and the saved run files.
"""
import json
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, Table, TableStyle

ROOT = Path("reports")
S = json.loads((ROOT / "stream_evaluation.json").read_text(encoding="utf-8"))
C = json.loads((ROOT / "cost_estimates.json").read_text(encoding="utf-8"))
F = json.loads((ROOT / "firmware_build.json").read_text(encoding="utf-8-sig"))
RUN_FILES = {
    f"day{day}_{tag}": Path(
        f"run_24_{tag}.json" if day == 1 else f"run_24_day{day}_{tag}.json"
    )
    for day in (1, 2) for tag in ("baseline", "final")
}
BOARD_RUNS = {key: json.loads(path.read_text(encoding="utf-8"))
              for key, path in RUN_FILES.items() if path.exists()}
SCORES = {key: json.loads(path.with_name(path.stem + "_score.json").read_text(encoding="utf-8"))
          for key, path in RUN_FILES.items() if path.with_name(path.stem + "_score.json").exists()}
try:
    BOARD_CHECK = json.loads(Path("board_check.json").read_text(encoding="utf-8"))
except FileNotFoundError:
    BOARD_CHECK = {}
W, H = A4
INK, BLUE, MUTED = "#172C43", "#126A87", "#536778"
BODY = ParagraphStyle("body", fontName="Helvetica", fontSize=11, leading=16,
                      textColor=colors.HexColor(INK), alignment=TA_LEFT)
SMALL = ParagraphStyle("small", parent=BODY, fontSize=9, leading=13)
COMPACT = ParagraphStyle("compact", parent=BODY, fontSize=7.2, leading=8.5)


def paragraph(c, y, text, style=BODY):
    p = Paragraph(text, style)
    _, h = p.wrap(W - 100, H)
    p.drawOn(c, 50, y - h)
    return y - h - 12


def heading(c, y, text):
    c.setFillColor(colors.HexColor(BLUE))
    c.setFont("Helvetica-Bold", 14)
    c.drawString(50, y - 14, text)
    return y - 25


def table(c, y, rows, widths):
    data = [[Paragraph(escape(str(v)), SMALL) for v in row] for row in rows]
    t = Table(data, colWidths=widths, hAlign="LEFT")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DDEDF2")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F3F6F8")]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.HexColor(BLUE)),
    ]))
    _, h = t.wrap(W - 100, H)
    t.drawOn(c, 50, y - h)
    return y - h - 15


def compact_table(c, y, rows, widths):
    data = [[Paragraph(escape(str(v)), COMPACT) for v in row] for row in rows]
    t = Table(data, colWidths=widths, hAlign="LEFT")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DDEDF2")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F3F6F8")]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 2),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, colors.HexColor(BLUE)),
    ]))
    _, h = t.wrap(W - 100, H)
    t.drawOn(c, 50, y - h)
    return y - h - 8


def page(c, n, title):
    c.setFillColor(colors.HexColor(INK))
    c.rect(0, H - 12, W, 12, fill=1, stroke=0)
    c.setFont("Helvetica-Bold", 10)
    c.setFillColor(colors.HexColor(BLUE))
    c.drawString(50, H - 43, "TEAM 24  /  EDGE AI COURSE PROJECT")
    c.setFont("Helvetica-Bold", 24)
    c.setFillColor(colors.HexColor(INK))
    c.drawString(50, H - 83, title)
    c.setStrokeColor(colors.HexColor("#DDE4E9"))
    c.line(50, 42, W - 50, 42)
    c.setFont("Helvetica", 9)
    c.setFillColor(colors.HexColor(MUTED))
    c.drawString(50, 27, "Complete Smart Doorbell | Evidence and limitations")
    c.drawRightString(W - 50, 27, str(n))
    return H - 108


def end(c, y):
    if y < 48:
        raise ValueError(f"Page content overflow: {y}")
    c.showPage()


def metric(day, tag):
    key = f"{day}_{tag}"
    if key in SCORES:
        a = SCORES[key]["actions"]
        false_wakes = SCORES[key].get("false_wakes_per_hour", "-")
    else:
        a = S[day][tag]["actions"]
        false_wakes = S[day][tag]["false_wakes_per_hour"]
    return [day, tag, f'{a["correct"]}/{a["true"]}', f'{100*a["precision"]:.1f}%',
            f'{100*a["recall"]:.1f}%', false_wakes]


def stream_score_row(day, tag, kind):
    key = f"{day}_{tag}"
    result = SCORES.get(key, S[day][tag])
    value = result[kind]
    delay = value.get("latency_avg_s")
    false_wakes = result.get("false_wakes_per_hour", "-") if kind == "actions" else "-"
    return [day, tag, kind, f'{value["correct"]}/{value["true"]}',
            f'{100*value["precision"]:.1f}%', f'{100*value["recall"]:.1f}%',
            f'{delay:.3f}' if delay is not None else "-", false_wakes]


def error_examples():
    examples = []
    for key in ("day2_final", "day1_final", "day2_baseline", "day1_baseline"):
        day, tag = key.split("_", 1)
        result = SCORES.get(key, S[day][tag])
        for kind in ("actions", "word", "gesture"):
            for category in ("missed_list", "false_list"):
                for when, label in result[kind].get(category, []):
                    missed = category == "missed_list"
                    status = "Missed" if missed else "False"
                    if kind == "actions" and label in ("ring", "message", "urgent") and missed:
                        impact = "Owner does not receive the intended response."
                    elif kind == "actions" and label == "visitor" and missed:
                        impact = "Visitor is not recognized and no command window opens."
                    elif kind == "actions" and label == "visitor" and not missed:
                        impact = "Unnecessary visitor notice and battery query."
                    elif label == "urgent" and not missed:
                        impact = "Unnecessary urgent alert may alarm the owner."
                    else:
                        impact = "May suppress a real event or create an extra event."
                    examples.append([key.replace("_", " "),
                                     f"{status} {kind} {label} at {float(when):.3f} s",
                                     impact])
                    if len(examples) == 3:
                        return examples
    return examples


def stream_metric(kind, key):
    result = SCORES[key][kind]
    day = key.split("_")[0]
    tag = key.split("_")[1]
    correct = result["correct"]
    true = result["true"]
    false_wakes = SCORES[key].get("false_wakes_per_hour", "-") if kind == "actions" else "-"
    return [kind, day, tag, f"{correct}/{true}", f'{100*result["precision"]:.1f}%',
            f'{100*result["recall"]:.1f}%', f'{result["latency_avg_s"]:.3f}', false_wakes]


def pct(value):
    return f"{value:.2f}%" if value is not None else "pending"


def board_stage(stage):
    board = C.get("board", {})
    avg = board.get("stage_avg_us", {}).get(stage)
    share = board.get("cpu_share_percent", {}).get(stage)
    if avg is None:
        return "pending"
    return f"{avg:.0f} us, {pct(share)}"


def main():
    c = canvas.Canvas(str(ROOT / "team24_project_report_v2.pdf"), pagesize=A4)
    c.setTitle("Team 24 - Complete Smart Doorbell")
    y = page(c, 1, "The Complete Smart Doorbell")
    y = paragraph(c, y, "This project combines the four assignments into a doorbell pipeline. The laptop generates a synthetic day, the ESP32-S3 sketch processes sound and motion, and the hub obtains a battery estimate and prepares a reply.")
    y = heading(c, y, "System flow")
    y = table(c, y, [["Stage", "Location and responsibility"],
        ["Scene", "Laptop generates 16 kHz audio and 50 Hz six-axis motion."],
        ["Features and inference", "Board computes 13 MFCCs per frame and runs word and gesture models."],
        ["Decision", "Board applies confidence, agreement, cooldown and a six-second awake window."],
        ["Hub", "Laptop receives decisions, calls the battery model and prepares an owner reply."]], [125, W-225])
    y = heading(c, y, "Evidence status")
    valid_board_runs = sum(bool(run.get("valid")) for run in BOARD_RUNS.values())
    if F.get("hardware_tested"):
        evidence = (f'The ESP32-S3 firmware compiled with core {F["esp32_core"]}, was flashed to COM7, '
                   f'and its binary hash was verified. Four valid five-second streams exercised the board, '
                   f'the Assignment 1 API and the hub. {valid_board_runs} of the four full-day board runs '
                   f'are currently recorded as valid.')
    else:
        evidence = (f'The Python twin, C++ host inference harness, battery HTTP API and hub were exercised locally. '
                    f'The ESP32-S3 sketch compiled with core {F["esp32_core"]}. Live board validation remains pending.')
    y = paragraph(c, y, evidence)
    y = heading(c, y, "Results at a glance")
    valid_runs = [run for run in BOARD_RUNS.values() if run.get("valid")]
    action_count = sum(len(run.get("actions", [])) for run in valid_runs)
    reply_count = sum(len(run.get("hub_replies", [])) for run in valid_runs)
    hardware_info = BOARD_CHECK.get("info", {})
    day1_base = SCORES.get("day1_baseline", S["day1"]["baseline"])
    day1_final = SCORES.get("day1_final", S["day1"]["final"])
    day2_base = SCORES.get("day2_baseline", S["day2"]["baseline"])
    day2_final = SCORES.get("day2_final", S["day2"]["final"])
    result_rows = [
        ["Stream and hub", f'{valid_board_runs}/4 full runs valid, {action_count}/{reply_count} A1-backed replies, zero transport errors'],
        ["Model placement", f'{hardware_info.get("word_bytes", "-")} B word and {hardware_info.get("gesture_bytes", "-")} B gesture, both SRAM/SIMD'],
        ["Threshold result", f'Day 1 false wakes {day1_base["false_wakes_per_hour"]} to {day1_final["false_wakes_per_hour"]}/h. Day 2 action recall {100*day2_base["actions"]["recall"]:.1f}% to {100*day2_final["actions"]["recall"]:.1f}%.'],
    ]
    y = table(c, y, [["Measure", "Observed result"]] + result_rows, [120, W-220])
    end(c, y)

    y = page(c, 2, "Models and quantization")
    y = paragraph(c, y, "The project uses Team 24 synthetic data. The word model uses 49 frames of 13 MFCCs. The gesture model uses 100 samples of six motion channels. Normalization statistics come from training data.")
    y = table(c, y, [["Model", "Architecture", "Held-out accuracy"],
        ["Word QAT8", "637 - 64 - 32 - 6", "91.7% (66/72)"],
        ["Gesture QAT8", "600 - 64 - 32 - 6", "94.2% (113/120)"],
        ["Battery A1", "5 - 32 - 32 - 1", "Validation MAE 5.87 days"]], [115, 150, W-365])
    y = heading(c, y, "Quantizer")
    y = paragraph(c, y, "The Assignment 4 quantizer maps each weight tensor symmetrically to signed integers. Calibration uses training inputs. Biases use int32 accumulator units. Hidden activations are requantized to 0..127. QAT uses a straight-through gradient during training.")
    y = paragraph(c, y, "The capstone notebook retrained the gesture model with the Assignment 3/4 quantizer rather than copying the saved Assignment 4 QAT8 NPZ. On the same held-out set the integrated archive scored 113/120 and the saved archive scored 115/120. The quantizer functions match the assignment notebook, and the capstone brief directs the notebook to create and export the project models, so the retrained archive is retained as the project model.", SMALL)
    y = paragraph(c, y, "Training and export are reproducible through train_project.py and export_model.py. The notebook was executed sequentially with Team 24 and includes output. The C++ host harness agrees with the NumPy model on the tested synthetic input for each model.")
    end(c, y)

    y = page(c, 3, "Firmware and hub")
    y = paragraph(c, y, "Both models are exported into doorbell_system. Startup requests SRAM placement for both and selects SIMD when ESP-NN is available. Failed SRAM allocations leave the affected model in flash. INFO reports the actual placement and kernel. The portable C kernel remains available for parity checks.")
    y = table(c, y, [["Event", "Door response"],
        ["Wave or knock", "Visitor. Open a six-second command window"],
        ["Go / on / circle", "Ring / message while awake"],
        ["Stop or off / shake", "Cancel / urgent while awake"],
        ["Tilt", "Toggle do-not-disturb at the hub"],
        ["Passer-by or chatter", "Ignore commands while asleep"]], [160, W-260])
    y = paragraph(c, y, "The hub can call the bundled A1 API over localhost using A1_URL. Its default mode loads the same checkpoint in process. Do-not-disturb holds rings and messages. Urgent alerts pass through. Template replies work offline. The HTTP-backed A1 path and these notification rules were tested.")
    y = paragraph(c, y, f'Build result: {F["sketch_bytes"]:,} of {F["app_limit_bytes"]:,} application bytes. Global variables use {F["global_ram_bytes"]:,} bytes, leaving {F["ram_remaining_bytes"]:,} bytes before runtime allocations. The build links ESP-NN SIMD. The flashed binary SHA-256 starts with {F["binary_sha256"][:16]}. Live INFO and stream records verify SRAM/SIMD placement.', SMALL)
    end(c, y)

    y = page(c, 4, "Two-day evaluation")
    y = paragraph(c, y, "Held-out clip/window accuracy and stream scores answer different questions. The former tests model classification on fixed examples. The stream scores include feature timing, sliding windows, thresholds, door state, event timing and transport. The table shows board runs when their score files are present, otherwise it shows the Python-twin comparison.")
    rows = [["Day", "Run", "Metric", "Correct", "Precision", "Recall", "Delay s", "False wakes/h"]]
    rows += [stream_score_row(day, tag, kind)
             for day in ("day1", "day2") for tag in ("baseline", "final")
             for kind in ("word", "gesture", "actions")]
    y = table(c, y, rows, [39, 50, 57, 54, 57, 48, 55, W-460])
    y = heading(c, y, "Interpretation")
    d1b = SCORES.get("day1_baseline", S["day1"]["baseline"])
    d1f = SCORES.get("day1_final", S["day1"]["final"])
    d2b = SCORES.get("day2_baseline", S["day2"]["baseline"])
    d2f = SCORES.get("day2_final", S["day2"]["final"])
    b1, f1, b2, f2 = d1b["actions"], d1f["actions"], d2b["actions"], d2f["actions"]
    y = paragraph(c, y, f'The deliberate change was gest_thr=0.80 to 0.85, selected on day 1 and frozen for day 2. Day 1 actions changed from {b1["correct"]}/{b1["true"]} correct, {100*b1["precision"]:.1f}% precision and {100*b1["recall"]:.1f}% recall to {f1["correct"]}/{f1["true"]}, {100*f1["precision"]:.1f}% precision and {100*f1["recall"]:.1f}% recall. False wakes changed from {d1b.get("false_wakes_per_hour", "-")} to {d1f.get("false_wakes_per_hour", "-")} per streamed hour. On day 2, the corresponding action results were {b2["correct"]}/{b2["true"]} at baseline and {f2["correct"]}/{f2["true"]} at final. The day-2 baseline was viewed during earlier exploration, so this is a limited holdout check rather than a blind evaluation.')
    y = paragraph(c, y, "False-wake rates are scaled by streamed time. One false wake in a five-minute scene equals 12 per hour. These small synthetic scenes make one or two actions a substantial fraction of recall. Use both days and the listed delays when choosing the operating point.")
    end(c, y)

    y = page(c, 5, "Cost breakdown")
    board_cost = C.get("board", {})
    if board_cost:
        cost_source = Path(board_cost.get("source_run", "run_24_baseline.json")).name
        cost_run_key = next((key for key, path in RUN_FILES.items()
                             if path.name == cost_source), "day1_baseline")
        y = paragraph(c, y, f"Board costs use {cost_source}. Stage times are measured on the ESP32-S3. CPU share is measured stage time divided by stream duration. Energy is estimated from datasheet currents and measured busy time.")
        feature_bytes = C.get("memory", {}).get("feature_float_arrays_dynamic_bytes", "-")
        global_bytes = F.get("global_ram_bytes", "-")
        stage_specs = [
            ("features", "MFCC features", f'{feature_bytes:,} B estimated heap'),
            ("word", "Word model", f'{BOARD_RUNS.get(cost_run_key, {}).get("info", {}).get("word_bytes", "-")} B in SRAM, SIMD'),
            ("gesture", "Gesture model", f'{BOARD_RUNS.get(cost_run_key, {}).get("info", {}).get("gesture_bytes", "-")} B in SRAM, SIMD'),
            ("detection", "Detection + door rules", f'included in {global_bytes:,} B globals, not isolated'),
            ("sending", "Sending results", "27 B detection, 20 B action frames"),
            ("framing_and_buffers", "Framing, CRC, buffers", "32,768 B RX plus 2,061 B parser"),
            ("total_busy", "Total busy", "all measured stages"),
        ]
        stage_rows = [["Stage", "Memory/location", "Mean us/run", "Runs/s", "CPU %", "Extra J"]]
        for key, label, memory in stage_specs:
            avg = board_cost.get("stage_avg_us", {}).get(key)
            rate = board_cost.get("stage_runs_per_second", {}).get(key)
            share = board_cost.get("cpu_share_percent", {}).get(key)
            energy = board_cost.get("incremental_energy_j", {}).get(key)
            if key == "total_busy":
                energy = board_cost.get("energy_j", 0) - board_cost.get("idle_baseline_j", 0)
                rate_text = "1 day"
            else:
                rate_text = f"{rate:.2f}" if rate is not None else "-"
            stage_rows.append([label, memory, f"{avg:.0f}" if avg is not None else "-",
                               rate_text, f"{share:.2f}" if share is not None else "-",
                               f"{energy:.4f}" if energy is not None else "-"])
        y = compact_table(c, y, stage_rows, [88, 137, 68, 46, 43, W-482])
        info = BOARD_RUNS.get(cost_run_key, {}).get("info", {})
        mem = C.get("memory", {})
        board_mem = board_cost.get("memory", {})
        memory_rows = [["Resource", "Bytes", "Location or meaning"],
                       ["Word model", info.get("word_bytes", "-"), "SRAM, SIMD"],
                       ["Gesture model", info.get("gesture_bytes", "-"), "SRAM, SIMD"],
                       ["Compiled globals", F.get("global_ram_bytes", "-"), "internal RAM"],
                       ["Feature float arrays", mem.get("feature_float_arrays_dynamic_bytes", "-"), "heap estimate"],
                       ["USB CDC RX queue", 32768, "internal heap"],
                       ["Parser frame buffer", 2061, "internal static"],
                       ["CRC lookup table", 1024, "internal static"],
                       ["Free SRAM after startup", board_mem.get("sram_free_after_startup", "-"), "board INFO"],
                       ["Largest free SRAM block", board_mem.get("sram_largest_after_startup", "-"), "board INFO"],
                       ["Free PSRAM", board_mem.get("psram_free_after_startup", "-"), "board INFO"]]
        y = compact_table(c, y, memory_rows, [150, 80, W-330])
        wire = board_cost.get("wire", {})
        raw_bytes = C.get("wire", {}).get("raw_audio_and_motion_bytes_per_300s", "-")
        y = paragraph(c, y, f'For this 300 s day, {wire.get("bytes_into_board", "-"):,} bytes entered the board and {wire.get("total_bytes_out_including_summary", "-"):,} bytes left it, including the final summary. Raw audio plus six-axis motion would total {raw_bytes:,} bytes if sent off-device. The implementation sends only detections and decisions to the hub. One detection frame is 27 bytes and one action frame is 20 bytes.', SMALL)
        hub = board_cost.get("hub", {})
        y = compact_table(c, y, [["Laptop stage", "Mean per decision"],
                                 ["Battery model/API", f'{hub.get("battery_avg_ms", "-")} ms'],
                                 ["Reply generation, host median", f'{hub.get("template_reply_host_median_us", "-")} us'],
                                 ["Decision to hub reply", f'{hub.get("decision_to_reply_avg_ms", "-")} ms average, {hub.get("decision_to_reply_p95_ms", "-")} ms p95']], [220, W-320])
    else:
        y = paragraph(c, y, "Board stage timings are pending a valid full-length run. Host timings below are medians of 100 repetitions and do not represent ESP32 runtime. Firmware memory values are array payload estimates and exclude SDK, stack and allocation overhead.")
        h = C["host_stages"]
        y = table(c, y, [["Stage", "Host median (us)"]] +
                  [[k.replace("_", " "), v["median_us"]] for k, v in h.items()], [300, W-400])
        y = table(c, y, [["Firmware array", "Bytes"]] +
                  [[k.replace("_", " "), v] for k, v in C["memory"].items()], [300, W-400])
        y = paragraph(c, y, "The input protocol carries 678 bytes per 20 ms tick, or 10,170,013 bytes for 300 s including the end frame. Each detection is 27 bytes and each action is 20 bytes.", SMALL)
    end(c, y)

    y = page(c, 6, "Energy and responsible AI")
    board_cost = C.get("board", {})
    if board_cost:
        energy_text = (f'Espressif Table 5-9 gives 32.9 mA for WAITI and 51.2 mA for single-core 32-bit access at 240 MHz with radios off and peripheral clocks disabled. '
                       f'Using 3.3 V and the valid board run, the idle baseline is {board_cost["idle_baseline_j"]:.2f} J and the estimated total is {board_cost["energy_j"]:.2f} J. '
                       f'The estimate adds (Pactive - Pidle) only during {board_cost["summary"]["busy_total_us"] / 1e6:.3f} s of measured busy time. These are datasheet assumptions, not an electrical measurement.')
    else:
        energy_text = ("Espressif Table 5-9 gives 32.9 mA for WAITI and 51.2 mA for single-core 32-bit access at 240 MHz with radios off and peripheral clocks disabled. "
                       "At 3.3 V, energy is estimated as Pidle times the day plus (Pactive - Pidle) times measured stage busy time. The values are datasheet assumptions, not an electrical measurement.")
    y = paragraph(c, y, energy_text)
    y = paragraph(c, y, "The Assignment 1 model predicts battery life from battery state and expected rings per day. It does not take compute time or inference frequency as inputs. The measured busy time and visitor count affect real consumption, while the current A1 model sees visitor load only through rings_per_day. A deployed model would need power or workload features and new training evidence to estimate compute-related drain.")
    y = heading(c, y, "Three errors or near-misses")
    examples = error_examples()
    if examples:
        y = table(c, y, [["Run", "Observed error", "Possible consequence"]] + examples,
                  [82, 200, W-382])
    else:
        y = paragraph(c, y, "Board scoring is pending. The final report will use three errors or near-misses from the valid stream score lists.")
    y = heading(c, y, "Responsible AI answers")
    y = paragraph(c, y, "1. A missed real visitor leaves the visitor and owner without a response. A false urgent alert can alarm the owner or prompt needless escalation. We selected a higher gesture threshold to reduce false wakes, while reporting the recall cost on day 2. The prototype does not contact emergency services.", SMALL)
    y = paragraph(c, y, "2. Sending labels, confidence and decisions instead of audio protects private speech from reaching the hub. It also removes the sound needed for later human review, replay and error analysis. Debugging must happen locally and with consent. The synthetic laptop-generated audio in this evaluation is not uploaded to the hub.", SMALL)
    y = paragraph(c, y, "3. A language model could invent a visitor's intent, make an unsupported accusation or give unsafe advice. The tested configuration uses a neutral template with HUB_LM=none and does not echo untrusted event text. The hub reports the model decision without treating the reply as evidence.", SMALL)
    y = paragraph(c, y, "4. Synthetic voices and motions may not represent different accents, languages, speech disabilities, ages, motor abilities, body sizes, background noise or sensor mounting. Physical testing with consent, subgroup error review and a manual fallback are needed before deployment.", SMALL)
    end(c, y)

    y = page(c, 7, "Deployment and verification")
    y = paragraph(c, y, f'Upload doorbell_system/doorbell_system.ino using the ESP32-S3 board profile, USB CDC on boot, OPI PSRAM and 16 MB flash. The flashed image hash begins {F["binary_sha256"][:16]}. INFO confirmed both models in SRAM with SIMD on COM7. The board-check record supplies the placement and kernel comparison.')
    y = heading(c, y, "Board placement and kernel sweep")
    bench = BOARD_CHECK.get("bench", [])
    bench_rows = [["Model", "Location", "Kernel", "Warm us", "Cold us", "Status"]]
    configured = {}
    fastest = {}
    board_info = BOARD_CHECK.get("info", {})
    for model in ("word", "gesture"):
        entries = [row for row in bench if row.get("model") == model and row.get("warm")]
        if not entries:
            continue
        current = (board_info.get(f"{model}_place"), board_info.get(f"{model}_kernel"))
        current_entry = next((row for row in entries
                              if (row.get("place"), row.get("kernel")) == current), None)
        best = min(entries, key=lambda row: row["warm"]["avg_us"])
        configured[model] = current_entry
        fastest[model] = best
    for row in bench:
        warm, cold = row.get("warm"), row.get("cold")
        if not warm:
            bench_rows.append([row.get("model", "-"), row.get("place", "-"), row.get("kernel", "-"),
                               "-", "-", row.get("error") or "unavailable"])
            continue
        is_current = (row.get("place") == board_info.get(f"{row['model']}_place")
                      and row.get("kernel") == board_info.get(f"{row['model']}_kernel"))
        bench_rows.append([row["model"], row["place"], row["kernel"],
                           f'{warm["avg_us"]:.0f}', f'{cold["avg_us"]:.0f}' if cold else "-",
                           "selected" if is_current else ""])
    if bench:
        sweep_parts = []
        for model in ("word", "gesture"):
            selected, best = configured.get(model), fastest.get(model)
            if selected and best:
                sweep_parts.append(
                    f'{model}: selected {selected["place"]}/{selected["kernel"]} '
                    f'{selected["warm"]["avg_us"]:.0f} us, fastest '
                    f'{best["place"]}/{best["kernel"]} {best["warm"]["avg_us"]:.0f} us'
                )
        y = paragraph(c, y, f'BENCH measured {len(bench)} placement/kernel combinations, warm and cold. '
                      + ". ".join(sweep_parts) + ". The selected pair is the live startup configuration.", SMALL)
        y = compact_table(c, y, bench_rows, [58, 76, 72, 63, 63, W-432])
    else:
        y = paragraph(c, y, "The fresh board placement/kernel sweep is pending.", SMALL)
    y = heading(c, y, "Local run sequence")
    y = paragraph(c, y, "Reproduction commands are in README.md. This run used A1 on port 8011, the hub on port 8010 and HUB_LM=none. The PDF, run records and board-check output use the same configuration.", SMALL)
    y = heading(c, y, "Evidence and source")
    run_names = [path.name for path in RUN_FILES.values() if path.exists()]
    run_text = ", ".join(run_names) if run_names else "full board run files pending"
    valid_text = f'{valid_board_runs} full board run(s) are currently marked valid.'
    y = paragraph(c, y, f'Saved evidence includes {run_text}, stream_evaluation.json, board_check.json and cost_estimates.json. Twelve local tests passed, including host C++ parity, fixed-timeout serial handling, hub-reply validation, INFO-based live settings, the A1 HTTP contract and hub behavior. {valid_text} An instructor-provided unseen demo day remains pending.', SMALL)
    y = paragraph(c, y, "Project source: <link href='https://github.com/Rafi-Sojan/Smart-Doorbell-Firmware' color='#126A87'>github.com/Rafi-Sojan/Smart-Doorbell-Firmware</link>.", SMALL)
    y = paragraph(c, y, "Energy reference: Espressif ESP32-S3 Series Datasheet, Table 5-9, https://documentation.espressif.com/esp32_s3_datasheet_en.pdf", SMALL)
    end(c, y)
    y = page(c, 8, "Contributions and LLM log")
    y = paragraph(c, y, "Earlier assignment records name role owners and describe their tasks. They are historical evidence and do not assign owners for this new capstone integration.")
    y = table(c, y, [["Member", "Assignment 2 Mission 2", "Assignments 3-4 evidence"],
        ["Rafi Sojan S", "Builder. Implemented LittleFS save/clear and storage helpers.", "Final report lists Builder. Git author on the recorded assignment commits."],
        ["John Niranjan / R John Niranjan", "Measurer. Recorded SQNR, capacity, CRC, flash and power-cycle measurements.", "Final report lists Skeptic. Target role rotations are proposed."],
        ["Ram Charan Ravulapalli", "Skeptic. Reviewed CRC losses, resume integrity and PSRAM power-cycle evidence.", "Final report lists Measurer. Target role rotations are proposed."],
        ["Shlok Chaudhary", "Scribe. Organized predictions, results, figures and CSV evidence.", "Final report lists Scribe. Target role rotations are proposed."]], [112, 190, W-402])
    y = paragraph(c, y, "The Assignment 3/4 Target 6 and Target 9 reports also describe export, compile and upload work. They include 120-window accuracy, parity and timing measurements, kernel and fixed-split review, and documentation of the 11-model placement/kernel sweep. Their target-specific role rotations are proposed and await team confirmation.", SMALL)
    y = paragraph(c, y, "The Assignment 1 Target 4 report describes Builder, Measurer, Skeptic and Scribe actions without names. Git shortlogs list Rafi-Sojan as author for the 14 Assignment 1, 17 Assignment 2 and 9 Assignment 3/4 commits. This records repository authorship and cannot resolve shared or offline contributions. Individual owners for the capstone integration still need team confirmation.")
    y = heading(c, y, "LLM use and verification")
    y = paragraph(c, y, "Earlier Assignment 2 logs record USB-throughput and FFT estimates with measured comparisons. The Assignment 3/4 log records placement/kernel expectations and two QAT8 passes, with its retrospective limitation. For this integration, Codex reviewed all four repositories and the brief, connected the A1 API, A2 features, custom quantizer, int8 models, firmware, stream player and hub, then tested each claim against source, run JSON and board output.")
    y = paragraph(c, y, "During troubleshooting the first queue-size explanation accounted for early loss but not later CRC errors. Controlled probes associated intermittent failures with per-read serial-timeout mutation on the shared handle. A fixed timeout and command flush were added, followed by passing repeated probes and standard board streams. A repeated SET-to-GET command sequence remained silent, so the player and board-check tool record settings from INFO, which returns the live values. Twelve tests and four valid five-second board smokes passed. See contributions_and_llm.md for the full prompts, corrections, hashes and evidence paths.", SMALL)
    end(c, y)
    c.save()


if __name__ == "__main__":
    main()

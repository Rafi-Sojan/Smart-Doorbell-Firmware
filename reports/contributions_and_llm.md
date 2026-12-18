# Contributions and LLM record

This record separates the roles documented in earlier assignments from work on
the integrated course project. Prior assignment roles are evidence of those
assignments. They do not establish who performed each new integration task.

## Repository authorship record

`git shortlog -sne --all` lists 14 Assignment 1 commits, 17 Assignment 2
commits and 9 Assignment 3/4 commits under the `Rafi-Sojan`
(`stronggamer5645@gmail.com`) author identity. The commit subjects include the
Assignment 1 missions and benchmarks, the Assignment 2 storage, packet-loss
and feature-stream work, and the Assignment 3/4 training, quantization, board
evaluation and report work. This records repository commit metadata. It does
not determine whether teammates also contributed through shared work,
co-authorship not represented in Git, or offline activity. The role tables
below preserve the names and task allocations stated in the assignment reports.

## Verified contributions from earlier assignments

### Assignment 1

`docs/target4_report.md` records Builder, Measurer, Skeptic and Scribe work for
the battery model resource analysis. It does not attach names to those roles.
The capstone hub carries the Assignment 1 checkpoint and calls its `/predict`
API. The integrated checkpoint, configuration and network implementation
match the Assignment 1 artifacts by SHA-256.

### Assignment 2, Mission 2

The named roster in `docs/mission2/mission2_report.md` is Builder Rafi Sojan S,
Measurer John Niranjan, Skeptic Ram charan and Scribe Shlok Choudhary. The role
actions in that report are as follows.

| Member and role | Recorded work |
|---|---|
| Rafi Sojan S, Builder | Implemented LittleFS save and clear commands and offline/storage-analysis helpers. |
| John Niranjan, Measurer | Recorded all-clip SQNR, allocation limits, buffer CRCs, flash use and power-cycle state. |
| Ram charan, Skeptic | Excluded unpaced CRC-error runs, validated resumed flash data against an exact prefix and checked seeded PSRAM data across a power cycle. |
| Shlok Choudhary, Scribe | Organized predictions, measurements, gaps, figures and supporting CSV results. |

The report identifies COM7 as native USB CDC and COM6 as the CH343 bridge. Its
Mission 4 tests include an occasional full-session COM7 timeout. The validated
COM7 sender writes one audio frame per packet without flushing each packet.

### Assignments 3 and 4

The cover of `docs/final_report.md` lists Builder Rafi Sojan S, Measurer Ram
Charan Ravulapalli, Skeptic R John Niranjan and Scribe Shlok Chaudhary. The
Target 6 and Target 9 reports describe their role actions and proposed role
rotations. The Target 9 rotation is marked as awaiting team confirmation, so
it is retained as proposed rather than confirmed.

The integration notebook follows the capstone brief. Its six quantizer
functions have the same syntax trees as the corresponding Assignment 3/4
notebook functions, and `team_motion.py` matches the assignment copy. The
integrated gesture archive was retrained with that quantizer. It is not the
same file as the saved Assignment 4 QAT8 archive. On the same held-out set the
integrated archive scored 113/120 and the saved archive scored 115/120. The
capstone brief asks the notebook to create and export the project models, so
the retrained archive is retained as the project baseline.

## Integrated-project contribution status

The connected assignment records do not assign individual owners to the new
capstone integration work. The current code and evidence show integration of
the Assignment 1 battery API, Assignment 2 audio framing and on-board features,
the Assignment 3/4 quantizer and int8 models, ESP32-S3 placement and SIMD,
the laptop scene player, hub, scoring and measurement scripts. Individual
credit for these new tasks remains unconfirmed. No member-specific capstone
contributions are inferred from the earlier role tables. The team should add
the actual member-by-member work and confirm any role rotations before
submission.

## Earlier LLM records

- Assignment 2 `docs/llm_log.md` records a USB throughput estimate and a
  512-point FFT estimate. It compares both forecasts with board observations
  and explains why FFT-only time differs from full feature-frame time.
- Assignments 3/4 `docs/llm_log.md` records placement and kernel expectations
  and two QAT8 board-runner passes. The placement forecast is labeled
  retrospective, and repeatability is limited to those two passes.

## Integration-session LLM log

| User task | Assistance used | Verification and correction |
|---|---|---|
| Combine the four assignments into one working doorbell | Reviewed the firmware README, all four assignment repositories and the course brief. Connected the A1 model/API, A2 audio features, custom quantizer and two int8 models, ESP32-S3 firmware, laptop stream player and hub. | Confirmed the A1 model files match by hash, the quantizer functions match the Assignment 3/4 notebook, host C++ inference matches NumPy on the tested inputs, and the firmware compiles for the ESP32-S3. |
| Recheck the course brief and assignment evidence | Compared project behavior and artifacts with the brief. | Re-read the full eight-page PDF and tracked each requirement. Full-length board runs, board cost evidence and responsible-AI answers are now complete. Current capstone owner confirmation and the instructor-provided unseen demo remain outstanding. |
| Diagnose missing or corrupted serial frames | Compared integrated logs with the Assignment 2 and Assignment 3/4 transport evidence. Added CRC and CDC-overflow diagnostics during investigation. | Confirmed the initial default CDC queue was too small. A controlled comparison then found failures correlated with `Board.read_frame()` changing the shared PySerial timeout during streaming. |
| Fix and verify serial handling | Kept a fixed 100 ms serial read timeout, replaced per-read timeout mutation with deadline-based text reads, checked and flushed text-command writes, made the player stop when the board returns an early summary, required hub replies for a valid end-to-end run, and took settings from the live INFO response. | Added regression tests. All twelve tests pass. The firmware's GET command is silent after SET in the tested command sequence, while INFO still reports the live values. The player and board-check tool avoid that separate GET round trip. The fresh 472,496-byte firmware image with SHA-256 `AA1F4411DCA1005FF967E1B5F5E19687EE1CC771E9BDACDBEC3D867E9041ECED` was flashed to COM7 and verified by esptool. |
| Verify the full laptop-to-board-to-hub path | Used the integrated player with explicit baseline and final settings, the Assignment 1 API and the hub active. | Four five-second smokes each processed 80,000 audio samples and 250 motion samples with zero CRC, missing-frame, CDC-overflow, reader-drop or resync errors. All four 300-second runs are valid and together include 135 actions and 135 A1-server replies. The refreshed board check has 18 placement/kernel combinations, with no placement or benchmark errors. |
| Publish the project package | Added the repository link to the README and packaged the notebook, models, training audio pool, flashed binary, firmware sources, hub, run evidence, board check, report and logs. | The user-approved commit was pushed to the public `main` branch. The class roster, course brief PDF, superseded report, generated scenes and temporary build files were left out. The training audio pool was included so the documented model-training command has its required input. |

The smoke replies used the A1 API on port 8011 and returned an estimate of
194.5 days. The hub used template replies with `HUB_LM=none`.
Ports 8000 and 8001 could not bind on this Windows host, so the tested hub
used port 8010. This changes only local test configuration.

## Integrated evaluation results

| Day and setting | Word recall / precision | Gesture recall / precision | Action recall / precision | False wakes per hour |
|---|---:|---:|---:|---:|
| Day 1 baseline, 0.80 / 0.80 | 13/15, 92.9% | 27/30, 84.4% | 32/38, 94.1% | 24 |
| Day 1 final, 0.80 / 0.85 | 13/15, 92.9% | 27/30, 87.1% | 32/38, 97.0% | 12 |
| Day 2 baseline, 0.80 / 0.80 | 13/14, 76.5% | 25/26, 78.1% | 34/35, 94.4% | 12 |
| Day 2 final, 0.80 / 0.85 | 13/14, 76.5% | 23/26, 76.7% | 30/35, 93.8% | 12 |

The day-one threshold change improved precision and reduced false wakes with
unchanged action recall. On day two, it reduced action recall from 34/35 to
30/35 without reducing the false-wake rate. Day two had been viewed during
earlier exploration, so the report describes it as a limited holdout check.
The board-check sweep measured SRAM/SIMD as the fastest tested choice for both
models, with warm times of 822.1 us for word inference and 740.4 us for gesture
inference. The energy value is a datasheet estimate, since electrical current
was not measured.

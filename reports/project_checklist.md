# Course project completion checklist

Status checked against the firmware README and the course brief after the four full-day runs, board check, and GitHub publication.

| Requirement | Status | Evidence or remaining work |
|---|---|---|
| Integrate all four assignments into one doorbell | In place | A1 battery API and hub, A2 board-side audio features, A3/4 quantized word and gesture models, ESP32-S3 firmware, and laptop stream player are connected. |
| Use the project team’s own quantizer and models | Complete | Notebook and exported Team 24 NPZ models are included. The integrated gesture archive was retrained with the assignment quantizer. It differs from the archived Assignment 4 NPZ and that provenance is disclosed in the report. |
| Run both models on one ESP32-S3 and record memory/kernel choices | Complete | Firmware was built, flashed, and hash-verified. All four stream-run INFO records confirm SRAM/SIMD. The refreshed placement/kernel sweep has 18 combinations with zero placement or benchmark errors. SRAM/SIMD was fastest for both models. |
| Stream a complete five-minute day with no transport loss | Complete | All four baseline/final runs are valid. Each has 4,800,000 audio samples, 15,000 motion samples, 30,001 frames, and zero CRC, length, missing-frame, CDC-overflow, output-drop, resync, or host-lag errors. |
| Route each board decision through the laptop hub and Assignment 1 battery model | Complete | All 135 actions across the four full runs received A1-server replies. The integrated runs use A1 on port 8011 and hub on port 8010. |
| Measure memory, runtime, throughput, bytes, and energy | Complete with estimate caveat | Day-two final board timings, model placement, free memory, input/output bytes, hub latency, and a datasheet-based energy estimate are recorded. The energy number is an estimate. No electrical power measurement has been made. |
| Evaluate held-out models and stream performance on both days | Complete with holdout caveat | Held-out model scores and all four board scores are recorded. Day two was viewed during earlier exploration, so it is a limited holdout check rather than an untouched blind test. |
| Show one deliberate before/after improvement | Complete with mixed generalization | Raising the gesture threshold from 0.80 to 0.85 improved day-one action precision from 94.1% to 97.0%, held recall at 32/38, and reduced false wakes from 24 to 12 per hour. On day two, recall fell from 34/35 to 30/35 while false wakes stayed at 12 per hour. |
| Explain errors or near-misses and answer the four responsible-AI questions | Complete | The report contains three stream-error examples from the board score files and answers all four questions. |
| Include individual contributions and the LLM log | Drafted with attribution limits | Assignment-specific contributions and earlier LLM logs were collected from the source repositories. Git authorship is recorded. Current capstone role ownership still needs team confirmation and must not be inferred from commit authorship. |
| Provide the report, notebook outputs, models, flashed sketch, hub, run JSONs, and board check | Complete and published | The public repository contains the notebook, models, training audio pool, exact flashed binary and sketch, hub code, four full run JSONs and scores, refreshed board check, build metadata, contribution/LLM log, checklist, and regenerated PDF. |
| Provide a GitHub link | Complete | The validated project package is published in the public `main` branch at https://github.com/Rafi-Sojan/Smart-Doorbell-Firmware. The team roster, source course PDF, old report, generated scenes, and temporary build files are excluded. |
| Demonstrate on an instructor-provided unseen day | Pending external event | The unseen day number and live instructor demo are not available in the current workspace. |

## Verified transport correction

`board_link.py` now keeps PySerial’s read timeout fixed for the lifetime of the port. Controlled probes associated the previous per-read timeout mutation with intermittent receive failures during concurrent streaming. The player and board-check tool record live settings from `INFO`, since the tested `GET` command did not answer after `SET`. Twelve local tests passed after these changes, and four five-second board/hub/API smokes passed.

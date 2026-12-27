# Deferred 3D room loading — release review, 27 December 2026

Base: b86f9f6c9351e2b21327dcf1596cbf0a8f235a53. Reused the December 18 private staged-loader candidate from the existing Windows QA workspace. Its four baseline JS files were byte-identical to current main. Transferred staged loading only: no chair, oak, geometry, audio, textures, motion, typography or layout changes. Public and docs copies match byte for byte. No website publication.

The room and essential lighting are prepared before the entry control becomes available. Decorative items and the exterior wait until the visitor enters; they are assembled afterward. A failed optional phase leaves the room usable and exposes retry. Core failure still blocks entry with a retry and the regular project view remains available.

## Serial GPU measurements
Chrome 159.0.8154.113, NVIDIA RTX 3050 Laptop GPU, ANGLE D3D11. Fresh browser contexts, HTTP cache disabled, both variants served from loopback at 10 Mbit/s / 80 ms, 960×720, reduced motion. Two alternating rounds, actual keyboard entry immediately after control readiness.

| Round | Control baseline | Control candidate | Full baseline | Full candidate |
| --- | ---: | ---: | ---: | ---: |
| 1 | 12.768 s | 7.531 s | 12.767 s | 11.653 s |
| 2 | 9.560 s | 6.812 s | 9.559 s | 10.223 s |

Before control: 81 → 60 requests, 8,836,102 → 5,629,828 encoded resource bytes (3,206,274 bytes less). Full candidate: 81 requests, 8,836,169 bytes; all phases complete, not removed. The tree atlas (1,211,256 bytes) was not requested before entry but was delivered successfully in both runs. Total full-scene timing is not uniformly faster; the measured benefit is early control and deferred bytes, not less total content.

The full desk frame in baseline round 1 and candidate round 1 had identical PNG SHA-256 C34D3DC6E018EFF2552B1EF8E00A5853628537D945A18301F23A4BB5DB703A25. Window views inspected with the Expo building, trees and room trim visible. Moving rain can differ between captures.

## Acceptance
- Both baseline and candidate: keyboard entry, camera clearance, full assembled scene, scene/window views, six project cards, zero page errors, no HTTP errors.
- Touch emulation at 390×844: intentionally fail plant and tree atlas together; entry and project panel remain functional, retry both, all phases complete and window present.
- No WebGL2: RU, KK, EN project fallback, scene disabled.
- Normal motion: enter, exit, re-enter without re-requesting tree atlas or page errors.
- Essential texture failure: retry returns control, enter, finish optional phases.
- Four JavaScript syntax checks; paired source and deployed files identical. Existing historical loading harnesses that assumed all assets ready at first control need to distinguish core control from optional full assembly for new comparisons. No claim that every historical suite ran, no physical-phone or Safari test.

Raw report: report.json. Reproduction: scripts/qa-room-deferred-loader.py with an unchanged baseline checkout and Playwright installed or supplied via --playwright-path. Captures saved in qa-private.
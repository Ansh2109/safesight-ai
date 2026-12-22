# PPE model decision record

**22 December 2026 · Research only · No approved artifact yet**

A detector finds objects. A tracker links observations across time. A safety rule decides whether there is enough evidence to alert. A model can find a hard hat on a table and still tell us nothing about the person next to it.

## Which model to test first

| Candidate and source | Useful evidence | Decision |
|---|---|---|
| Ayush Gupta, [SafetyVision YOLOv8s v2](https://huggingface.co/ayushgupta7777/safetyvision-yolov8), 640 ONNX | One small model covers person, worn and explicitly missing helmet and vest. Single-file export, published evaluation and file hash. AGPL-3.0 declared. | First evaluation candidate if provenance and licence review pass. Missing-vest accuracy is the major risk. Use weights only. Design SafeSight independently. |
| [SafetyVision v1](https://huggingface.co/ayushgupta7777/safetyvision-yolov8/tree/main), YOLOv8n | Lighter 640 export, same card taxonomy. Requires both model and data sidecar. AGPL-3.0 declared. | CPU comparison if v2 misses latency. Check labels again. Two artifacts and different training coverage make it a separate experiment. |
| [innovativeskipper/ppe-compliance-yolov8](https://huggingface.co/innovativeskipper/ppe-compliance-yolov8) | Nano model card lists the five core classes among ten and cites Construction Site Safety v27. | Hold. MIT tag alone does not resolve underlying YOLO terms. Need trusted export, evaluation, inputs, version and licensing evidence. |
| Team fine-tune using [Ultralytics Construction-PPE](https://docs.ultralytics.com/datasets/detect/construction-ppe/) | Labelled visible negative regions. Control over calibration and provenance. | Fallback research route. The dataset supplies examples for training. Training within 24 hours has substantial schedule risk. |

Do not import another project's application, user interface, safety engine, tests or inference scripts. Declare anything ultimately reused. The primary choice prioritizes direct evidence, a documented interface and a reviewable artifact over raw model size. It is a candidate, never a default download.

## Primary artifact and provenance

- Publisher repository revision `56a71758b55f0e9f2b4b2d6b51a779a1f882da10`. [Pinned reference](https://huggingface.co/ayushgupta7777/safetyvision-yolov8/tree/56a71758b55f0e9f2b4b2d6b51a779a1f882da10/v2). [Hub file metadata](https://huggingface.co/api/models/ayushgupta7777/safetyvision-yolov8?blobs=true) inspected as text. Hash values below are published expectations only. They identify the bytes at this source and cannot establish publisher trust.
- [Model card](https://huggingface.co/ayushgupta7777/safetyvision-yolov8) reports 13 classes, about 11.1 million parameters, an L4 training GPU and 80,304 total images after merging five Roboflow collections. The train, validation and test split is 68,253 / 8,025 / 4,026. See the [resource register](EXTERNAL_RESOURCES.md) for names and open licence checks.
- Target Windows laptop has an RTX 4060 8 GB and i7-13620H. Local model version installed, actual device used, input verification, accuracy, FPS, latency and memory are **unmeasured**. No weights downloaded, parsed, loaded or executed.

| File at recorded revision | Bytes | Publisher SHA-256 |
|---|---:|---|
| `v2/best_640.onnx` | 44,764,727 | `ea18ae903a566e8fa76f3ee1c503075522dca269269315e9c862efa170430b35` |
| `v2/best_896.onnx` | 44,926,046 | `b250353639e01800f9cbe79c6002b8b041bdae7560328b8e18ad4a42dc3844e1` |
| `best.onnx` | 12,180,481 | `aac7072cd9b4c1225b980ce2034887c4fb5f18eaedb7ada17525377989503762` |
| `best.onnx.data` | 12,189,696 | `b1f8e32893bf7647eef227509ac462d2ba5f7b41f6ef209a9e596d188d21add6` |

## Input, output and labels to verify

The v2 640 card describes FP32 ONNX opset 20. Expect `images` with dimensions 1 × 3 × 640 × 640, scaled to [0,1], and a raw 1 × 17 × 8,400 output. Confirm graph shape, element type, channel order, box units and embedded names before inference. The example starts from OpenCV BGR and omits a channel swap. Confirm RGB versus BGR from the export contract and labelled colour-sensitive examples. Preserve aspect ratio by padding and record scale and padding. Undo them once before using original pixel coordinates. Run class-aware non-maximum suppression once for raw candidates. This operation merges competing boxes for the same detection. Skip it if the chosen adapter already returns final boxes.

| Card IDs | Published classes | SafeSight mapping | Policy |
|---|---|---|---|
| 11 | Person | `person` | Track only people. |
| 3, 7 | Hardhat, NO-Hardhat | `helmet`, `no_helmet` | Require head association. |
| 12, 9 | Safety Vest, NO-Safety Vest | `vest`, `no_vest` | Require torso evidence. Check the annotation extent of negatives on examples. |
| 1, 5 | Gloves, NO-Gloves | `gloves`, `no_gloves` | Disabled pending independent validation. |
| 2, 6 | Goggles, NO-Goggles | `goggles`, `no_goggles` | Disabled pending independent validation. |
| 0, 4, 8, 10 | Fall-Detected, Mask, NO-Mask, No_Harness | Ignore | Outside MVP. |
| None | Boots, missing boots | Unsupported | Always unknown if requested. |

Store a versioned mapping per model hash. Normalize case, spaces, hyphens and underscores, then use exact aliases including `worker` for person, `hardhat` for helmet and `safety_vest` for vest. Preserve the negative prefix. Never use substring matches. Fail closed on collisions or an unexplained label order. A generic `none` is ambiguous.

## Evidence and promotion criteria

The publisher reports overall mAP at 0.5 overlap of 0.738 for the 640 ONNX export. This summarizes box detection across classes. It says little about a particular worker's missing vest. The publisher's **896** per-class table reports precision 0.478 and recall 0.431 for missing vests, versus 0.687 and 0.788 for missing helmets. These figures refer to a different configuration from the proposed 640 export. They are neither laptop measurements nor alert-level results.

1. At kickoff, review the publisher, release provenance, licence, training rights, expected file, hash and runtime. Independently corroborate the reference where possible. If trust cannot be established, reject it. Allow a deliberate operator acquisition only. Do not run repository code, untrusted pickle or arbitrary checkpoint conversions.
2. Quarantine the selected file outside the web root. Compare size and `Get-FileHash -Algorithm SHA256` against the reviewed record. In a resource-limited, offline environment examine metadata, paths, operators, tensor sizes and any external data references without running the graph. Reject custom code, unexpected sidecars and mismatches. [ONNX Runtime cautions](https://onnxruntime.ai/docs/) that malicious graphs can exhaust resources.
3. After review, profile one approved session on GPU and forced CPU. Compare against manually annotated images, including an empty scene, a handheld helmet, occlusion and two workers. Inspect where the model places negative boxes. A full-body negative needs a different spatial test from a bare-head box.
4. Tune confidence, ambiguity and confirmation thresholds on calibration clips only. Freeze version and settings. Use [held-out tests](TESTING.md) to report each class separately, unknown coverage, per-worker errors, latency and false alerts. Compare 896 only if resources permit. Reject improvements that rely on converting unknowns to violations.
5. If either required PPE class fails, explicitly mark the MVP incomplete. An approved person-only detector can demonstrate tracking and intrusion with PPE disabled and **UNKNOWN**. A COCO baseline cannot establish PPE compliance. Without any approved model, offer camera-only preview with AI unavailable.

## Authorised fine-tuning plan

Only during authorised development or a separately allowed later project, pin dataset versions, licences and checksums. The [official class file](https://github.com/ultralytics/ultralytics/blob/main/ultralytics/cfg/datasets/construction-ppe.yaml) and current documentation distinguish person 5, helmet 0, vest 2, missing helmet 6 and missing vest 11. Older discussions and releases differ. Check the actual archive. The November 2026 release describes 1,000 images with an 800/200 split and no independent test set. The newer 1,012-image listing adds individually credited photographs. Never mix these IDs with the model table.

Audit permissions, label coverage, occlusion, site diversity and duplicates. Split by recording, site and worker group before augmentation. Keep separate, consented, representative webcam clips for final testing. Start from verified official nano weights, record seeds, dataset manifest, device, hyperparameters, epochs, stopped runs and per-class validation. Try a small batch at 640 and reduce it on memory pressure. Select on validation, export to a fixed ONNX contract, compare predictions with the source model, hash and repeat the release tests. Preserve attribution. Do not train on unverified incident feedback.

FORTNITE LOCAL BASELINE - November 6, 2026

Prepared from Roboflow public datasets, separately from existing Overwatch/MLB
models. No customer assignment, backend publication, source push, or CI run.

TRAINING
YOLO11 Small, official generic pretrained weights, 640 input, batch 16,
100 maximum epochs, early stopping patience 20, mosaic 0.5, two loader workers,
eight CPU math threads. Stretch preprocessing matches the source exports.
Training runtime: existing TrainingRuntime-cu128, RTX 5070 Ti 16 GB.
Run: C:\Users\proxs\Documents\ApolloModels\Fortnite\fortnite-yolo11s-curated-v1-20261106
Live progress: run Open-Progress.ps1 in this folder. Closing the viewer does not
stop the background trainer. Keep the PC powered on. Automatic sleep is inhibited
only while this training launcher is running. To request a cooperative stop,
create cancel.request in this folder; completed checkpoints remain.
Completion is confirmed only by the run's final-status.json, not this document.

CURATION
Reviewed all 1324 images from the two selected exports in annotated contact sheets.
Retained 892: 759 train / 76 validation / 57 test; 1020 target boxes, 93 backgrounds.
28 menu/promotional images, 80 questionable self-player/inconsistent-label images,
81 menu/respawn/transition images, 145 repeated source frames or decoded images,
and 98 repetitive background images were excluded. Originals are preserved.
Known videos and perceptual clusters (64-bit pHash distance <=5, also mirrored)
stay in one split. Exact/source-frame/group overlap checks passed.
Original Roboflow split assignments were replaced with this grouped split.
See curation-summary.json, curation-inventory.jsonl and curation-exclusions.json.
No exhaustive bounding-box relabeling was performed. Similar images with unknown
source ancestry can remain. Metrics are provisional until tested on fresh gameplay.

TARGET MEANING
One target class, player: visible non-local gameplay characters from the reviewed
labels. fortnite-v2's Enemy class maps to player; its Player (local avatar) class
is removed from targets. This is NOT a validated friend/enemy/team classifier.
Some creative/practice targets or teammates in the source data may still be
recognized. Do not automatically equip or publish based on training metrics alone.

ATTRIBUTION / DATA SOURCES
1. Fortnite enemy v4, by Fortnite, Roboflow Universe, declared CC BY 4.0.
https://universe.roboflow.com/fortnite-kzf4e/fortnite-enemy-foc13/dataset/4
Original ZIP: C:\Users\proxs\Downloads\Fortnite enemy.v4i.yolov8.zip
SHA256: e1e2e2f5f140b9bc5e101daa1aa4565543f2af0ef9f8cabe986eb0ebaca2edc2
781 retained from 920. Class player retained as player.

2. fortnite v2 version 1, by Fortnite, Roboflow Universe, declared CC BY 4.0.
https://universe.roboflow.com/fortnite-e1zay/fortnite-v2/dataset/1
Original ZIP: C:\Users\proxs\Downloads\fortnite v2.v1i.yolov8.zip
SHA256: 59873cdc9cae243e33237bf07372f743134ffa5e3f97001e52e6d3e632fb2ebc
111 retained from 404. Enemy mapped to player; local Player ignored.

License link for the dataset authors' stated licenses:
https://creativecommons.org/licenses/by/4.0/
Changes: selected images, removed duplicates, remapped labels, regrouped splits.
No provider endorsement implied. Source credits and original metadata preserved.

REJECTED CANDIDATES
Fortnite Player Detection v1 (496) was downloaded but not used after the sample
showed many rotations, heavy transformations, and menu art.
https://universe.roboflow.com/fortnite-player-detection-2dqrw/fortnite-player-detection-ezmk0/dataset/1
The larger 8,587- and 9,933-image exports inspected on Roboflow also showed
rotated imagery and promotional/menu content; not used for this baseline.
The later fortnite-v2 version 3 showed numerous black transition frames; version
1 was selected for its more readily auditable gameplay and class semantics.

FOUNDATION MODEL
Official Ultralytics YOLO11s, fetched through the installed Ultralytics downloader:
https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo11s.pt
https://docs.ultralytics.com/models/yolo11/
No Overwatch checkpoints or their training ancestry were used.
App-native training receipts record the exact foundation and output hashes.

Fortnite expanded local experiment - November 6, 2026

18,485 selected images: 13,795 training / 3,733 validation / 957 test.
22,009 target boxes; 490 negative images. One target class: player.
Sources, archive hashes and declared license attribution: expanded-v2/data.yaml.
Full retained inventory and exclusion reasons: expanded-v2/inventory.jsonl,
expanded-v2/exclusions.json and expanded-v2/preparation-summary.json.

Selected gameplay from three new archives plus the previously screened 892-image
baseline. Removed skin catalogs, extra exports of the same source filename,
invalid annotations and reviewed bad views. Known recording families and
perceptually similar frames stay in one split. Visual review was sampled;
unknown recording ancestry and missing or incorrect labels can remain.
This detector does not establish reliable teammate/enemy discrimination.

Model: generic pretrained YOLO11s, 640 input, batch 16, up to 100 epochs,
early stopping patience 20, two data loader workers, eight CPU math threads.
The run evaluates its best checkpoint on the held-out test images, then exports
fortnite-player-v2.onnx and its Apollo model manifest. Compare on new gameplay;
these evaluation images differ from the small pilot's evaluation set.

Output:
C:\Users\proxs\Documents\ApolloModels\Fortnite\fortnite-yolo11s-expanded-v2-20261106
Log: same path with .log suffix.
Background launcher: run_expanded_training.py
Launch/result receipts: active-expanded-training.json, expanded-launcher-result.json.
Progress: Apollo Dataset Studio --watch-training <output path>.
Closing the progress window or chat does not stop training. Keep Windows running;
the launcher requests that automatic system sleep be held off during training.
Cooperative stop: create cancel-expanded-v2.request beside this README.

Saved separately. No customer assignment, publication, CI or existing model changes.

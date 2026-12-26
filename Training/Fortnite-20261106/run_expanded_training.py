"""Run the expanded Fortnite experiment independently of the Studio progress viewer."""
import ctypes
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent
RUN = Path(r'C:\Users\proxs\Documents\ApolloModels\Fortnite\fortnite-yolo11s-expanded-v2-20261106')
TRAIN = Path(r'C:\Users\proxs\AppData\Local\ApolloDatasetStudio\versions\20261018-studio-live-progress\aim\train.py')
WEIGHTS = Path(r'C:\Users\proxs\Documents\Apollo\FoundationModels\yolo11s.pt')

def main():
    assert not RUN.exists(), 'Preserve existing runs; do not restart over their output'
    data = ROOT / 'expanded-v2/data.yaml'
    assert data.is_file() and TRAIN.is_file() and WEIGHTS.is_file()
    assert not (ROOT / 'cancel-expanded-v2.request').exists(), 'Clear a prior cancellation deliberately'
    RUN.parent.mkdir(parents=True, exist_ok=True)
    command = [sys.executable, '-u', str(TRAIN), '--data', str(data),
               '--output', str(RUN), '--target-class', 'player', '--weights', str(WEIGHTS),
               '--epochs', '100', '--patience', '20', '--size', '640', '--batch', '16',
               '--workers', '2', '--optimizer', 'auto', '--mosaic', '0.5',
               '--preprocessing', 'stretch', '--model-name', 'fortnite-player-v2',
               '--cancel', str(ROOT / 'cancel-expanded-v2.request')]
    env = os.environ.copy()
    for key in ('OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
        env[key] = '8'
    env.update(PYTHONUNBUFFERED='1', PYTHONIOENCODING='utf-8', YOLO_AUTOINSTALL='false')
    keepawake = ctypes.windll.kernel32.SetThreadExecutionState
    keepawake(0x80000001)
    try:
        with RUN.with_suffix('.log').open('x', encoding='utf-8') as log:
            child = subprocess.Popen(command, cwd=str(WEIGHTS.parent), env=env,
                                     stdout=log, stderr=subprocess.STDOUT,
                                     creationflags=subprocess.CREATE_NO_WINDOW)
            receipt = {'launcher_pid': os.getpid(), 'trainer_pid': child.pid,
                       'started_unix': time.time(), 'run': str(RUN), 'command': command,
                       'log': str(RUN.with_suffix('.log'))}
            (ROOT / 'active-expanded-training.json').write_text(json.dumps(receipt, indent=2))
            code = child.wait()
            receipt.update(exit_code=code, finished_unix=time.time())
            (ROOT / 'expanded-launcher-result.json').write_text(json.dumps(receipt, indent=2))
            return code
    finally:
        keepawake(0x80000000)

if __name__ == '__main__':
    sys.exit(main())

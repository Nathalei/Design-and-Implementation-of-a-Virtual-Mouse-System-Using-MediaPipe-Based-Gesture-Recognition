import csv
import time
from pathlib import Path


class MetricsRecorder:
    def __init__(self, output_file="gesture_metrics.csv", enabled=True):
        self.enabled = enabled
        self.path = Path(output_file)
        if self.enabled and not self.path.exists():
            with self.path.open("w", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                writer.writerow(["timestamp", "context", "gesture", "action", "fps", "stable_frames"])

    def record(self, mode, gesture, action, fps, stable_frames):#每次动作触发时追加一行数据
        if not self.enabled:
            return
        with self.path.open("a", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow([time.time(), mode, gesture, action, round(fps, 2), stable_frames])

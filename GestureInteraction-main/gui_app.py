import json
import sys
import time
from pathlib import Path

import cv2
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtGui import QImage, QPixmap
from PyQt5.QtWidgets import (
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from action_controller import ActionController
from config import load_config
from gesture_recognizer import GestureRecognizer, GestureState
from HandTrackingModule import HandDetector
from metrics import MetricsRecorder
from ui_panel import GestureVisualizer


class ValueSlider(QWidget):#自定义滑块组件
    def __init__(self, title, minimum, maximum, value, parent=None):
        super().__init__(parent)
        self.title_label = QLabel(title)
        self.value_label = QLabel(str(value))
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(minimum, maximum)
        self.slider.setValue(value)
        self.slider.valueChanged.connect(lambda v: self.value_label.setText(str(v)))

        top = QHBoxLayout()
        top.addWidget(self.title_label)
        top.addStretch(1)
        top.addWidget(self.value_label)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 4, 0, 4)
        layout.addLayout(top)
        layout.addWidget(self.slider)

    def value(self):
        return self.slider.value()


class StatCard(QFrame):#自定义统计卡片
    def __init__(self, title, value="0", parent=None):
        super().__init__(parent)
        self.setObjectName("statCard")
        self.value_label = QLabel(value)
        self.value_label.setObjectName("statValue")
        title_label = QLabel(title)
        title_label.setObjectName("statTitle")

        layout = QVBoxLayout(self)
        layout.addWidget(title_label)
        layout.addWidget(self.value_label)

    def set_value(self, value):
        self.value_label.setText(str(value))


class GestureStudioWindow(QMainWindow):#主窗口类
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Gesture Interaction Studio")
        self.resize(1380, 820)

        self.config_path = Path("config.json")
        self.config = load_config(str(self.config_path))

        self.cap = None
        self.detector = None
        self.recognizer = None
        self.controller = None
        self.metrics = None
        self.visualizer = GestureVisualizer(self.config)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.process_frame)

        self.prev_time = time.time()
        self.fps_values = []
        self.recognition_count = 0
        self.action_count = 0
        self.false_touch_count = 0
        self.last_action = "-"
        self.current_gesture = GestureState("none", "none", [], 0)

        self.build_ui()
        self.apply_style()
        self.sync_labels()

    def build_ui(self):#构建界面布局
        root = QWidget()
        self.setCentralWidget(root)

        self.preview = QLabel("点击“启动识别”开始摄像头预览")
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setObjectName("preview")
        self.preview.setMinimumSize(860, 560)

        right_panel = QFrame()
        right_panel.setObjectName("sidePanel")
        right_layout = QVBoxLayout(right_panel)
        right_layout.setSpacing(14)

        title = QLabel("控制面板")
        title.setObjectName("panelTitle")
        right_layout.addWidget(title)

        button_row = QHBoxLayout()
        self.start_button = QPushButton("启动识别")
        self.stop_button = QPushButton("停止")
        self.stop_button.setEnabled(False)
        self.start_button.clicked.connect(self.start)
        self.stop_button.clicked.connect(self.stop)
        button_row.addWidget(self.start_button)
        button_row.addWidget(self.stop_button)
        right_layout.addLayout(button_row)

        self.status_labels = {}
        status_box = QFrame()
        status_box.setObjectName("statusBox")
        status_layout = QGridLayout(status_box)
        for row, key in enumerate(["当前界面", "当前手势", "当前动作", "FPS", "音量"]):
            name = QLabel(key)
            value = QLabel("-")
            value.setObjectName("statusValue")
            self.status_labels[key] = value
            status_layout.addWidget(name, row, 0)
            status_layout.addWidget(value, row, 1)
        right_layout.addWidget(status_box)

        self.click_slider = ValueSlider("点击阈值", 20, 90, int(self.config["mouse"]["click_distance"]))
        self.stable_slider = ValueSlider("稳定帧数", 1, 12, int(self.config["mouse"]["stable_frames"]))
        self.smooth_slider = ValueSlider("平滑系数", 1, 15, int(self.config["mouse"]["smooth"]))
        right_layout.addWidget(self.click_slider)
        right_layout.addWidget(self.stable_slider)
        right_layout.addWidget(self.smooth_slider)

        self.click_slider.slider.valueChanged.connect(self.apply_runtime_params)
        self.stable_slider.slider.valueChanged.connect(self.apply_runtime_params)
        self.smooth_slider.slider.valueChanged.connect(self.apply_runtime_params)

        self.save_button = QPushButton("保存配置")
        self.save_button.clicked.connect(self.save_config)
        right_layout.addWidget(self.save_button)
        right_layout.addStretch(1)

        self.stat_recognitions = StatCard("识别次数")
        self.stat_actions = StatCard("触发次数")
        self.stat_fps = StatCard("平均 FPS")
        self.stat_false = StatCard("误触标记")
        self.false_button = QPushButton("标记误触")
        self.false_button.clicked.connect(self.mark_false_touch)

        bottom = QFrame()
        bottom.setObjectName("bottomPanel")
        bottom_layout = QHBoxLayout(bottom)
        bottom_layout.addWidget(self.stat_recognitions)
        bottom_layout.addWidget(self.stat_actions)
        bottom_layout.addWidget(self.stat_fps)
        bottom_layout.addWidget(self.stat_false)
        bottom_layout.addWidget(self.false_button)

        main_row = QHBoxLayout()
        main_row.addWidget(self.preview, stretch=5)
        main_row.addWidget(right_panel, stretch=2)

        layout = QVBoxLayout(root)
        layout.addLayout(main_row, stretch=1)
        layout.addWidget(bottom)

    def apply_style(self):
        self.setStyleSheet(
            """
            QMainWindow, QWidget {
                background: #eef3f8;
                color: #1f2a37;
                font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
                font-size: 14px;
            }
            #preview {
                background: #dfe7ef;
                border: 1px solid #b8c5d1;
                border-radius: 6px;
                color: #66788a;
            }
            #sidePanel, #bottomPanel, #statusBox, #statCard {
                background: #ffffff;
                border: 1px solid #cbd7e3;
                border-radius: 6px;
            }
            #panelTitle {
                font-size: 22px;
                font-weight: 700;
                color: #16324f;
            }
            QPushButton {
                background: #e7eef6;
                color: #1f2a37;
                border: 1px solid #b7c6d6;
                border-radius: 5px;
                padding: 8px 12px;
            }
            QPushButton:hover {
                background: #d6e7f5;
                border-color: #79a8c9;
            }
            QPushButton:checked {
                background: #0f8aa0;
                color: #ffffff;
                border-color: #0b6d80;
            }
            QPushButton:disabled {
                color: #93a1af;
                background: #edf1f5;
            }
            QSlider::groove:horizontal {
                height: 5px;
                background: #c9d5e2;
                border-radius: 2px;
            }
            QSlider::sub-page:horizontal {
                background: #4ba3c7;
                border-radius: 2px;
            }
            QSlider::handle:horizontal {
                width: 16px;
                margin: -6px 0;
                border-radius: 8px;
                background: #ffb84d;
                border: 1px solid #c9871b;
            }
            #statusValue, #statValue {
                color: #0f7d95;
                font-weight: 700;
            }
            #statTitle {
                color: #65758a;
            }
            #statValue {
                font-size: 24px;
            }
            """
        )

    def start(self):
        if self.cap is not None:
            return

        cam = self.config["camera"]
        self.cap = cv2.VideoCapture(cam.get("index", 0))
        self.cap.set(3, cam.get("width", 1280))
        self.cap.set(4, cam.get("height", 720))

        if not self.cap.isOpened():
            self.cap.release()
            self.cap = None
            QMessageBox.warning(self, "摄像头错误", "无法打开摄像头，请检查 config.json 中的 camera.index。")
            return

        detector_config = self.config["detector"]
        self.detector = HandDetector(
            mode=False,
            maxHands=detector_config.get("max_hands", 1),
            detectionCon=detector_config.get("detection_confidence", 0.8),
            minTrackCon=detector_config.get("tracking_confidence", 0.5),
            verbose=self.config.get("logging", {}).get("verbose", False),
        )
        self.recognizer = GestureRecognizer(
            click_distance=self.config["mouse"].get("click_distance", 43),
            click_release_distance=self.config["mouse"].get("click_release_distance", 58),
            stable_frames=self.config["mouse"].get("stable_frames", 3),
        )
        self.controller = ActionController(self.config)
        self.metrics = MetricsRecorder(
            output_file=self.config["metrics"].get("output_file", "gesture_metrics.csv"),
            enabled=self.config["metrics"].get("enabled", True),
        )
        self.prev_time = time.time()
        self.start_button.setEnabled(False)
        self.stop_button.setEnabled(True)
        self.timer.start(30)
        self.sync_labels()

    def stop(self):
        self.timer.stop()
        if self.controller:
            self.controller.close()
        if self.cap:
            self.cap.release()
        self.cap = None
        self.detector = None
        self.recognizer = None
        self.controller = None
        self.metrics = None
        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)
        self.preview.setText("已停止识别")

    def process_frame(self):#pyQt版本的主循环
        if not self.cap:
            return

        success, img = self.cap.read()
        if not success:
            self.stop()
            QMessageBox.warning(self, "摄像头错误", "读取摄像头画面失败。")
            return

        if self.config["camera"].get("flip", True):
            img = cv2.flip(img, 1)

        hands, img = self.detector.findHands(
            img,
            flipType=False,
            draw=self.config.get("ui", {}).get("show_landmarks", True),
        )
        self.draw_control_region(img)

        action = ""
        if hands:
            hand = hands[0]
            fingers = self.detector.fingersUp(hand)
            lm_list = hand["lmList"]
            distance, _ = self.detector.findDistance(lm_list[8][0:2], lm_list[12][0:2])
            self.current_gesture = self.recognizer.update(fingers, distance, hand)
            self.recognition_count += 1
            action = self.controller.handle(self.current_gesture, hand)
            self.visualizer.draw(img, hand, self.current_gesture, self.controller.mode, action)
        else:
            if self.controller:
                self.controller.close()
            if self.recognizer:
                self.recognizer.reset()
            self.current_gesture = GestureState("none", "none", [], 0)

        now = time.time()
        fps = 1.0 / max(now - self.prev_time, 0.0001)
        self.prev_time = now
        self.fps_values.append(fps)
        self.fps_values = self.fps_values[-120:]

        if action:
            self.last_action = action
            if action not in ("mouse_move", "volume_cooling", "media_cooling", "fist_ignored", "presentation_fist_ignored"):
                self.action_count += 1
            if self.metrics:
                self.metrics.record(
                    self.controller.mode,
                    self.current_gesture.raw_name,
                    action,
                    fps,
                    self.current_gesture.stable_frames,
                )

        self.update_status(fps)
        self.show_frame(img)

    def draw_control_region(self, img):
        if not self.config.get("ui", {}).get("show_region", True):
            return
        region = self.config["control_region"]
        cv2.rectangle(
            img,
            (region["x1"], region["y1"]),
            (region["x2"], region["y2"]),
            (0, 255, 255),
            3,
        )

    def show_frame(self, img):
        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        qimg = QImage(rgb.data, w, h, ch * w, QImage.Format_RGB888).copy()
        pixmap = QPixmap.fromImage(qimg).scaled(
            self.preview.size(),
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation,
        )
        self.preview.setPixmap(pixmap)

    def update_status(self, fps):
        context = self.controller.mode if self.controller else "desktop"
        volume = self.controller.get_volume_scalar() if self.controller else None
        avg_fps = sum(self.fps_values) / len(self.fps_values) if self.fps_values else 0

        self.status_labels["当前界面"].setText(context)
        self.status_labels["当前手势"].setText(self.current_gesture.raw_name)
        self.status_labels["当前动作"].setText(self.last_action)
        self.status_labels["FPS"].setText("{:.1f}".format(fps))
        self.status_labels["音量"].setText("-" if volume is None else "{}%".format(int(volume * 100)))

        self.stat_recognitions.set_value(self.recognition_count)
        self.stat_actions.set_value(self.action_count)
        self.stat_fps.set_value("{:.1f}".format(avg_fps))
        self.stat_false.set_value(self.false_touch_count)
        self.sync_labels()

    def sync_labels(self):
        current_context = self.controller.mode if self.controller else "desktop"
        self.status_labels["当前界面"].setText(current_context)

    def apply_runtime_params(self):
        mouse = self.config["mouse"]
        mouse["click_distance"] = self.click_slider.value()
        mouse["click_release_distance"] = self.click_slider.value() + 15
        mouse["stable_frames"] = self.stable_slider.value()
        mouse["smooth"] = self.smooth_slider.value()

        if self.recognizer:
            self.recognizer.click_distance = mouse["click_distance"]
            self.recognizer.click_release_distance = mouse["click_release_distance"]
            self.recognizer.stable_frames = mouse["stable_frames"]

    def save_config(self):#将当前参数保存到config.json
        self.apply_runtime_params()
        with self.config_path.open("w", encoding="utf-8") as file:
            json.dump(self.config, file, ensure_ascii=False, indent=2)
        QMessageBox.information(self, "保存成功", "配置已保存到 config.json。")

    def mark_false_touch(self):
        self.false_touch_count += 1
        self.stat_false.set_value(self.false_touch_count)

    def closeEvent(self, event):
        self.stop()
        event.accept()


def main():
    app = QApplication(sys.argv)
    window = GestureStudioWindow()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()

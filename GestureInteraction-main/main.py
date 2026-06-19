import time

import cv2

from action_controller import ActionController#导入动作控制模块
from config import load_calibration, load_config, save_calibration#导入配置读取和校准保存函数
from gesture_recognizer import GestureRecognizer, GestureState#导入手势识别模块
from HandTrackingModule import HandDetector#导入mediapipe手部检测封装
from metrics import MetricsRecorder#导入实验数据记录模块
from ui_panel import GestureVisualizer, StatusPanel#导入opencv可视化界面模块

#把配置文件中的mediapipe参数转成检测器实例
def build_detector(config):#从配置文件中读取检测参数
    detector_config = config["detector"]
    return HandDetector(
        mode=False,
        maxHands=detector_config.get("max_hands", 1),
        detectionCon=detector_config.get("detection_confidence", 0.8),
        minTrackCon=detector_config.get("tracking_confidence", 0.5),
        verbose=config.get("logging", {}).get("verbose", False),
    )

#用于适配不同用户手掌大小和摄像头距离
def apply_calibration(config):#读取校准文件
    calibration = load_calibration(config)
    if "click_distance" in calibration:
        config["mouse"]["click_distance"] = calibration["click_distance"]
        if "click_release_distance" not in calibration:
            config["mouse"]["click_release_distance"] = calibration["click_distance"] + 15
    if "control_region" in calibration:
        config["control_region"].update(calibration["control_region"])


def main():
    config = load_config()#读取系统配置
    apply_calibration(config)#应用校准参数

    camera_config = config["camera"]
    cap = cv2.VideoCapture(camera_config.get("index", 0))
    cap.set(3, camera_config.get("width", 1280))#设置摄像头分辨率
    cap.set(4, camera_config.get("height", 720))

    detector = build_detector(config)
    recognizer = GestureRecognizer(
        click_distance=config["mouse"].get("click_distance", 43),
        click_release_distance=config["mouse"].get("click_release_distance"),
        stable_frames=config["mouse"].get("stable_frames", 2),
    )
    controller = ActionController(config)
    panel = StatusPanel(config)
    visualizer = GestureVisualizer(config)
    metrics = MetricsRecorder(
        output_file=config["metrics"].get("output_file", "gesture_metrics.csv"),
        enabled=config["metrics"].get("enabled", True),
    )

    prev_time = time.time()
    current_gesture = GestureState("none", "none", [], 0)
    action = ""
    last_distance = None

    try:
        while True:
            success, img = cap.read()
            if not success:
                print("Camera frame read failed. Check camera index in config.json.")
                break

            if camera_config.get("flip", True):
                img = cv2.flip(img, 1)#镜像翻转

            hands, img = detector.findHands(#检测手部关键点
                img,
                flipType=False,
                draw=config.get("ui", {}).get("show_landmarks", True),
            )

            action = ""
            if hands:
                hand = hands[0]
                fingers = detector.fingersUp(hand)#判断五指伸展状态
                lmList = hand["lmList"]
                last_distance, _ = detector.findDistance(lmList[8][0:2], lmList[12][0:2])#计算食指和中指指尖距离
                current_gesture = recognizer.update(fingers, last_distance, hand)#识别当前手势
                action = controller.handle(current_gesture, hand)#执行对应动作
                visualizer.draw(img, hand, current_gesture, controller.mode, action)#绘制手势反馈
            else:#如果没有检测到手
                controller.close()
                recognizer.reset()
                current_gesture = GestureState("none", "none", [], 0)
                last_distance = None

            now = time.time()
            fps = 1.0 / max(now - prev_time, 0.0001)
            prev_time = now

            if action:#动作触发时，写入csv
                metrics.record(controller.mode, current_gesture.raw_name, action, fps, current_gesture.stable_frames)

            panel.draw(#绘制状态面板
                img,
                controller.mode,
                current_gesture,
                action,
                fps,
                controller.active_process,
                controller.get_volume_scalar(),
            )

            cv2.imshow("Gesture Interaction", img)
            key = cv2.waitKey(1) & 0xFF
            if key == 27:
                break
            if key == ord("c") and last_distance is not None:#按c校准点击阈值
                threshold = max(20, int(last_distance * 1.2))
                config["mouse"]["click_distance"] = threshold
                config["mouse"]["click_release_distance"] = threshold + 15
                recognizer.click_distance = threshold
                recognizer.click_release_distance = threshold + 15
                save_calibration({"click_distance": threshold, "click_release_distance": threshold + 15}, config)
                print("Calibrated click distance:", threshold)

    finally:
        controller.close()
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()

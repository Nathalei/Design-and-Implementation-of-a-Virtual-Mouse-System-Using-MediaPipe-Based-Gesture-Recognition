import math

import cv2
import mediapipe as mp


class HandDetector:
    """MediaPipe hand detector wrapper used by the gesture interaction system."""

    def __init__(self, mode=False, maxHands=2, detectionCon=0.5, minTrackCon=0.5, verbose=False):
        self.mode = mode
        self.maxHands = maxHands
        self.detectionCon = detectionCon
        self.minTrackCon = minTrackCon
        self.verbose = verbose

        self.mpHands = mp.solutions.hands
        self.hands = self.mpHands.Hands(
            static_image_mode=self.mode,
            max_num_hands=self.maxHands,
            min_detection_confidence=self.detectionCon,
            min_tracking_confidence=self.minTrackCon,
        )
        self.mpDraw = mp.solutions.drawing_utils
        self.tipIds = [4, 8, 12, 16, 20]
        self.results = None

    def findHands(self, img, draw=True, flipType=True):
        """Find hands and return landmark, bounding box, center and hand type."""
        imgRGB = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        self.results = self.hands.process(imgRGB)

        allHands = []
        h, w, _ = img.shape

        if self.verbose:
            print("multi_handedness:", self.results.multi_handedness)

        if self.results.multi_hand_landmarks:#遍历每只手的21个关键点
            for handType, handLms in zip(self.results.multi_handedness, self.results.multi_hand_landmarks):
                myHand = {}
                lmList = []#保存21个关键点
                xList = []
                yList = []
                for lm in handLms.landmark:
                    px, py, pz = int(lm.x * w), int(lm.y * h), int(lm.z * w)#把归一化坐标转换成像素坐标
                    lmList.append([px, py, pz])
                    xList.append(px)
                    yList.append(py)

                xmin, xmax = min(xList), max(xList)
                ymin, ymax = min(yList), max(yList)
                bbox = xmin, ymin, xmax - xmin, ymax - ymin#保存手部边界框
                center = (bbox[0] + bbox[2] // 2, bbox[1] + bbox[3] // 2)#保存手部中心点

                myHand["lmList"] = lmList
                myHand["bbox"] = bbox
                myHand["center"] = center

                label = handType.classification[0].label
                if flipType:
                    myHand["type"] = "Left" if label == "Right" else "Right"
                else:
                    myHand["type"] = label
                allHands.append(myHand)

                if draw:
                    self.mpDraw.draw_landmarks(img, handLms, self.mpHands.HAND_CONNECTIONS)
                    cv2.rectangle(
                        img,
                        (bbox[0] - 20, bbox[1] - 20),
                        (bbox[0] + bbox[2] + 20, bbox[1] + bbox[3] + 20),
                        (255, 0, 255),
                        2,
                    )
                    cv2.putText(
                        img,
                        myHand["type"],
                        (bbox[0] - 30, bbox[1] - 30),
                        cv2.FONT_HERSHEY_PLAIN,
                        2,
                        (255, 0, 255),
                        2,
                    )

        if draw:
            return allHands, img
        return allHands

    def fingersUp(self, myHand):#根据关键点位置判断5跟手指是否伸出
        """Return a five-element list indicating which fingers are extended."""
        fingers = []
        myHandType = myHand["type"]
        myLmList = myHand["lmList"]
        if not myLmList:
            return fingers
    #拇指需要区分左右手，因为左右手拇指方向相反
        if myHandType == "Right":
            fingers.append(1 if myLmList[self.tipIds[0]][0] < myLmList[self.tipIds[0] - 1][0] else 0)
        else:
            fingers.append(1 if myLmList[self.tipIds[0]][0] > myLmList[self.tipIds[0] - 1][0] else 0)

        for idx in range(1, 5):
            fingers.append(1 if myLmList[self.tipIds[idx]][1] < myLmList[self.tipIds[idx] - 2][1] else 0)
        return fingers

    def findDistance(self, p1, p2, img=None):#计算两个点之间的欧式距离
        """Calculate distance between two points and optionally draw the result."""
        x1, y1 = p1
        x2, y2 = p2
        cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
        length = math.hypot(x2 - x1, y2 - y1)
        info = (x1, y1, x2, y2, cx, cy)

        if img is not None:
            cv2.circle(img, (x1, y1), 15, (255, 0, 255), cv2.FILLED)
            cv2.circle(img, (x2, y2), 15, (255, 0, 255), cv2.FILLED)
            cv2.line(img, (x1, y1), (x2, y2), (255, 0, 255), 3)
            cv2.circle(img, (cx, cy), 15, (255, 0, 255), cv2.FILLED)
            return length, info, img
        return length, info


def main():
    cap = cv2.VideoCapture(0)
    detector = HandDetector(detectionCon=0.8, maxHands=2)
    while True:
        success, img = cap.read()
        if not success:
            break
        hands, img = detector.findHands(img)
        if hands and len(hands) == 2:
            lmList1 = hands[0]["lmList"]
            lmList2 = hands[1]["lmList"]
            detector.findDistance(lmList1[8][0:2], lmList2[8][0:2], img)
        cv2.imshow("Image", img)
        if cv2.waitKey(1) & 0xFF == 27:
            break
    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()

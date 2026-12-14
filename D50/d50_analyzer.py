"""손 사진을 가위바위보로 판독하고 성공한 결과를 CSV에 기록한다."""

import csv
from datetime import datetime
from pathlib import Path

CSV_PATH = Path(__file__).resolve().with_name("events.csv")
MODEL_PATH = CSV_PATH.with_name("hand_landmarker.task")
MAX_PIXELS = 12_000_000
GESTURES = {0: "바위", 2: "가위", 4: "보"}


class InvalidPhoto(ValueError):
    """형식이 맞지 않거나 너무 크거나 읽을 수 없는 사진에 대한 입력 오류."""


def load_photo(photo):
    """읽기용 파일 photo에서 JPG 또는 PNG를 읽고 RGB 배열을 반환한다.

    RGB 배열은 사진의 각 픽셀을 빨강, 초록, 파랑 값으로 나타낸다.
    사진이 손상되었거나 1,200만 픽셀을 넘으면 InvalidPhoto를 발생시킨다.
    """
    import numpy as np
    from PIL import Image, ImageOps

    try:
        with Image.open(photo, formats=("JPEG", "PNG")) as image:
            if image.width * image.height > MAX_PIXELS:
                raise InvalidPhoto("사진의 픽셀 수가 1,200만 이하여야 합니다.")
            return np.array(ImageOps.exif_transpose(image).convert("RGB"))
    except Image.DecompressionBombError as error:
        raise InvalidPhoto("사진의 픽셀 수가 1,200만 이하여야 합니다.") from error
    except OSError as error:
        raise InvalidPhoto("사진을 읽을 수 없습니다. JPG 또는 PNG 사진을 골라 주세요.") from error


def detect_hand(photo):
    """사진 파일 photo를 모델에 전달하고 손의 관절 좌표가 담긴 결과를 반환한다.

    랜드마크는 손목, 마디, 손끝처럼 모델이 찾아낸 위치이며 손이 없으면 목록이 비어 있다.
    """
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision

    rgb = load_photo(photo)
    image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
    options = vision.HandLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(MODEL_PATH)),
        running_mode=vision.RunningMode.IMAGE,
        num_hands=1,
    )
    with vision.HandLandmarker.create_from_options(options) as detector:
        return detector.detect(image)


def count_fingers(result):
    """손이 검출된 result에서 첫 손의 검지부터 새끼까지 펴진 개수(0~4)를 반환한다."""
    hand = result.hand_landmarks[0]
    count = 0
    # 손가락 끝점이 두 번째 마디보다 위에 있으면 y가 더 작다.
    for tip, joint in [(8, 6), (12, 10), (16, 14), (20, 18)]:
        if hand[tip].y < hand[joint].y:
            count += 1
    return count


def analyze(photo):
    """사진 파일 photo를 판독하고 result(판독 결과)와 detail(설명)을 반환한다.

    가위, 바위, 보로 판독된 경우에 CSV에 시각, 입력 종류, 결과를 한 줄 추가한다.
    """
    result = detect_hand(photo)
    if not result.hand_landmarks:
        return {"result": "손을 찾지 못했습니다", "detail": "손 전체가 보이는 사진을 올려 주세요."}

    count = count_fingers(result)
    gesture = GESTURES.get(count)
    if gesture is None:
        return {"result": "판독할 수 없습니다", "detail": f"펴진 손가락 {count}개 (엄지 제외)"}

    with CSV_PATH.open("a", encoding="utf-8", newline="") as csv_file:
        csv.writer(csv_file).writerow([datetime.now().strftime("%H:%M:%S"), "사진", gesture])

    return {"result": gesture, "detail": f"펴진 손가락 {count}개 (엄지 제외)"}


def read_records():
    """CSV 세 칸을 time, camera, value로 이름 붙여 기록 목록을 반환한다.

    CSV가 아직 없으면 빈 목록을 반환한다.
    """
    rows = []
    if CSV_PATH.exists():
        with CSV_PATH.open(encoding="utf-8-sig", newline="") as csv_file:
            for fields in csv.reader(csv_file):
                if len(fields) >= 3:
                    rows.append({"time": fields[0], "camera": fields[1], "value": fields[2]})
    return rows

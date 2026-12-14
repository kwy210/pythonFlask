# d52_analyzer.py
"""손 사진을 가위바위보로 판독하고, CSV 기록을 읽거나 저장한다."""
import csv
import time
from pathlib import Path

import mediapipe as mp
import numpy as np
from mediapipe.tasks.python import BaseOptions, vision
from PIL import Image, ImageOps

CSV_PATH = Path(__file__).with_name("events.csv")
MODEL_PATH = Path(__file__).with_name("hand_landmarker.task")
MAX_PIXELS = 12_000_000
FINGER_PAIRS = [(8, 6), (12, 10), (16, 14), (20, 18)]
SHAPES = {0: "바위", 2: "가위", 4: "보"}


class InvalidPhoto(ValueError):
    """형식, 파일 손상 또는 픽셀 수 제한 때문에 읽을 수 없는 사진의 입력 오류."""


def load_photo(image_path):
    """image_path에 있는 JPG 또는 PNG 사진을 MediaPipe 이미지로 반환한다.

    사진의 픽셀 수를 검사한 뒤 회전 정보를 반영하고 RGB로 변환한다.
    사진을 열거나 읽을 수 없거나 픽셀 수 제한을 넘으면 InvalidPhoto를 발생시킨다.
    """
    try:
        with Image.open(image_path, formats=("JPEG", "PNG")) as photo:
            if photo.width * photo.height > MAX_PIXELS:
                raise InvalidPhoto("사진의 픽셀 수가 1,200만 이하여야 합니다.")
            rgb = ImageOps.exif_transpose(photo).convert("RGB")
    except Image.DecompressionBombError as error:
        raise InvalidPhoto("사진의 픽셀 수가 1,200만 이하여야 합니다.") from error
    except OSError as error:
        raise InvalidPhoto("사진을 읽을 수 없습니다. JPG 또는 PNG 사진을 골라 주세요.") from error
    return mp.Image(image_format=mp.ImageFormat.SRGB, data=np.asarray(rgb))


def count_fingers(hand):
    """한 손의 좌표 목록 hand에서 펴졌다고 판단한 손가락의 개수를 반환한다.

    검지부터 새끼까지 손가락 끝의 y 좌표가 비교할 마디의 y보다 작으면 1을 더한다.
    사진에서는 위쪽으로 갈수록 y 값이 작다. 엄지를 제외하므로 반환값은 0~4이다.
    """
    count = 0
    for tip, joint in FINGER_PAIRS:
        if hand[tip].y < hand[joint].y:
            count += 1
    return count


def analyze(image_path):
    """image_path에 있는 손 사진을 판독하고 결과를 딕셔너리로 반환한다.

    모델 파일 내용을 읽어 MediaPipe에 전달하고, 사진에서 손을 최대 하나 찾는다.
    손이 있으면 펴진 손가락 수를 세어 0개는 바위, 2개는 가위, 4개는 보로 판단한다.
    result에는 판정 이름이 들어가며, 1개나 3개는 모름, 손이 없으면 판독 불가이다.
    detail에는 손가락 개수 또는 손을 찾지 못했다는 설명이 들어간다.
    """
    image = load_photo(image_path)
    options = vision.HandLandmarkerOptions(
        base_options=BaseOptions(model_asset_buffer=MODEL_PATH.read_bytes()),
        running_mode=vision.RunningMode.IMAGE,
        num_hands=1,
    )
    with vision.HandLandmarker.create_from_options(options) as detector:
        result = detector.detect(image)

    if not result.hand_landmarks:
        return {"result": "판독 불가", "detail": "사진에서 손을 찾지 못했습니다."}

    count = count_fingers(result.hand_landmarks[0])
    shape = SHAPES.get(count, "모름")
    return {"result": shape, "detail": f"펴진 손가락 {count}개 (엄지 제외)"}


def read_records():
    """events.csv에서 기록을 읽어 딕셔너리 목록으로 반환한다.

    각 줄의 세 값을 순서대로 time(시각), camera(카메라 이름표),
    value(판독 결과)에 담는다. 기록이 없으면 빈 목록을 반환한다.
    """
    rows = []
    with CSV_PATH.open(encoding="utf-8-sig", newline="") as csv_file:
        for fields in csv.reader(csv_file):
            row = {
                "time": fields[0],
                "camera": fields[1],
                "value": fields[2],
            }
            rows.append(row)
    return rows


def save_event(result):
    """판독 이름 result를 현재 시각, 카메라 이름표와 함께 events.csv에 저장한다.

    시각은 시:분:초 형식이며 카메라 이름표는 cam1이다.
    파일 끝에 한 줄을 추가하며 별도의 값을 반환하지 않는다.
    """
    with CSV_PATH.open("a", newline="", encoding="utf-8-sig") as csv_file:
        csv.writer(csv_file).writerow([time.strftime("%H:%M:%S"), "cam1", result])


if not CSV_PATH.exists():
    CSV_PATH.touch()

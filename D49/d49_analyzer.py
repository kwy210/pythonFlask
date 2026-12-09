import csv
from pathlib import Path

CSV_PATH = Path(__file__).with_name("events.csv")


def analyze():
    """지금은 정해 둔 값을 돌려준다. 나중에 내 모델의 판독 경과로 바꾼다"""
    return {"result": "보", "detail": "펴진 손가락 4개 (연습용 정해둔 값)"}

def read_records():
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


if not CSV_PATH.exists():
    CSV_PATH.write_text("",encoding="utf-8")

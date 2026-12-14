# d52_app.py
"""D51의 웹 화면을 연결하고 사진 업로드, 판독 결과, 기록 조회 요청을 처리한다."""
from pathlib import Path
from tempfile import TemporaryDirectory

from flask import Flask, jsonify, render_template, request

from d52_analyzer import InvalidPhoto, analyze, read_records, save_event

app = Flask(__name__)
app.json.ensure_ascii = False
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
UPLOAD_DIR = Path(__file__).with_name("uploads")
PHOTO_SUFFIXES = {".jpg", ".jpeg", ".png"}


@app.route("/")
def home():
    """홈 메뉴를 보여 주는 index.html을 반환한다."""
    return render_template("index.html", title="내 AI 판독 페이지")


@app.route("/about")
def about():
    """서비스를 소개하는 about.html을 반환한다."""
    return render_template("about.html", title="이 페이지는 무엇인가")


@app.route("/records")
def records():
    """CSV에서 읽은 판독 기록을 records.html에 전달해 보여 준다."""
    rows = read_records()
    return render_template("records.html", title="기록 보기", rows=rows)


@app.route("/upload")
def upload():
    """사진을 선택하고 제출할 수 있는 upload.html을 반환한다."""
    return render_template("upload.html", title="사진 올리기")

def analyze_upload():
    photo = request.files.get("image")
    if not photo or not photo.filename:
        raise InvalidPhoto("사진 파일을 선택해 주세요.")

    if Path(photo.filename).suffix.lower() not in PHOTO_SUFFIXES:
        raise InvalidPhoto("JPG 또는 PNG 사진을 골라 주세요.")

    UPLOAD_DIR.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=UPLOAD_DIR) as folder:
        image_path = Path(folder) / "photo"
        photo.save(image_path)
        return analyze(image_path)



@app.errorhandler(413)
def too_large(error):
    """요청 크기가 제한을 넘으면 안내 메시지와 HTTP 413 응답을 반환한다.

    error는 Flask가 전달하는 요청 크기 초과 오류이다.
    """
    message = "사진이 포함된 요청은 5 MiB 이하여야 합니다. 더 작은 사진을 골라 주세요."
    if request.endpoint == "api_analyze":
        return jsonify(error=message), 413
    return render_template("upload.html", title="사진 올리기", error=message), 413

@app.route("/result", methods=["GET", "POST"])
def result():
    """GET은 결과 페이지를 열고, POST는 제출한 사진을 판독해 결과를 보여 준다.

    POST에서는 파일 선택 여부와 확장자를 확인하고 사진을 임시 폴더에 저장한다.
    저장한 사진의 경로를 analyze()에 전달하고, 판독을 마치면 임시 폴더가 정리된다.
    사진 입력 오류가 발생하면 업로드 화면에 안내 메시지와 HTTP 400을 반환한다.
    판독 불가를 제외한 결과는 CSV에 기록하고, 판독 결과를 result.html에 전달한다.
    """
    if request.method == "GET":
        return render_template("result.html", title="판독 결과")
    try:
        data = analyze_upload()
    except InvalidPhoto as error:
        return render_template("upload.html", title="사진 올리기", error=str(error)), 400

    if data["result"] != "판독 불가":
        save_event(data["result"])

    return render_template("result.html", title="판독 결과", data=data)

@app.route("/api/records")
def api_records():
    records = []
    for row in read_records():
        records.append({
            "time": row["time"],
            "camera": row["camera"],
            "result": row["value"],
        })
    return jsonify(records)

@app.route("/api/analyze", methods=["POST"])
def api_analyze():
    try:
        data = analyze_upload()
    except InvalidPhoto as error:
        return jsonify(error=str(error)), 400
    return jsonify(data), 200

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5050)

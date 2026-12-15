# d52_app.py
"""D51의 웹 화면을 연결하고 사진 업로드, 판독 결과, 기록 조회 요청을 처리한다."""
from pathlib import Path
from tempfile import TemporaryDirectory

# D52에서는 파이썬 목록과 딕셔너리를 JSON 응답으로 만드는 jsonify()를 가져온다.
from flask import Flask, jsonify, render_template, request

from d52_analyzer import InvalidPhoto, analyze, read_records, save_event

app = Flask(__name__)
# 판독 결과의 한글을 JSON 응답에서 그대로 읽을 수 있게 한다.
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

# 현재 D51의 result()가 호출만 하던 사진 처리 함수를 D52에서 정의한다.
def analyze_upload():
    # 업로드 폼에서 name="image"로 보낸 파일을 가져온다.
    photo = request.files.get("image")
    if not photo or not photo.filename:
        raise InvalidPhoto("사진 파일을 선택해 주세요.")

    # 파일 이름의 확장자를 소문자로 바꿔 지원하는 사진 형식인지 확인한다.
    if Path(photo.filename).suffix.lower() not in PHOTO_SUFFIXES:
        raise InvalidPhoto("JPG 또는 PNG 사진을 골라 주세요.")

    # 요청마다 임시 폴더에 사진을 저장하고, with 블록을 벗어나면 임시 폴더를 정리한다.
    UPLOAD_DIR.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=UPLOAD_DIR) as folder:
        image_path = Path(folder) / "photo"
        photo.save(image_path)
        # 분석기에 사진 경로를 전달하고 result와 detail이 담긴 딕셔너리를 받는다.
        return analyze(image_path)



@app.errorhandler(413)
def too_large(error):
    """요청 크기가 제한을 넘으면 안내 메시지와 HTTP 413 응답을 반환한다.

    error는 Flask가 전달하는 요청 크기 초과 오류이다.
    """
    message = "사진이 포함된 요청은 5 MiB 이하여야 합니다. 더 작은 사진을 골라 주세요."
    # 같은 413 오류라도 JSON 판독 요청에는 JSON으로 안내한다.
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

# D52에서 추가된 GET 주소다. CSV 기록을 JSON 목록으로 보내 준다.
@app.route("/api/records")
def api_records():
    records = []
    # CSV를 읽은 결과에서 value를 골라 JSON의 result 항목에 담는다.
    for row in read_records():
        records.append({
            "time": row["time"],
            "camera": row["camera"],
            "result": row["value"],
        })
    # 목록 전체를 JSON 응답으로 바꿔 records.html의 fetch()에 전달한다.
    return jsonify(records)

# D52에서 추가된 POST 주소다. 업로드 폼의 JSON 응답 보기 버튼이 사용한다.
@app.route("/api/analyze", methods=["POST"])
# /result와 같은 analyze_upload()를 호출해 사진을 판독한다.
def api_analyze():
    try:
        data = analyze_upload()
    except InvalidPhoto as error:
        # 사진 입력 오류는 메시지를 JSON으로 담아 HTTP 400으로 보낸다.
        return jsonify(error=str(error)), 400
    # 판독 결과를 HTML 판독 경로의 CSV 기록 단계 없이 JSON으로 보낸다.
    return jsonify(data), 200


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5050)

"""D50 웹 주소를 연결하고 사진 판독 및 기록 화면을 보여 준다."""

from pathlib import Path

from flask import Flask, abort, render_template, request, send_file
from d50_analyzer import InvalidPhoto, analyze, read_records

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
SAMPLES_DIR = Path(__file__).resolve().with_name('samples')
PHOTO_EXTENSIONS = {'.jpg', '.jpeg', '.png'}


@app.route("/")
def home():
    """홈 메뉴를 담은 HTML을 반환한다."""
    return render_template("index.html", title="내 AI 판독 페이지")


@app.route("/about")
def about():
    """사진 판독 기능의 소개 화면을 반환한다."""
    return render_template("about.html", title="이 페이지는 무엇인가")


def get_sample_photos():
    """samples 폴더의 사진 이름과 실제 경로를 딕셔너리로 반환한다."""
    # 실제 samples 폴더의 사진만 선택 목록에 넣는다.
    photos = {}
    if SAMPLES_DIR.is_dir():
        for path in sorted(SAMPLES_DIR.iterdir()):
            if path.suffix.lower() in PHOTO_EXTENSIONS and path.is_file():
                resolved_path = path.resolve()
                if resolved_path.parent == SAMPLES_DIR.resolve():
                    photos[path.name] = resolved_path

    return photos


@app.route("/samples/<filename>")
def sample_photo(filename):
    """filename에 해당하는 샘플 사진을 브라우저에 보낸다.

    목록에 없는 이름이면 404(파일을 찾을 수 없음) 응답을 보낸다.
    """
    photo_path = get_sample_photos().get(filename)
    if photo_path is None:
        abort(404)
    return send_file(photo_path)


@app.route("/result", methods=["GET", "POST"])
def result():
    """GET은 샘플 선택 화면을 보여 주고, POST는 선택한 샘플의 판독 결과를 보여 준다."""
    photos = get_sample_photos()
    selected = request.form.get("photo", "")
    data = None
    analyzed_photo = None
    status = 200
    if request.method == "POST":
        photo_path = photos.get(selected)
        if photo_path is None:
            data = {"result": "사진을 선택해 주세요", "detail": "목록에 있는 사진을 골라 주세요."}
            status = 400
        else:
            try:
                with photo_path.open("rb") as photo:
                    data = analyze(photo)
                analyzed_photo = selected
            except FileNotFoundError:
                data = {"result": "사진을 찾을 수 없습니다", "detail": "목록에서 다시 선택해 주세요."}
                status = 400
            except InvalidPhoto as error:
                data = {"result": "판독할 수 없습니다", "detail": str(error)}
                status = 400
    return render_template(
        "result.html",
        title="가위바위보 판독",
        data=data,
        photo_names=photos,
        selected=selected,
        analyzed_photo=analyzed_photo,
    ), status


@app.route("/upload", methods=["GET", "POST"])
def upload():
    """GET은 업로드 화면을, POST는 파일 검사 후 판독 결과 화면을 반환한다.

    폼의 image 항목으로 받은 사진을 파일처럼 읽어 analyze()에 전달한다.
    사진 입력이 잘못되면 오류 메시지와 400 응답을 반환한다.
    """
    title = "사진 올리기"
    if request.method == "GET":
        return render_template("upload.html", title=title)

    photo = request.files.get("image")
    if not photo or not photo.filename:
        return render_template("upload.html", title=title, error="사진 파일을 선택해 주세요."), 400

    if Path(photo.filename).suffix.lower() not in PHOTO_EXTENSIONS:
        return render_template("upload.html", title=title, error="JPG 또는 PNG 사진을 골라 주세요."), 400

    try:
        data = analyze(photo.stream)
    except InvalidPhoto as error:
        return render_template("upload.html", title=title, error=str(error)), 400

    return render_template(
        "result.html",
        title="가위바위보 판독",
        data=data,
        photo_names=get_sample_photos(),
    )


@app.errorhandler(413)
def too_large(error):
    """업로드 요청이 크기 제한을 넘으면 폼에 안내를 표시하고 413을 반환한다."""
    message = "사진이 포함된 요청은 5 MiB 이하여야 합니다. 더 작은 사진을 골라 주세요."
    return render_template("upload.html", title="사진 올리기", error=message), 413


@app.route("/records")
def records():
    """CSV에서 읽은 기록 목록을 HTML 표에 전달한다."""
    rows = read_records()
    return render_template("records.html", title="기록 보기", rows=rows)


@app.route("/signup")
def signup():
    """회원가입 입력 화면을 반환한다."""
    return render_template("signup.html", title="회원가입")


if __name__ == "__main__":
    app.run(host="127.0.0.1", debug=True, port=5050)

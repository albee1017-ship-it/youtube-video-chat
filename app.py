# Python Flask Web
import os
import re
from flask import Flask, render_template, request, jsonify
from werkzeug.utils import secure_filename

from google import genai
from google.genai import errors, types
from configparser import ConfigParser
import time

# Config Parser
config = ConfigParser()
config.read("config.ini")

client = genai.Client(
    api_key=config["Gemini"]["API_KEY"],
)

UPLOAD_FOLDER = "static/data"
ALLOWED_EXTENSIONS = set(
    ["mp4", "mov", "avi", "webm", "wmv", "3gp", "flv", "mpg", "mpeg"]
)
UPLOAD_MODEL = "gemini-3.6-flash"
YOUTUBE_MODEL = "gemini-3.5-flash"
YOUTUBE_PATTERN = re.compile(
    r"^(?:https?://)?(?:www\.|m\.)?"
    r"(?:youtube\.com/(?:watch\?(?:[^#]*&)?v=|shorts/|live/|embed/)|youtu\.be/)"
    r"([A-Za-z0-9_-]{11})(?:[?&#/].*)?$"
)

# 目前正在討論的影片：chat 會記住對話紀錄；video_part 在第一次提問時隨訊息送出
chat = None
video_part = None


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def error_message(error):
    if isinstance(error, errors.APIError) and error.code in (429, 503):
        return "Gemini 目前忙碌或已達使用上限，請稍後再試。"
    return "Gemini 處理失敗，請稍後再試（YouTube 僅支援公開影片）。"


def new_chat(model):
    return client.chats.create(
        model=model,
        config=types.GenerateContentConfig(
            temperature=0.3,
            top_p=0.95,
            top_k=64,
            max_output_tokens=65536,
            system_instruction="請用繁體中文回答以下問題。回答請使用純文字，不要使用 Markdown 語法。",
            safety_settings=[
                types.SafetySetting(
                    category=category,
                    threshold=types.HarmBlockThreshold.BLOCK_NONE,
                )
                for category in (
                    types.HarmCategory.HARM_CATEGORY_HATE_SPEECH,
                    types.HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT,
                    types.HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT,
                    types.HarmCategory.HARM_CATEGORY_HARASSMENT,
                )
            ],
        ),
    )


app = Flask(__name__)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/submit", methods=["POST"])
def submit():
    print("Submit!")
    file = request.files.get("file1")
    if file is None or file.filename == "":
        print("No selected file")
        return render_template("index.html", prediction="請先選擇影片檔案。")
    if not allowed_file(file.filename):
        return render_template("index.html", prediction="不支援的檔案格式。")

    filename = secure_filename(file.filename)
    file.save(os.path.join(app.config["UPLOAD_FOLDER"], filename))
    print(filename)
    upload_to_gemini(filename)
    return render_template(
        "index.html",
        prediction="檔案已上傳成功! 並提供給Gemini處理完畢. 可以開始問問題囉!",
        filename=filename,
    )


@app.route("/analyze_youtube", methods=["POST"])
def analyze_youtube():
    match = YOUTUBE_PATTERN.match(request.form.get("url", "").strip())
    if not match:
        return jsonify(error="請輸入正確的 YouTube 網址。"), 400

    video_id = match.group(1)
    part = types.Part(
        file_data=types.FileData(
            file_uri=f"https://www.youtube.com/watch?v={video_id}"
        )
    )
    session = new_chat(YOUTUBE_MODEL)
    try:
        response = session.send_message([part, "請描述這段影片在講什麼？"])
    except Exception as e:
        print(e)
        return jsonify(error=error_message(e)), 502

    # 分析成功才切換討論對象
    global chat, video_part
    chat, video_part = session, None
    return jsonify(video_id=video_id, answer=response.text)


@app.route("/call_gemini", methods=["POST"])
def call_gemini():
    prompt = request.form.get("message", "").strip()
    print(prompt)
    global video_part
    if chat is None:
        return "請先分析 YouTube 影片或上傳影片檔案。", 400
    if not prompt:
        return "請輸入問題。", 400
    try:
        response = chat.send_message([video_part, prompt] if video_part else prompt)
    except Exception as e:
        print(e)
        return error_message(e), 502
    video_part = None  # 影片已在對話紀錄中，之後只需送文字
    return response.text or "（Gemini 沒有回覆內容）"


def upload_to_gemini(filename):
    print(f"Uploading file...")
    global chat, video_part
    video_cloud_file = client.files.upload(file=f"static/data/{filename}")
    print(f"Completed upload")
    while video_cloud_file.state.name == "PROCESSING":
        print(f"{video_cloud_file.state.name} Waiting for video to be processed.")
        time.sleep(1)
        video_cloud_file = client.files.get(name=video_cloud_file.name)
    if video_cloud_file.state.name == "FAILED":
        raise ValueError(video_cloud_file.state.name)
    print(f"Video processing complete: " + video_cloud_file.uri)
    chat = new_chat(UPLOAD_MODEL)
    video_part = video_cloud_file


if __name__ == "__main__":
    app.run()

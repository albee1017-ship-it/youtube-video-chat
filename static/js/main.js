$(function () {
    let video_file_name = $("#video_file_name").text();
    if (video_file_name != "") {
        $("#placeholder").addClass("hidden");
        $("#myVideo").removeClass("hidden").attr("src", "/static/data/" + video_file_name);
        setChatEnabled(true);
    }

    $("#youtube_form").submit(analyzeYouTube);
    $("#submit").click(chatWithData);
    $("#message").keydown(function (e) {
        // isComposing：中文輸入法選字時按 Enter 不送出
        if (e.key === "Enter" && !e.originalEvent.isComposing) {
            chatWithData();
        }
    });

    $('#myform').submit(function () {
        setStatus("影片上傳與處理中，請稍候...", true);
    });
});

function analyzeYouTube(e) {
    e.preventDefault();
    const url = $("#youtube_url").val().trim();
    const wasEnabled = !$("#message").prop("disabled");

    setStatus("Gemini 分析影片中，請稍候...", true);
    $("#analyze").prop("disabled", true);
    setChatEnabled(false);

    $.post("/analyze_youtube", { url: url })
        .done(function (data) {
            $("#placeholder").addClass("hidden");
            $("#myVideo").addClass("hidden").removeAttr("src").trigger("load");
            $("#youtube_player").removeClass("hidden")
                .attr("src", "https://www.youtube.com/embed/" + data.video_id);
            $("#dialog").empty();
            addMessage("ai", data.answer);
            $("#dialog").scrollTop(0);
            setStatus("分析完成，可以在右方討論影片內容囉！");
            setChatEnabled(true);
        })
        .fail(function (xhr) {
            setStatus(xhr.responseJSON?.error || "分析失敗，請稍後再試。");
            setChatEnabled(wasEnabled);
        })
        .always(function () {
            $("#analyze").prop("disabled", false);
        });
}

function chatWithData() {
    const message = $("#message").val().trim();
    if (message === "" || $("#submit").prop("disabled")) {
        return;
    }
    addMessage("user", message);
    $("#message").val("");
    setChatEnabled(false);
    $("#analyze").prop("disabled", true);
    const pending = addMessage("ai pending", "思考中...");

    $.post("/call_gemini", { message: message })
        .done(function (data) {
            pending.text(data);
        })
        .fail(function (xhr) {
            pending.text(xhr.responseText || "無法連線到伺服器。");
        })
        .always(function () {
            pending.removeClass("pending");
            setChatEnabled(true);
            $("#analyze").prop("disabled", false);
            $("#message").focus();
        });
}

// 一律用 .text() 寫入，避免訊息內容被當成 HTML 執行
function addMessage(type, text) {
    const bubble = $("<div>").addClass("msg " + type).text(text);
    $("#dialog").append(bubble);
    $("#dialog").scrollTop($("#dialog")[0].scrollHeight);
    return bubble;
}

function setChatEnabled(enabled) {
    $("#message, #submit").prop("disabled", !enabled);
}

function setStatus(text, loading) {
    $("#return_result").text(text).toggleClass("loading", !!loading);
}

from utils import download_video
from exAudio import *
from speech2text import *
import json
import time

# #region agent log
def _dbg(msg, data, hid="H1"):
    try:
        with open("debug-006772.log", "a", encoding="utf-8") as f:
            f.write(json.dumps({"sessionId":"006772","location":"main.py","message":msg,"data":data,"timestamp":int(time.time()*1000),"hypothesisId":hid}, ensure_ascii=False) + "\n")
    except Exception:
        pass
# #endregion

# Main文件是作者用来测试的，请运行window.py
if __name__ == "__main__":
    av = input("请输入BV号：")
    _dbg("main input", {"av": av, "av_len": len(av), "av_slice_2": av[2:] if len(av) >= 2 else "N/A"})
    filename = download_video(av[2:])
    _dbg("after download_video", {"filename": filename})
    foldername = process_audio_split(filename)


    load_whisper("medium")
    run_analysis(foldername, prompt="以下是普通话的句子。")
    output_path = f"outputs/{foldername}.txt"
    print("转换完成！", output_path)

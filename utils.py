import os
import re
import subprocess
import glob  # 新增导入
import json
import time

# #region agent log
def _dbg(msg, data, hid="H2"):
    try:
        with open("debug-006772.log", "a", encoding="utf-8") as f:
            f.write(json.dumps({"sessionId":"006772","location":"utils.py","message":msg,"data":data,"timestamp":int(time.time()*1000),"hypothesisId":hid}, ensure_ascii=False) + "\n")
    except Exception:
        pass
# #endregion

def ensure_folders_exist(output_dir):
    if not os.path.exists("bilibili_video"):
        os.makedirs("bilibili_video")
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
    if not os.path.exists("outputs"):
        os.makedirs("outputs")

def download_video(bv_number):
    """
    使用you-get下载B站视频。
    参数:
        bv_number: 字符串形式的BV号（不含"BV"前缀）或完整BV号
    返回:
        文件路径
    """
    _dbg("download_video entry", {"bv_number_in": bv_number})
    if not bv_number.startswith("BV"):
        bv_number = "BV" + bv_number
    video_url = f"https://www.bilibili.com/video/{bv_number}"
    output_dir = f"bilibili_video/{bv_number}" # 下载视频到 bilibili_video/{bv_number} 目录
    _dbg("download_video paths", {"output_dir": output_dir, "output_dir_exists": os.path.exists(output_dir)})
    ensure_folders_exist(output_dir)
    print(f"使用you-get下载视频: {video_url}")
    try:
        result = subprocess.run(
            ["you-get", "-l", "-o", output_dir, video_url],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace"
        )
        _dbg("you-get result", {"returncode": result.returncode, "stdout_len": len(result.stdout or ""), "stderr_len": len(result.stderr or "")})
        if result.returncode != 0:
            print("下载失败:", result.stderr)
        else:
            print(result.stdout)
            print(f"视频已成功下载到目录: {output_dir}")
            video_files = glob.glob(os.path.join(output_dir, "*.mp4"))
            _dbg("video_files in output_dir", {"output_dir": output_dir, "video_files": video_files, "listdir": os.listdir(output_dir) if os.path.exists(output_dir) else []})
            if video_files:
                # 删除xml文件
                xml_files = glob.glob(os.path.join(output_dir, "*.xml"))
                for xml_file in xml_files:
                    os.remove(xml_file)
            else:
                file_path = ""
    except Exception as e:
        print("发生错误:", str(e))
        _dbg("download_video exception", {"error": str(e)})
        file_path = ""
    _dbg("download_video return", {"return_value": bv_number})
    return bv_number

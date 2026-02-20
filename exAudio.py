from moviepy.editor import VideoFileClip
from pydub import AudioSegment
import os
import time
import subprocess
import json

def _get_ffmpeg_exe():
    """优先使用 imageio-ffmpeg 捆绑的 ffmpeg，否则使用系统 PATH"""
    try:
        from imageio_ffmpeg import get_ffmpeg_exe
        return get_ffmpeg_exe()
    except Exception:
        return "ffmpeg"

def _merge_video_segments(dir_path, files):
    """合并多个视频分片为单文件，用于 B 站 DASH 等分片格式。
    通过临时无特殊字符的文件名避免 ffmpeg concat 对方括号等字符的解析问题。"""
    import tempfile
    import shutil
    ffmpeg_exe = _get_ffmpeg_exe()
    tmp_dir = tempfile.mkdtemp(prefix="bili2text_concat_")
    try:
        tmp_files = []
        list_path = os.path.join(tmp_dir, "concat_list.txt")
        with open(list_path, "w", encoding="utf-8") as f:
            for i, fn in enumerate(files):
                src = os.path.join(dir_path, fn)
                tmp_name = f"seg_{i:03d}.mp4"
                tmp_path = os.path.join(tmp_dir, tmp_name)
                shutil.copy2(src, tmp_path)
                tmp_files.append(tmp_path)
                f.write(f"file '{tmp_path.replace(os.sep, '/')}'\n")
        out_path = os.path.join(dir_path, "_merged.mp4")
        r = subprocess.run(
            [ffmpeg_exe, "-y", "-f", "concat", "-safe", "0", "-i", list_path, "-c", "copy", out_path],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=tmp_dir,
        )
        if r.returncode != 0 or not os.path.exists(out_path):
            raise ValueError(f"合并视频分片失败: {r.stderr[:500] if r.stderr else r.returncode}")
        return out_path
    finally:
        try:
            shutil.rmtree(tmp_dir, ignore_errors=True)
        except OSError:
            pass

# 为 pydub 设置 ffmpeg 路径，避免依赖系统 PATH
_ffmpeg_path = _get_ffmpeg_exe()
if _ffmpeg_path != "ffmpeg":
    AudioSegment.converter = _ffmpeg_path

# #region agent log
def _dbg(msg, data, hid="H3"):
    try:
        with open("debug-006772.log", "a", encoding="utf-8") as f:
            f.write(json.dumps({"sessionId":"006772","location":"exAudio.py","message":msg,"data":data,"timestamp":int(time.time()*1000),"hypothesisId":hid}, ensure_ascii=False) + "\n")
    except Exception:
        pass
# #endregion

def check_video_integrity(file_path):
    """使用 FFmpeg 验证视频文件完整性"""
    ffmpeg_exe = _get_ffmpeg_exe()
    _dbg("check_video_integrity", {"ffmpeg_exe": ffmpeg_exe, "ffmpeg_exists": os.path.isfile(ffmpeg_exe) if ffmpeg_exe != "ffmpeg" else "N/A", "file_path": file_path})
    result = subprocess.run(
        [ffmpeg_exe, '-v', 'error', '-i', file_path, '-f', 'null', '-'],
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace"
    )
    if result.stderr:
        print(f"视频文件可能损坏: {file_path}")
        print(f"FFmpeg 错误信息: {result.stderr}")
        return False
    return True

def convert_flv_to_mp3(name, target_name=None, folder='bilibili_video'):
    # 先尝试直接拼接 .mp4
    input_path = f'{folder}/{name}.mp4'
    use_ffmpeg_direct = False  # 纯音频文件（如 [01] 分片）无视频流，需用 ffmpeg 直接提取
    _dbg("convert_flv_to_mp3 entry", {"name": name, "folder": folder, "input_path": input_path})
    input_exists = os.path.exists(input_path)
    _dbg("input_path check", {"input_path": input_path, "exists": input_exists})
    if not input_exists:
        # 如果不存在，尝试在文件夹下查找视频文件
        dir_path = f'{folder}/{name}'
        dir_exists = os.path.isdir(dir_path)
        _dbg("dir_path check", {"dir_path": dir_path, "is_dir": dir_exists})
        if dir_exists:
            files_in_dir = sorted([f for f in os.listdir(dir_path) if f.endswith(('.mp4', '.flv', '.mkv', '.avi'))])
            _dbg("files in dir", {"dir_path": dir_path, "files": files_in_dir})
            if not files_in_dir:
                raise FileNotFoundError(f"目录下未找到视频文件: {dir_path}")
            # B站 DASH：[00] 通常为画面，[01] 为纯音频分片，直接使用 [01] 提取音频（无视频流，不能用 VideoFileClip）
            audio_seg = next((f for f in files_in_dir if "[01]" in f), None)
            if audio_seg:
                input_path = os.path.join(dir_path, audio_seg)
                use_ffmpeg_direct = True  # 纯音频分片，用 ffmpeg 直接提取
                _dbg("use [01] audio segment", {"input_path": input_path})
            elif len(files_in_dir) == 1:
                input_path = os.path.join(dir_path, files_in_dir[0])
                _dbg("found single video", {"input_path": input_path})
            else:
                input_path = _merge_video_segments(dir_path, files_in_dir)
                _dbg("merged segments", {"input_path": input_path})
        else:
            _dbg("raising FileNotFoundError", {"input_path": input_path, "dir_path": dir_path})
            raise FileNotFoundError(f"视频文件不存在: {input_path}")
    if not check_video_integrity(input_path):
        raise ValueError(f"视频文件损坏: {input_path}")
    # 提取视频中的音频并保存为 MP3 到 audio/conv 目录
    os.makedirs("audio/conv", exist_ok=True)
    output_name = target_name if target_name else name
    output_mp3 = f"audio/conv/{output_name}.mp3"
    ffmpeg_exe = _get_ffmpeg_exe()
    if use_ffmpeg_direct:
        # [01] 纯音频分片无视频流，VideoFileClip 会 KeyError，直接用 ffmpeg 提取
        r = subprocess.run(
            [ffmpeg_exe, '-y', '-i', input_path, '-vn', '-acodec', 'libmp3lame', '-q:a', '2', output_mp3],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace"
        )
        if r.returncode != 0 or not os.path.exists(output_mp3):
            raise ValueError(f"无法从音频分片提取，ffmpeg 返回: {r.stderr[:500] if r.stderr else r.returncode}")
    else:
        clip = VideoFileClip(input_path)
        audio = clip.audio
        try:
            if audio is not None:
                audio.write_audiofile(output_mp3)
            else:
                # DASH/HEVC 等格式可能无内嵌音轨，用 ffmpeg 直接提取
                r = subprocess.run(
                    [ffmpeg_exe, '-y', '-i', input_path, '-vn', '-acodec', 'libmp3lame', '-q:a', '2', output_mp3],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace"
                )
                if r.returncode != 0 or not os.path.exists(output_mp3):
                    raise ValueError(f"无法从视频提取音频，ffmpeg 返回: {r.stderr[:500] if r.stderr else r.returncode}")
        finally:
            clip.close()

def split_mp3(filename, folder_name, slice_length=120000, target_folder="audio/slice"):
    """使用 ffmpeg 切分 MP3，避免 pydub 依赖 ffprobe（imageio_ffmpeg 仅含 ffmpeg）"""
    ffmpeg_exe = _get_ffmpeg_exe()
    target_dir = os.path.join(target_folder, folder_name)
    os.makedirs(target_dir, exist_ok=True)
    seg_dur_sec = slice_length / 1000.0  # 毫秒转秒
    out_pattern = os.path.join(target_dir, "%03d.mp3")
    r = subprocess.run(
        [ffmpeg_exe, "-y", "-i", filename, "-f", "segment", "-segment_time", str(seg_dur_sec),
         "-c", "copy", "-reset_timestamps", "1", out_pattern],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if r.returncode != 0:
        raise ValueError(f"切分 MP3 失败: {r.stderr[:500] if r.stderr else r.returncode}")
    seg_files = sorted([f for f in os.listdir(target_dir) if f.endswith(".mp3")],
                       key=lambda x: int(os.path.splitext(x)[0]))
    # 逆序重命名，避免 099->100 时与已存在的 100.mp3（ffmpeg 第101段）冲突
    for i in range(len(seg_files) - 1, -1, -1):
        fn = seg_files[i]
        src = os.path.join(target_dir, fn)
        dst = os.path.join(target_dir, f"{i + 1}.mp3")
        if src != dst:
            os.rename(src, dst)
        print(f"Slice {i + 1} saved: {dst}")

def process_audio_split(name):
    # 生成唯一文件夹名，并依次调用转换和分割函数
    _dbg("process_audio_split entry", {"name": name})
    folder_name = time.strftime('%Y%m%d%H%M%S')
    convert_flv_to_mp3(name, target_name=folder_name)
    conv_path = f"audio/conv/{folder_name}.mp3"
    if not os.path.exists(conv_path):
        raise FileNotFoundError(f"转换后的音频文件不存在: {conv_path}")
    split_mp3(conv_path, folder_name)
    return folder_name


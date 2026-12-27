"""Selected paired excerpts, times in simulation seconds for the 4x videos."""
from pathlib import Path
import subprocess
import imageio_ffmpeg
import cv2


def main():
    excerpts = [
        ("mresults/C-TR-01-s2.mp4",0,15),
        ("mresults/C-TR-02-s1.mp4",56,100),
        ("presults/place_can_basket-s100001.mp4",12,32),
        ("presults/place_can_basket-s100001.mp4",112,132),
        ("presults/place_object_basket-s100000.mp4",12,78),
        ("presults/place_object_basket-s100010.mp4",36,76),
    ]
    encoder = subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-y",
        "-f","rawvideo","-s","1280x676","-pix_fmt","bgr24","-r","20","-i","-",
        "-c:v","libx264","-threads","4","-pix_fmt","yuv420p","-crf","21","-preset","fast",
        "-movflags","+faststart","P0-4.mp4"], stdin=subprocess.PIPE)
    try:
        for path, start, end in excerpts:
            assert Path(path).exists()
            cap = cv2.VideoCapture(path)
            assert cap.get(cv2.CAP_PROP_FPS) == 20
            assert cap.get(cv2.CAP_PROP_FRAME_COUNT) >= 5*(end-1)
            cap.set(cv2.CAP_PROP_POS_FRAMES,5*start)
            for _ in range((end-start)*5):
                ok, frame = cap.read()
                if not ok:
                    break
                encoder.stdin.write(frame.tobytes())
            cap.release()
    finally:
        encoder.stdin.close()
        assert encoder.wait()==0


if __name__ == "__main__":
    main()

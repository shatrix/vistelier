# ffmpeg (headless)

Tested here: ffmpeg 8.0.1 (`ffmpeg -version`; this build rejects `--version`), with libx264,
AAC and MP3 encoders, Linux. Detected as tool `ffmpeg`. It is the fallback for the `video`
capability when FilmCraft is missing, and a checker for files any app produced.

Always pass `-hide_banner -loglevel error` for quiet output and `-y` to overwrite on purpose.

```sh
# a 2 s test clip: pattern video plus a tone, H.264 + AAC, plays everywhere
ffmpeg -hide_banner -loglevel error -f lavfi -i testsrc=duration=2:size=320x240:rate=25 \
  -f lavfi -i sine=duration=2 -c:v libx264 -pix_fmt yuv420p -c:a aac -shortest clip.mp4

# inspect streams: codec, size
ffprobe -v error -show_entries stream=codec_name,width,height -of csv=p=0 clip.mp4

# scale to 160 px wide (height stays even), drop audio
ffmpeg -hide_banner -loglevel error -y -i clip.mp4 -vf scale=160:-2 -an small.mp4

# one frame at 1 s as PNG
ffmpeg -hide_banner -loglevel error -y -ss 1 -i clip.mp4 -frames:v 1 frame.png

# audio only, MP3
ffmpeg -hide_banner -loglevel error -y -i clip.mp4 -vn -c:a libmp3lame audio.mp3
```

Notes
- Put `-ss` before `-i` for a fast seek to a frame.
- Use `-pix_fmt yuv420p` for H.264 files that must play in browsers and phones.
- Check the result: `ffprobe` shows the expected codec, size and duration.

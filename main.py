import os, subprocess, json, re, asyncio, sys, shutil
from pathlib import Path

def sh(cmd, cwd=None):
    print('$ ' + cmd, flush=True)
    r = subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True, text=True)
    if r.stdout:
        print(r.stdout[:5000], flush=True)
    if r.stderr:
        print(r.stderr[:5000], flush=True)
    if r.returncode != 0:
        raise SystemExit('FAILED: ' + cmd)
    return r

# 1. Tizim paketlarini o'rnatish
sh('sudo apt-get update && sudo DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends ffmpeg nodejs npm xvfb libgbm1 fonts-noto-core fonts-dejavu-core libnss3 libatk1.0-0 libatk-bridge2.0-0 libcups2 libdrm2 libxkbcommon0 libxcomposite1 libxdamage1 libxrandr2 libpango-1.0-0 libcairo2')

# 2. Python kutubxonalari
sh('python3 -m pip install --break-system-packages edge-tts pydub')

# 3. Papkalarni tozala (shell rm -rf o'rniga Python orqali - ishonchliroq)
for d in ['work', 'output']:
    if os.path.exists(d):
        shutil.rmtree(d)
    os.makedirs(d, exist_ok=True)

# 4. Arxivni topish va ochish
zip_path = Path('input/zack-d-films-style.zip')
if not zip_path.exists():
    zips = list(Path('input').glob('*.zip'))
    if zips:
        zip_path = zips[0]
        print('Asosiy nom topilmadi, foydalanilmoqda: ' + str(zip_path), flush=True)
    else:
        raise SystemExit('Xatolik: input papkasida .zip fayli topilmadi!')

sh('unzip -o ' + str(zip_path) + ' -d work')

KIT = Path('work/zack-d-films-style')
if not KIT.exists():
    candidates = [p for p in Path('work').iterdir() if p.is_dir()]
    if candidates:
        KIT = candidates[0]
    print('KIT papkasi tanlandi: ' + str(KIT), flush=True)

for f in ['kit/story.json', 'kit/examples/gallery.json', 'kit/render.mjs', 'kit/package.json']:
    p = KIT / f
    if p.exists():
        print('=== ' + f + ' ===')
        print(p.read_text(errors='ignore')[:4000])

idea = 'How Stitches Work'
script_text = ('Have you ever wondered how stitches actually work? '
 'When you get a cut, doctors use a needle and thread to sew your skin back together. '
 'The stitches hold the wound closed while your body repairs the tissue underneath. '
 'Some stitches dissolve on their own. Others must be removed by a doctor. '
 'Either way, they help you heal faster and leave a smaller scar. '
 'Your skin is amazing at fixing itself—one tiny stitch at a time.')

import edge_tts
async def tts():
    comm = edge_tts.Communicate(script_text, 'en-US-GuyNeural')
    await comm.save('work/voice.mp3')
    await comm.save_subtitles('work/captions.vtt')
asyncio.run(tts())

def vtt_to_srt(vtt_path, srt_path):
    lines = Path(vtt_path).read_text(errors='ignore').splitlines()
    out = []
    idx = 1
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if '-->' in line:
            times = line
            i += 1
            text = []
            while i < len(lines) and lines[i].strip() and '-->' not in lines[i]:
                text.append(lines[i].strip())
                i += 1
            out.append(str(idx))
            out.append(times)
            out.append(' '.join(text))
            out.append('')
            idx += 1
        else:
            i += 1
    Path(srt_path).write_text(chr(10).join(out))

vtt_to_srt('work/captions.vtt', 'work/captions.srt')

frames_dir = Path('work/frames')
frames_dir.mkdir(exist_ok=True)
render_ok = False
render_mjs = KIT / 'kit/render.mjs'
if render_mjs.exists():
    try:
        sh('npm install', cwd=str(KIT / 'kit'))
        sh('xvfb-run node ' + str(render_mjs) + ' --story kit/story.json --out ' + str(frames_dir) + ' --width 1080 --height 1920 --fps 30', cwd=str(KIT / 'kit'))
        if any(frames_dir.iterdir()):
            render_ok = True
    except SystemExit as e:
        print('Kit render failed: ' + str(e), flush=True)

if not render_ok:
    sh('ffmpeg -y -f lavfi -i color=c=blue:s=1080x1920:r=30 -t 25 work/frames/%04d.png')

sh("ffmpeg -y -framerate 30 -i work/frames/%04d.png -i work/voice.mp3 -vf 'scale=1080:1920,subtitles=work/captions.srt' -af loudnorm=I=-14:TP=-1.5:LRA=11 -c:v libx264 -preset medium -crf 20 -c:a aac -b:a 192k -ar 48000 -shortest -movflags +faststart output/output.mp4")

sh('ffprobe -v error -show_entries format=duration,size,bit_rate -show_entries stream=codec_name,codec_type,width,height,r_frame_rate -of default=noprint_wrappers=1 output/output.mp4')
if not Path('output/output.mp4').exists() or Path('output/output.mp4').stat().st_size == 0:
    raise SystemExit('Xatolik: output/output.mp4 mavjud emas yoki bo\'sh!')

print('DONE: output/output.mp4', flush=True)
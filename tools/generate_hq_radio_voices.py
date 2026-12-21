"""
เครื่องมือสร้างไฟล์เสียงวิทยุศูนย์บัญชาการด้วย Google AI Studio (Gemini 2.5 Flash Preview TTS)
พร้อมแต่งเอฟเฟกต์วิทยุ/วอ (Walkie-Talkie DSP) ผ่าน ffmpeg:
  - ย่านกลางคมชัดแบบวิทยุสื่อสาร (Bandpass 360 Hz - 2,850 Hz + Mid Presence 1,550 Hz)
  - คอมเพรสเซอร์เนื้อเสียงแน่นแบบไมค์วอ + เสียงซ่าวิทยุ (Static) เบาๆ คลอเฉพาะตอนพูด
  - เสียงกดคีย์วอเปิด-ปิดหัวท้าย (Squelch Click)

วิธีใช้งาน:
  1) สร้างจาก Google AI Studio API อัตโนมัติ (แนะนำ):
     - ใส่ GEMINI_API_KEY=... ในไฟล์ .env (หรือตั้งค่า Environment Variable)
     - รัน: python tools/generate_hq_radio_voices.py
  2) หรือนำไฟล์ที่เจนเองจากหน้าเว็บ Google AI Studio (Generate Speech) มาใส่ฟิลเตอร์วอ:
     - วางไฟล์ <clip_id>.wav (หรือ .mp3) ลงใน sounds/hq_radio_raw/
     - รัน: python tools/generate_hq_radio_voices.py --from-dir sounds/hq_radio_raw
"""
import argparse
import os
import subprocess
import sys
import tempfile
import time
import wave

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from core.hq_radio import HQ_RADIO_SCRIPTS, HQ_RADIO_SUBDIR

SOUNDS_DIR = os.path.join(BASE_DIR, "sounds")
OUT_DIR = os.path.join(SOUNDS_DIR, HQ_RADIO_SUBDIR)
RAW_DIR = os.path.join(SOUNDS_DIR, "hq_radio_raw")
RADIO_CLICK_SFX = os.path.join(SOUNDS_DIR, "radio.ogg")


def load_api_key(cli_key: str = "") -> str:
    if cli_key and cli_key.strip():
        return cli_key.strip()
    for env_name in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
        val = (os.environ.get(env_name) or "").strip()
        if val:
            return val
    # อ่านจากไฟล์ .env ในโฟลเดอร์โปรเจกต์
    env_path = os.path.join(BASE_DIR, ".env")
    if os.path.isfile(env_path):
        try:
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    s = line.strip()
                    if not s or s.startswith("#") or "=" not in s:
                        continue
                    k, v = s.split("=", 1)
                    k = k.strip()
                    v = v.strip().strip('"').strip("'")
                    if k in ("GEMINI_API_KEY", "GOOGLE_API_KEY") and v:
                        return v
        except Exception:
            pass
    return ""


def probe_duration_sec(audio_path: str) -> float:
    cmd = [
        "ffprobe", "-hide_banner", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        audio_path,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return max(0.3, float(res.stdout.strip() or "1.0"))


def apply_walkie_talkie_filter(input_audio: str, output_ogg: str):
    """
    แต่งเสียงพูดให้เหมือนวิทยุ/วอสมจริงผ่าน ffmpeg:
      - Bandpass ย่านกลาง (360Hz - 2,850Hz) + ดันย่านกลางพูดชัด (+4.5dB @ 1,550Hz)
      - คอมเพรสเซอร์ + ลิมิตเตอร์แบบไมค์วอสื่อสาร
      - ผสมเสียงซ่าคลื่นวิทยุเบาๆ (Bandpass static noise) คลอระหว่างพูด
      - ใส่เสียงคลิกเปิด-ปิดคีย์วอหัวท้ายอย่างเนียน (จาก sounds/radio.ogg หากมี)
    """
    os.makedirs(os.path.dirname(output_ogg), exist_ok=True)
    dur = probe_duration_sec(input_audio)

    with tempfile.TemporaryDirectory() as tmpdir:
        voice_radio_wav = os.path.join(tmpdir, "voice_radio.wav")
        # 1. กรองเสียงพูดเป็นย่านกลางวิทยุ + ผสมเสียงซ่าเบาๆ
        fg_voice = (
            "[0:a]aformat=channel_layouts=mono,aresample=44100,"
            "highpass=f=360:p=2,lowpass=f=2850:p=2,"
            "equalizer=f=1550:t=q:w=1.1:g=4.5,"
            "acompressor=threshold=-20dB:ratio=4.5:attack=4:release=55:makeup=5,"
            "alimiter=limit=0.88,"
            "apad=pad_dur=0.14[v];"
            f"anoisesrc=d={dur + 0.16:.2f}:c=pink:r=44100:a=0.022,"
            "highpass=f=700,lowpass=f=3200,"
            f"afade=t=in:st=0:d=0.05,afade=t=out:st={max(0.05, dur + 0.04):.2f}:d=0.10[st];"
            "[v][st]amix=inputs=2:duration=first:normalize=0,"
            "alimiter=limit=0.90[out]"
        )
        subprocess.run([
            "ffmpeg", "-y", "-hide_banner", "-v", "error",
            "-i", input_audio,
            "-filter_complex", fg_voice,
            "-map", "[out]",
            "-ac", "1", "-ar", "44100",
            voice_radio_wav,
        ], check=True)

        # 2. ต่อเสียงคลิกเปิดคีย์วอ (หัว) + เสียงพูดวิทยุ + เสียงคลิกปิดคีย์วอ (ท้าย) -> .ogg
        if os.path.isfile(RADIO_CLICK_SFX):
            fg_concat = (
                "[0:a]aformat=channel_layouts=mono,aresample=44100,"
                "atrim=start=0:duration=0.11,asetpts=PTS-STARTPTS,"
                "highpass=f=450,lowpass=f=3000,volume=0.55[c_in];"
                "[0:a]aformat=channel_layouts=mono,aresample=44100,"
                "atrim=start=0.03:duration=0.09,asetpts=PTS-STARTPTS,"
                "highpass=f=600,lowpass=f=2800,volume=0.42[c_out];"
                "[1:a]aformat=channel_layouts=mono,aresample=44100[mid];"
                "[c_in][mid][c_out]concat=n=3:v=0:a=1[final]"
            )
            subprocess.run([
                "ffmpeg", "-y", "-hide_banner", "-v", "error",
                "-i", RADIO_CLICK_SFX,
                "-i", voice_radio_wav,
                "-filter_complex", fg_concat,
                "-map", "[final]",
                "-c:a", "libvorbis", "-q:a", "5",
                output_ogg,
            ], check=True)
        else:
            subprocess.run([
                "ffmpeg", "-y", "-hide_banner", "-v", "error",
                "-i", voice_radio_wav,
                "-c:a", "libvorbis", "-q:a", "5",
                output_ogg,
            ], check=True)


def generate_via_gemini_tts(api_key: str, clip_id: str, meta: dict, raw_wav_path: str, model: str):
    """สร้างไฟล์เสียงพูดภาษาไทยธรรมชาติผ่าน Google AI Studio (Gemini 2.5 Flash Preview TTS)"""
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    prompt = f"{meta['style']}:\n{meta['text']}"

    response = client.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_modalities=["AUDIO"],
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(
                        voice_name=meta.get("voice", "Charon")
                    )
                )
            ),
        ),
    )

    audio_bytes = None
    mime_type = ""
    for cand in getattr(response, "candidates", []) or []:
        content = getattr(cand, "content", None)
        for part in getattr(content, "parts", []) or []:
            inline = getattr(part, "inline_data", None)
            if inline and getattr(inline, "data", None):
                audio_bytes = inline.data
                mime_type = str(getattr(inline, "mime_type", "") or "").lower()
                break
        if audio_bytes:
            break

    if not audio_bytes:
        raise RuntimeError(f"Gemini TTS did not return audio data for {clip_id}")

    os.makedirs(os.path.dirname(raw_wav_path), exist_ok=True)
    # Gemini TTS ส่งกลับเป็น PCM 16-bit signed little-endian 24kHz mono (audio/L16;rate=24000) หรือ WAV
    if audio_bytes[:4] == b"RIFF":
        with open(raw_wav_path, "wb") as f:
            f.write(audio_bytes)
    else:
        sample_rate = 24000
        if "rate=" in mime_type:
            try:
                sample_rate = int(mime_type.split("rate=")[1].split(";")[0].strip())
            except Exception:
                sample_rate = 24000
        with wave.open(raw_wav_path, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(audio_bytes)


def main():
    parser = argparse.ArgumentParser(description="Generate HQ Radio Voices via Google AI Studio + Walkie-Talkie DSP")
    parser.add_argument("--api-key", default="", help="Google AI Studio API Key (or set GEMINI_API_KEY in .env)")
    parser.add_argument("--model", default="gemini-2.5-flash-preview-tts", help="Gemini TTS model name")
    parser.add_argument("--from-dir", default="", help="Process pre-generated audio files from a folder instead of calling API")
    parser.add_argument("--force", action="store_true", help="Overwrite existing .ogg files")
    parser.add_argument("--only", default="", help="Comma-separated clip_ids to generate")
    args = parser.parse_args()

    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(RAW_DIR, exist_ok=True)

    target_ids = list(HQ_RADIO_SCRIPTS.keys())
    if args.only:
        wanted = [x.strip() for x in args.only.split(",") if x.strip()]
        target_ids = [cid for cid in wanted if cid in HQ_RADIO_SCRIPTS]

    if args.from_dir:
        src_dir = os.path.abspath(args.from_dir)
        done = 0
        for cid in target_ids:
            out_ogg = os.path.join(OUT_DIR, f"{cid}.ogg")
            if os.path.isfile(out_ogg) and not args.force:
                print(f"[SKIP] {cid}.ogg already exists")
                continue
            found = None
            for ext in (".wav", ".mp3", ".ogg", ".m4a", ".flac"):
                cand = os.path.join(src_dir, f"{cid}{ext}")
                if os.path.isfile(cand):
                    found = cand
                    break
            if not found:
                print(f"[MISS] No input file for {cid} in {src_dir}")
                continue
            print(f"[DSP ] Applying walkie-talkie filter -> {cid}.ogg ...")
            apply_walkie_talkie_filter(found, out_ogg)
            done += 1
        print(f"Done! Processed {done} walkie-talkie clips into {OUT_DIR}")
        return

    api_key = load_api_key(args.api_key)
    if not api_key:
        print("ERROR: ไม่พบ GEMINI_API_KEY สำหรับ Google AI Studio!")
        print("กรุณาใส่ GEMINI_API_KEY=your_key_here ในไฟล์ .env หรือรันพร้อม --api-key YOUR_KEY")
        sys.exit(1)

    total = len(target_ids)
    for idx, cid in enumerate(target_ids, 1):
        meta = HQ_RADIO_SCRIPTS[cid]
        out_ogg = os.path.join(OUT_DIR, f"{cid}.ogg")
        raw_wav = os.path.join(RAW_DIR, f"{cid}.wav")
        if os.path.isfile(out_ogg) and not args.force:
            print(f"[{idx}/{total}] SKIP {cid}.ogg (already exists)")
            continue

        print(f"[{idx}/{total}] Generating via Google AI Studio ({meta['voice']}): {cid} ...")
        last_err = None
        hit_daily_quota = False
        for attempt in range(1, 5):
            try:
                generate_via_gemini_tts(api_key, cid, meta, raw_wav, model=args.model)
                apply_walkie_talkie_filter(raw_wav, out_ogg)
                print(f"       -> OK: {out_ogg} ({os.path.getsize(out_ogg):,} bytes)")
                last_err = None
                break
            except Exception as e:
                last_err = e
                err_txt = str(e)
                if "PerDay" in err_txt or "requests per day" in err_txt.lower():
                    hit_daily_quota = True
                    print(f"       -> ติดโควตารายวัน (Daily Quota) ของ Google AI Studio สำหรับคีย์นี้ หยุดการทำงานเพื่อไม่ให้เสียเวลา")
                    break
                # ถ้าติดโควตารายนาที (3 RPM) ให้รอตามเวลา retryDelay ที่ API แจ้ง + 2 วินาที
                import re as _re
                m_sec = _re.search(r"retry in (\d+(?:\.\d+)?)s", err_txt, _re.IGNORECASE)
                wait_s = (float(m_sec.group(1)) + 2.5) if m_sec else (6.0 * attempt)
                wait_s = min(65.0, max(5.0, wait_s))
                print(f"       -> Attempt {attempt} rate-limited/failed; waiting {wait_s:.1f}s ...")
                time.sleep(wait_s)
        if hit_daily_quota:
            break
        if last_err:
            print(f"       -> FAILED {cid}: {last_err}")
        # เว้นจังหวะเล็กน้อยกัน Rate Limit ของ Google AI Studio Free Tier
        if idx < total:
            time.sleep(1.5)

    print(f"\nเสร็จสิ้น! ไฟล์เสียงวิทยุทั้งหมดอยู่ใน: {OUT_DIR}")


if __name__ == "__main__":
    main()

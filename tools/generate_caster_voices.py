"""
สร้างไฟล์เสียงพากย์สด Esports (Spectator Mode) 28 คลิปด้วย Google AI Studio (Gemini 2.5 Flash Preview TTS)
แต่งเนื้อเสียงสไตล์ไมค์สตูดิโอนักพากย์คมชัดผ่าน ffmpeg (ไม่มีเสียงซ่าวิทยุ) -> sounds/caster/*.ogg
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

from core.caster_voice import CASTER_SCRIPTS, CASTER_SUBDIR

SOUNDS_DIR = os.path.join(BASE_DIR, "sounds")
OUT_DIR = os.path.join(SOUNDS_DIR, CASTER_SUBDIR)


def load_api_key(cli_key: str = "") -> str:
    if cli_key and cli_key.strip():
        return cli_key.strip()
    for env_name in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
        val = (os.environ.get(env_name) or "").strip()
        if val:
            return val
    env_path = os.path.join(BASE_DIR, ".env")
    if os.path.isfile(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                s = line.strip()
                if not s or s.startswith("#") or "=" not in s:
                    continue
                k, v = s.split("=", 1)
                if k.strip() in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
                    v = v.strip().strip('"').strip("'")
                    if v:
                        return v
    return ""


def apply_broadcast_studio_filter(input_wav: str, output_ogg: str):
    """แต่งเสียงพากย์สไตล์ไมค์บรอดแคสต์ Esports คมชัด สดใส มีพลัง"""
    os.makedirs(os.path.dirname(output_ogg), exist_ok=True)
    af = (
        "aformat=channel_layouts=mono,aresample=44100,"
        "highpass=f=85,"
        "equalizer=f=3200:t=q:w=1.2:g=2.5,"
        "acompressor=threshold=-18dB:ratio=3.0:attack=5:release=60:makeup=3,"
        "alimiter=limit=0.92"
    )
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-v", "error",
        "-i", input_wav,
        "-af", af,
        "-c:a", "libvorbis", "-q:a", "5",
        output_ogg,
    ], check=True)


def generate_via_gemini_tts(api_key: str, clip_id: str, meta: dict, raw_wav_path: str, model: str):
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    # โมเดล gemini-3.8-* อ่าน contents ตรงๆ เป็นคำพูด (ถ้าใส่คำสั่งสไตล์ใน contents จะอ่านคำสั่งออกเสียงด้วย)
    if "3.8" in str(model):
        prompt = meta["text"]
    else:
        prompt = f"{meta['style']}:\n{meta['text']}"
    response = client.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(
            response_modalities=["AUDIO"],
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(
                        voice_name=meta.get("voice", "Puck")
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
        raise RuntimeError(f"No audio returned for {clip_id}")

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
    parser = argparse.ArgumentParser(description="Generate Esports Caster Voices via Google AI Studio TTS")
    parser.add_argument("--api-key", default="")
    parser.add_argument("--api-keys", default="", help="Comma-separated API keys for automatic rotation")
    parser.add_argument("--model", default="gemini-3.1-flash-tts-preview")
    parser.add_argument("--models", default="", help="Comma-separated TTS models for automatic rotation")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--only", default="")
    args = parser.parse_args()

    keys = [k.strip() for k in (args.api_keys or "").split(",") if k.strip()]
    if not keys:
        single = load_api_key(args.api_key)
        if single:
            keys = [single]
    if not keys:
        print("ERROR: GEMINI_API_KEY not found in .env or environment!")
        sys.exit(1)

    models = [m.strip() for m in (args.models or "").split(",") if m.strip()]
    if not models:
        models = [args.model]

    # Build rotation pool of (model, key) pairs
    pool = [(m, k) for m in models for k in keys]
    pool_idx = 0
    exhausted_pairs = set()

    os.makedirs(OUT_DIR, exist_ok=True)
    target_ids = list(CASTER_SCRIPTS.keys())
    if args.only:
        wanted = {x.strip() for x in args.only.split(",") if x.strip()}
        target_ids = [cid for cid in target_ids if cid in wanted]

    total = len(target_ids)
    ok_cnt = 0
    failed = []
    with tempfile.TemporaryDirectory() as tmpdir:
        for idx, cid in enumerate(target_ids, 1):
            out_ogg = os.path.join(OUT_DIR, f"{cid}.ogg")
            if os.path.isfile(out_ogg) and not args.force:
                print(f"[{idx}/{total}] SKIP {cid}.ogg")
                ok_cnt += 1
                continue
            meta = CASTER_SCRIPTS[cid]
            raw_wav = os.path.join(tmpdir, f"{cid}.wav")
            success = False
            tried_in_clip = 0
            max_tries = max(6, len(pool) * 2)
            while tried_in_clip < max_tries and len(exhausted_pairs) < len(pool):
                # Find next non-exhausted (model, key) pair
                found = False
                for _ in range(len(pool)):
                    cand = pool[pool_idx % len(pool)]
                    pool_idx += 1
                    if cand not in exhausted_pairs:
                        cur_model, cur_key = cand
                        found = True
                        break
                if not found:
                    break
                tried_in_clip += 1
                try:
                    print(f"[{idx}/{total}] TTS  {cid} ({meta.get('voice','Puck')} @ {cur_model}) ...", flush=True)
                    generate_via_gemini_tts(cur_key, cid, meta, raw_wav, cur_model)
                    apply_broadcast_studio_filter(raw_wav, out_ogg)
                    sz_kb = os.path.getsize(out_ogg) / 1024.0
                    print(f"[{idx}/{total}] DONE {cid}.ogg ({sz_kb:.1f} KB)", flush=True)
                    success = True
                    ok_cnt += 1
                    break
                except Exception as e:
                    msg = str(e)
                    print(f"[{idx}/{total}] ERR  {cid} ({cur_model}): {msg[:200]}", flush=True)
                    if "limit: 0" in msg or "PerDay" in msg or "generate_content_free_tier_requests" in msg:
                        print(f"    -> Marking ({cur_model}, ...{cur_key[-4:]}) daily-exhausted, rotating!", flush=True)
                        exhausted_pairs.add((cur_model, cur_key))
                    elif "429" in msg or "RESOURCE_EXHAUSTED" in msg or "quota" in msg.lower():
                        print("    -> RPM limit hit, sleeping 15s and rotating...", flush=True)
                        time.sleep(15)
                    elif "404" in msg or "NOT_FOUND" in msg or "not supported" in msg.lower():
                        print(f"    -> Model {cur_model} unavailable, skipping.", flush=True)
                        exhausted_pairs.add((cur_model, cur_key))
                    else:
                        time.sleep(3)
            if not success:
                failed.append(cid)
            else:
                time.sleep(1.0)

    print(f"\nSUMMARY: {ok_cnt}/{total} clips ready in {OUT_DIR}")
    if failed:
        print("FAILED:", failed)
        sys.exit(2)


if __name__ == "__main__":
    main()

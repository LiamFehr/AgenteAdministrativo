
import os
import sys
import argparse
import soundfile as sf
import torch
import librosa
from pathlib import Path

# --- FFmpeg Setup ---
try:
    from static_ffmpeg import run
    ffmpeg_path, _ = run.get_or_fetch_platform_executables_else_raise()
    os.environ["PATH"] += os.pathsep + os.path.dirname(ffmpeg_path)
    print(f"✅ FFmpeg initialized: {ffmpeg_path}")
except ImportError:
    print("⚠️ static-ffmpeg not found. Relying on system FFmpeg.")
except Exception as e:
    print(f"⚠️ FFmpeg setup warning: {e}")

# --- Chatterbox Setup ---
base_dir = os.path.dirname(os.path.abspath(__file__))
src_path = os.path.join(base_dir, "chatterbox_repo", "src")
if src_path not in sys.path:
    sys.path.append(src_path)

try:
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
except ImportError:
    print("❌ Could not import Chatterbox. Please check your installation.")
    sys.exit(1)

OUTPUT_DIR = Path("voices")

import subprocess

def convert_to_wav(input_path, output_path):
    """Converts audio to WAV using ffmpeg subprocess directly."""
    print(f"🔄 Converting {input_path} to WAV using direct ffmpeg...")
    
    # ffprobe/ffmpeg were detected at the start
    if 'ffmpeg_path' not in globals():
        # Fallback if static-ffmpeg failed, hope it's in path
        cmd_exe = "ffmpeg"
    else:
        cmd_exe = ffmpeg_path

    cmd = [
        cmd_exe,
        "-y", # Overwrite
        "-i", str(input_path),
        "-ar", "24000", # Sample rate
        "-ac", "1", # Mono
        str(output_path)
    ]
    
    print(f"   Command: {' '.join(cmd)}")
    
    try:
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            print(f"❌ FFmpeg failed: {result.stderr}")
            return False
        
        print(f"✅ Conversion successful: {output_path}")
        return True
    except Exception as e:
        print(f"❌ Subprocess error: {e}")
        return False

def generate_voice_profile(wav_path, intent_name):
    """Generates the .pt file for F5-TTS"""
    print(f"🧠 Generating voice profile for '{intent_name}'...")
    try:
        device = "cuda" if torch.cuda.is_available() else "cpu"
        tts = ChatterboxMultilingualTTS.from_pretrained(device=device)
        
        # prepare_conditionals returns None, it sets self.conds
        tts.prepare_conditionals(str(wav_path))
        conds = tts.conds
        
        output_pt = OUTPUT_DIR / f"{intent_name}.pt"
        conds.save(str(output_pt))
        print(f"🎉 Success! Voice profile saved to: {output_pt}")
        return True
    except Exception as e:
        print(f"❌ Profile generation failed: {e}")
        return False

def main():
    parser = argparse.ArgumentParser(description="Import a voice for F5-TTS Service")
    parser.add_argument("input_file", help="Path to the input audio file (mp3, m4a, flac, etc.)")
    parser.add_argument("--name", help="Name for the voice (default: filename without extension)", default=None)
    
    args = parser.parse_args()
    
    input_path = Path(args.input_file)
    if not input_path.exists():
        print(f"❌ Error: File not found: {input_path}")
        sys.exit(1)
        
    voice_name = args.name if args.name else input_path.stem
    voice_name = voice_name.lower().replace(" ", "_") # Normalize name
    
    OUTPUT_DIR.mkdir(exist_ok=True)
    
    # Temp file for conversion
    temp_wav = OUTPUT_DIR / f"temp_{voice_name}.wav"
    
    if convert_to_wav(input_path, temp_wav):
        generate_voice_profile(temp_wav, voice_name)
        
        # Cleanup temp file
        if temp_wav.exists():
            os.remove(temp_wav)
            print("🧹 Cleanup done.")
    else:
        print("❌ Import failed.")
        sys.exit(1)

if __name__ == "__main__":
    main()

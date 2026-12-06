#!/usr/bin/env python3
"""Transcreve um video com marcacao de tempo. Uso: transcrever.py VIDEO PASTA_SAIDA
Gera transcricao.txt (linhas [inicio-fim] texto, tempos em segundos) e palavras.json."""
import json, os, subprocess, sys
import numpy as np

os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
from faster_whisper import WhisperModel

video, saida = sys.argv[1], sys.argv[2]
os.makedirs(saida, exist_ok=True)
wav = os.path.join(saida, "audio.wav")
subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", video, "-vn", "-ac", "1",
                "-ar", "16000", "-c:a", "pcm_s16le", wav], check=True)
audio = np.fromfile(wav, dtype=np.int16, offset=44).astype(np.float32) / 32768.0
modelo = WhisperModel(os.environ.get("CORTES_MODELO", "small"), device="cpu",
                      compute_type="int8", cpu_threads=os.cpu_count() or 4)
# Filtro de voz suave: o padrao descartava fala com musica de fundo (uma VSL tocando) e vozes sobrepostas.
segs, _ = modelo.transcribe(audio, language="pt", word_timestamps=True, vad_filter=True, condition_on_previous_text=False,
                            vad_parameters=dict(threshold=0.25, min_silence_duration_ms=1500, speech_pad_ms=500))
palavras = []
with open(os.path.join(saida, "transcricao.txt"), "w", encoding="utf-8") as f:
    for s in segs:
        f.write(f"[{s.start:.1f}-{s.end:.1f}] {s.text.strip()}\n")
        f.flush()
        for w in s.words or []:
            palavras.append({"i": round(w.start, 2), "f": round(w.end, 2), "t": w.word.strip()})
with open(os.path.join(saida, "palavras.json"), "w", encoding="utf-8") as f:
    json.dump(palavras, f, ensure_ascii=False)
os.remove(wav)
print(f"ok: {len(palavras)} palavras")

#!/bin/sh
set -eu

out="benchmarks/data/audio_synthetic"
mkdir -p "$out"

generate() {
  id="$1"
  voice="$2"
  text="$3"
  say -v "$voice" -r 165 -o "$out/$id.aiff" "$text"
  ffmpeg -loglevel error -y -i "$out/$id.aiff" -ar 16000 -ac 1 "$out/${id}_clean.wav"
  ffmpeg -loglevel error -y -i "$out/${id}_clean.wav" \
    -f lavfi -i "anoisesrc=color=pink:amplitude=0.08:sample_rate=16000" \
    -filter_complex "[0:a][1:a]amix=inputs=2:duration=first:weights=1 0.22" \
    -ar 16000 -ac 1 "$out/${id}_noisy.wav"
  rm "$out/$id.aiff"
}

generate fr_code_97 Thomas "mon terminal affiche le code 97"
generate fr_code_51 Jacques "la transaction est refusée avec le code 51"
generate fr_wifi Thomas "mon T P E ne se connecte plus au wifi"
generate darija_code_97 Majed "التيبي ديالي كيعطيني الكود 97"
generate darija_code_51 Majed "العملية ترفضات و بان ليا الكود 51"
generate darija_wifi Majed "التيبي ديالي ما بقاش كيتاصل بالويفي"

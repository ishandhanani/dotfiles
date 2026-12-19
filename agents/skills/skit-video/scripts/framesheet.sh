#!/usr/bin/env bash
# Make timestamped contact sheets of a video so it can be reviewed without playing it.
#
#   framesheet.sh <video> [seconds between frames, default 1.5] [output prefix, default <video>-sheet]
#
# Writes <prefix>-01.jpg, <prefix>-02.jpg, ... with 20 frames each (5 across, 4 down).
# ffmpeg is taken from $FFMPEG, then ./node_modules/@ffmpeg-installer, then PATH.
set -euo pipefail
video="${1:?usage: framesheet.sh <video> [every_seconds] [output_prefix]}"
every="${2:-1.5}"
prefix="${3:-${video%.*}-sheet}"
ff="${FFMPEG:-}"
if [[ -z "$ff" ]]; then
    ff="$(ls node_modules/@ffmpeg-installer/*/ffmpeg 2>/dev/null | head -1 || true)"
    [[ -n "$ff" ]] || ff="ffmpeg"
fi
"$ff" -v error -y -i "$video" \
    -vf "fps=1/${every},scale=640:-2,drawtext=text='%{pts\:hms}':x=8:y=8:fontsize=26:fontcolor=white:box=1:boxcolor=black@0.7,tile=5x4" \
    -q:v 4 "${prefix}-%02d.jpg" 2> >(grep -v "Fontconfig warning" >&2)
ls "${prefix}"-*.jpg

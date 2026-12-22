#!/bin/sh
# Draws 60 s of an invented game and packages it as 2 s H.264/AAC MPEG-TS segments per rung.
set -eu
out=${1:-media}
graph="[1]split=5[h1][h2][h3][h4][h5];[2]split=5[a1][a2][a3][a4][a5];
[0]noise=alls=12:allf=t,drawbox=x=40:y=40:w=1200:h=640:color=white:t=6,drawbox=x=637:y=40:w=6:h=640:color=white:t=fill,
drawbox=x=40:y=220:w=180:h=280:color=white:t=6,drawbox=x=1060:y=220:w=180:h=280:color=white:t=6[f];
[f][h1]overlay=x='300+180*sin(t*0.7)':y='150+90*cos(t*1.1)'[v1];
[v1][h2]overlay=x='420+200*sin(t*0.9+1)':y='500+80*sin(t*0.8)'[v2];
[v2][h3]overlay=x='600+240*sin(t*0.5+2)':y='300+150*sin(t*1.3)'[v3];
[v3][h4]overlay=x='200+90*sin(t*1.2)':y='360+200*sin(t*0.6+1)'[v4];
[v4][h5]overlay=x='760+170*cos(t*0.8)':y='180+80*sin(t*1.4)'[v5];
[v5][a1]overlay=x='880+180*sin(t*0.6+3)':y='180+100*cos(t*0.9)'[v6];
[v6][a2]overlay=x='780+220*sin(t*1.0+2)':y='470+110*sin(t*0.7+2)'[v7];
[v7][a3]overlay=x='640+260*cos(t*0.6)':y='250+170*cos(t*1.2+1)'[v8];
[v8][a4]overlay=x='1080+80*sin(t*1.5)':y='340+140*sin(t*0.9)'[v9];
[v9][a5]overlay=x='500+190*cos(t*1.1+2)':y='420+100*cos(t*0.5)'[v10];
[v10][3]overlay=x='620+520*sin(t*0.8)':y='350+230*sin(t*1.7)',split=3[s1][s2][s3];
[s1]null[o720];[s2]scale=854:480[o480];[s3]scale=426:240[o240]"
encode() {
  echo "-map [o$1] -map 4:a -c:v libx264 -preset veryfast -profile:v main -pix_fmt yuv420p -b:v $2 -maxrate $2 -bufsize $2 -g 50 -keyint_min 50 -sc_threshold 0 -c:a aac -b:a 48k -t 60 -f segment -segment_time 2 -segment_format mpegts $out/${1}p/seg%03d.ts"
}
mkdir -p "$out/720p" "$out/480p" "$out/240p"
# shellcheck disable=SC2046
ffmpeg -v error -y \
  -f lavfi -i color=c=0x2f7d32:s=1280x720:r=25 -f lavfi -i color=c=0xf4b400:s=34x46:r=25 \
  -f lavfi -i color=c=0x1a4fa0:s=34x46:r=25 -f lavfi -i color=c=white:s=18x18:r=25 \
  -f lavfi -i "anoisesrc=color=brown:amplitude=0.08:sample_rate=44100" \
  -filter_complex "$graph" $(encode 720 1800k) $(encode 480 800k) $(encode 240 280k)

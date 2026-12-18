#!/usr/bin/env python3
"""리마스터(SCR) 실제 다프레임 GIF → 128×128 투명 스프라이트 시트 변환 도구.

출처(공개 위키, starcraft.fandom.com):
  Zergling     File:Zergling SCR Game1.gif      (141×144, 6프레임)
  Goliath      File:Goliath SCR Game1.gif       (226×232, 14프레임 — 0~9 걷기, 10~13 사격)
  DarkTemplar  File:DarkTemplar SCR GameAnim1.gif (256×268, 18프레임 — 6~11 걷기)
  Ultralisk    File:Ultralisk SCR Game1.gif     (542×564, 25프레임 — 0~14 걷기, 15~ 사망)

하는 일:
  1) GIF 프레임을 RGBA 로 읽어 알파(배경) 제거 상태 그대로 사용
  2) 걷기 구간만 골라 프레임 간 공통 바운딩박스로 잘라 128×128 셀에 배치
     (모든 프레임을 같은 배율·같은 접지선으로 맞춰 프레임 간 흔들림/점프 없이 재생)
  3) 기존 128×128 리마스터 고화질 스틸과 톤을 맞추도록 채도·대비·샤픈 보정
  4) static/sprites/{key}_anim.png 가로 스트립 시트로 저장 (프레임 = 128×128)

사용: python3 tools/scr_frames.py <gif디렉터리>   (기본: ../tmp/scr)
"""
import os
import sys
from PIL import Image, ImageEnhance, ImageFilter
import numpy as np

CELL = 128          # 셀 한 칸 = 128×128
TARGET = 124        # 아트가 차지하는 최대 변(px)
BASELINE = 124      # 아트 하단(발) y 좌표
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPR = os.path.join(ROOT, 'static', 'sprites')

# key: (gif 파일명, 사용할 프레임 인덱스, 재생 fps, 채도 배율, 대비 배율, 밝기 배율, 크림슨 틴트 여부)
JOBS = {
    'zergling':     ('Zergling_SCR_Game1.gif',       list(range(0, 6)),   12, 1.30, 1.06, 1.00, False),
    'goliath':      ('Goliath_SCR_Game1.gif',        list(range(0, 10)),  10, 1.45, 1.10, 1.04, False),
    'darktemplar':  ('DarkTemplar_SCR_GameAnim1.gif', list(range(6, 12)), 10, 1.20, 1.08, 1.02, False),
    'ultralisk':    ('Ultralisk_SCR_Game1.gif',      list(range(0, 15)),   7, 1.22, 1.08, 1.02, False),
}


def load_frames(path, idxs):
    im = Image.open(path)
    out = []
    for i in idxs:
        im.seek(i)
        out.append(im.convert('RGBA'))
    return out


def union_bbox(frames, thresh=8):
    x0 = y0 = 10 ** 9
    x1 = y1 = -1
    for fr in frames:
        a = np.array(fr)[..., 3]
        ys, xs = np.nonzero(a > thresh)
        if len(xs) == 0:
            continue
        x0 = min(x0, xs.min()); x1 = max(x1, xs.max())
        y0 = min(y0, ys.min()); y1 = max(y1, ys.max())
    return x0, y0, x1 + 1, y1 + 1


def tint_crimson(fr, k=0.45):
    """토라스크(크림슨 울트라리스크) — 원본 대비 45%만 붉게 물들여 디테일 유지"""
    a = np.array(fr).astype(np.float32)
    rgb = a[..., :3]
    # 채널 가중: 붉은색 강조 + 푸른색 감소
    r = np.clip(rgb[..., 0] * 1.18 + 16, 0, 255)
    g = np.clip(rgb[..., 1] * 0.74, 0, 255)
    b = np.clip(rgb[..., 2] * 0.64, 0, 255)
    a[..., 0] = rgb[..., 0] * (1 - k) + r * k
    a[..., 1] = rgb[..., 1] * (1 - k) + g * k
    a[..., 2] = rgb[..., 2] * (1 - k) + b * k
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), 'RGBA')


def process(key, gif_path, idxs, sat, con, bri, crimson=False):
    frames = load_frames(gif_path, idxs)
    bx0, by0, bx1, by1 = union_bbox(frames)
    bw, bh = bx1 - bx0, by1 - by0
    scale = TARGET / float(max(bw, bh))

    strip = Image.new('RGBA', (CELL * len(frames), CELL), (0, 0, 0, 0))
    for i, fr in enumerate(frames):
        # 배율 적용(부드러운 축소) → 픽셀 딱딱함 제거
        nw, nh = max(1, int(round(fr.width * scale))), max(1, int(round(fr.height * scale)))
        s = fr.resize((nw, nh), Image.LANCZOS)
        # 공통 바운딩박스 기준 배치: 가로 중앙, 세로 접지선 고정
        ox = int(round(-bx0 * scale + (CELL - bw * scale) / 2.0))
        oy = int(round(BASELINE - by1 * scale))
        cell = Image.new('RGBA', (CELL, CELL), (0, 0, 0, 0))
        cell.alpha_composite(s, (max(-40, ox), max(-40, oy)))
        # 톤 보정 (알파 유지)
        rgb = cell.convert('RGB')
        rgb = ImageEnhance.Color(rgb).enhance(sat)
        rgb = ImageEnhance.Contrast(rgb).enhance(con)
        rgb = ImageEnhance.Brightness(rgb).enhance(bri)
        rgb = rgb.filter(ImageFilter.UnsharpMask(radius=1.1, percent=55, threshold=2))
        cell = Image.merge('RGBA', (*rgb.split(), cell.split()[3]))
        if crimson:
            cell = tint_crimson(cell)
            cell.putalpha(Image.merge('RGBA', (*cell.split()[:3], cell.split()[3])).split()[3])
        strip.paste(cell, (i * CELL, 0), cell)
    return strip


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, '..', 'tmp', 'scr')
    jobs = dict(JOBS)
    # 토라스크 = 크림슨 울트라리스크 (같은 실제 리마스터 프레임을 붉게)
    g = JOBS['ultralisk']
    jobs['torrasque'] = (g[0], g[1], g[2], 1.30, 1.10, 1.06, True)

    for key, (gif, idxs, fps, sat, con, bri, crimson) in jobs.items():
        path = os.path.join(src, gif)
        if not os.path.exists(path):
            print('MISSING', path)
            continue
        strip = process(key, path, idxs, sat, con, bri, crimson)
        out = os.path.join(SPR, key + '_anim.png')
        strip.save(out, optimize=True)
        print('%-12s frames=%2d fps=%2d  %dx%d  %s  %dKB' % (
            key, len(idxs), fps, strip.width, strip.height, os.path.basename(out),
            os.path.getsize(out) // 1024))


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""업그레이드 건물 4동 — 스타크래프트 리마스터(SCR) 건물 이미지 → 512×512 투명 스프라이트.

출처(공개 위키, starcraft.fandom.com — SCR 인게임 건물 스틸):
  테란 아머리       File:Armory SCR Game1.png            (554×473)
  에볼루션 챔버     File:EvolutionChamber SCR Game1.png  (506×424)
  사이언스 퍼실리티 File:ScienceFacility SCR Game1.png   (565×449)
  프로토스 포지     File:Forge SCR Game1.png             (531×432)
  프로토스 파일런   File:Pylon SCR Game1.png             (175×214, 투명 PNG)

하는 일:
  1) u2net(onnxruntime)로 배경(지형)을 분리한 마스크(tmp/bld/mask_*.png)를 다듬는다
     (스무스스텝 임계 → 작은 조각 제거 → 구멍 메움 → 가장자리 페더)
  2) 에볼루션 챔버에는 원본 크립(점액) 질감을 잘라 유기적인 크립 바닥 패치를 깔아준다
  3) 프로토스 코어·파일런 = 포지(황금 구조물) + 파일런(시안 크리스탈) 합성 + 크리스탈 발광
  4) 512×512 캔버스에 접지선을 맞춰 저장: static/sprites/bld_{armory,evo,science,pylon}.png

사용: python3 tools/bld_sprites.py <원본/마스크 디렉터리>   (기본: ../tmp/bld)
"""
import os
import sys
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPR = os.path.join(ROOT, 'static', 'sprites')
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(ROOT), 'tmp', 'bld')
CELL = 512


# ----------------------------------------------------------------------------
# 마스크 정리 헬퍼
# ----------------------------------------------------------------------------
def smoothstep(x, a, b):
    t = np.clip((x - a) / (b - a + 1e-9), 0, 1)
    return t * t * (3 - 2 * t)


def clean_mask(mask, lo=0.30, hi=0.72, min_area=250, grow=0.0, feather=0.8):
    """u2net 마스크(0~1) → 깨끗한 알파(0~1).
    lo~hi 스무스스텝으로 반투명 헤이즈를 자르고, 작은 섬 제거·구멍 메움 후 살짝 깎고 페더."""
    import cv2
    alpha = smoothstep(mask, lo, hi)
    binm = (alpha > 0.5).astype(np.uint8)
    # 작은 연결 요소 제거
    n, lab, stats, _ = cv2.connectedComponentsWithStats(binm, connectivity=8)
    keep = np.zeros_like(binm)
    for i in range(1, n):
        if stats[i, cv2.CC_STAT_AREA] >= min_area:
            keep[lab == i] = 1
    # 작은 구멍 메움 (배경 연결 요소 중 작은 것)
    inv = (keep == 0).astype(np.uint8)
    n2, lab2, stats2, _ = cv2.connectedComponentsWithStats(inv, connectivity=4)
    for i in range(1, n2):
        if stats2[i, cv2.CC_STAT_AREA] < 180:
            keep[lab2 == i] = 1
    # 경계 1px 깎기(배경색 헤일로 제거) + 가우시안 페더
    k = 3 if grow <= 0 else int(grow) * 2 + 3
    ker = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    if grow <= 0:
        keep = cv2.erode(keep, ker, iterations=1)
    else:
        keep = cv2.dilate(keep, ker, iterations=int(grow))
    a = keep.astype(np.float32)
    if feather > 0:
        a = cv2.GaussianBlur(a, (0, 0), feather)
    # 원래 마스크의 부드러운 경계를 살짝 섞어 자연스럽게
    a = np.clip(a * 0.85 + alpha * keep * 0.15, 0, 1)
    return a


def cutout(name, lo=0.30, hi=0.72, min_area=250, feath=0.8):
    im = Image.open(os.path.join(SRC, f'{name}_SCR.png')).convert('RGBA')
    m = Image.open(os.path.join(SRC, f'mask_{name}.png')).convert('L')
    mk = np.asarray(m).astype(np.float32) / 255.0
    al = clean_mask(mk, lo, hi, min_area, 0, feath)
    a = np.asarray(im).astype(np.float32)
    a[..., 3] = al * 255.0
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), 'RGBA')


def trim(im, pad=6, thr=8):
    a = np.asarray(im)[..., 3]
    ys, xs = np.nonzero(a > thr)
    if len(xs) == 0:
        return im
    x0, x1 = max(0, xs.min() - pad), min(im.width, xs.max() + 1 + pad)
    y0, y1 = max(0, ys.min() - pad), min(im.height, ys.max() + 1 + pad)
    return im.crop((x0, y0, x1, y1))


def fit_canvas(im, cell=CELL, margin_x=14, top=14, bottom=22, sharpen=1.0, sat=1.0, con=1.0, bri=1.0):
    """건물을 cell×cell 캔버스에 '아래 중앙 접지' 기준으로 맞춘다."""
    im = trim(im)
    if sat != 1.0:
        im = ImageEnhance.Color(im).enhance(sat)
    if con != 1.0:
        im = ImageEnhance.Contrast(im).enhance(con)
    if bri != 1.0:
        im = ImageEnhance.Brightness(im).enhance(bri)
    if sharpen and sharpen != 1.0:
        im = im.filter(ImageFilter.UnsharpMask(radius=2.0, percent=int(60 * sharpen), threshold=2))
    maxw, maxh = cell - margin_x * 2, cell - top - bottom
    sc = min(maxw / im.width, maxh / im.height)
    nw, nh = max(1, int(round(im.width * sc))), max(1, int(round(im.height * sc)))
    im2 = im.resize((nw, nh), Image.LANCZOS)
    cv = Image.new('RGBA', (cell, cell), (0, 0, 0, 0))
    cv.alpha_composite(im2, ((cell - nw) // 2, cell - bottom - nh))
    return cv


def glow_layer(cell, cx, cy, rx, ry, col, peak=0.6):
    """타원형 부드러운 발광(글로우) 레이어."""
    yy, xx = np.mgrid[0:cell, 0:cell].astype(np.float32)
    d = np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2)
    a = np.clip(1 - d, 0, 1) ** 2.2 * peak
    out = np.zeros((cell, cell, 4), np.float32)
    out[..., 0], out[..., 1], out[..., 2] = col
    out[..., 3] = a * 255
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), 'RGBA')


# ----------------------------------------------------------------------------
# 1) 테란 아머리
# ----------------------------------------------------------------------------
def build_armory():
    im = cutout('Armory', lo=0.28, hi=0.70, min_area=300)
    return fit_canvas(im, margin_x=10, top=10, bottom=16, sharpen=1.0, sat=1.06, con=1.04, bri=1.02)


# ----------------------------------------------------------------------------
# 2) 에볼루션 챔버 — 크립 바닥 패치 포함
# ----------------------------------------------------------------------------
def build_evo():
    src = Image.open(os.path.join(SRC, 'EvoChamber_SCR.png')).convert('RGBA')
    m = np.asarray(Image.open(os.path.join(SRC, 'mask_EvoChamber.png')).convert('L')).astype(np.float32) / 255.0
    al = clean_mask(m, 0.28, 0.70, 300)
    a = np.asarray(src).astype(np.float32)
    a[..., 3] = al * 255.0
    bld = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), 'RGBA')
    bld = trim(bld, 4)
    # 건물을 512 캔버스의 가운데 위쪽에 배치할 크기로 스케일
    W = H = 512
    maxw, maxh = 430, 340
    sc = min(maxw / bld.width, maxh / bld.height)
    nw, nh = int(bld.width * sc), int(bld.height * sc)
    bld2 = bld.resize((nw, nh), Image.LANCZOS)
    bx = (W - nw) // 2 + 2
    by = 124
    # --- 크립 질감 타일: 원본 이미지의 건물 없는 배경 영역에서 채취 ---
    src_np = np.asarray(src).astype(np.float32)
    bgmask = (m < 0.05)
    # 상단 좌/우 모서리의 깨끗한 크립 패치를 이어 붙여 한 장의 크립 텍스처로 만든다
    tex = np.asarray(src.convert('RGB')).copy()
    patch = tex[0:150, 0:506]            # 위쪽 띠 (건물이 닿지 않는 크립)
    patch = np.concatenate([patch, patch[:, ::-1]], axis=1)   # 좌우 미러로 이음새 제거
    patch = np.concatenate([patch[::-1], patch], axis=0)
    tile = Image.fromarray(patch, 'RGB')
    # 캔버스 크기만큼 타일링
    creep = Image.new('RGB', (W, H))
    for y in range(0, H, tile.height):
        for x in range(0, W, tile.width):
            creep.paste(tile, (x, y))
    creep = creep.resize((W, H))
    # --- 유기적인 크립 블롭 마스크 (타원 여러 개 합성) ---
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cx, cy = W / 2 + 2, 124 + nh * 0.56
    blobs = [(cx, cy, 230, 162), (cx - 148, cy - 28, 102, 100), (cx + 146, cy - 24, 104, 98),
             (cx - 68, cy + 92, 142, 70), (cx + 80, cy + 90, 140, 68), (cx + 2, cy - 100, 126, 74)]
    field = np.zeros((H, W), np.float32)
    for (bx0, by0, rx, ry) in blobs:
        d = np.sqrt(((xx - bx0) / rx) ** 2 + ((yy - by0) / ry) ** 2)
        field = np.maximum(field, np.clip(1.25 - d, 0, 1))
    # 노이즈로 가장자리를 울퉁불퉁하게
    rng = np.random.default_rng(7)
    nz = np.asarray(Image.fromarray((rng.random((32, 32)) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)).astype(np.float32) / 255.0
    blob_a = smoothstep(field + (nz - 0.5) * 0.22, 0.18, 0.62)
    # 크립 테두리 어둡게(외곽선 느낌) + 살짝 보랏빛 강조
    edge = np.clip(blob_a * (1 - blob_a) * 4.0, 0, 1)
    cnp = np.asarray(creep).astype(np.float32)
    # 살짝 어둡고 보랏빛 도는 크립으로 보정
    cnp[..., 0] *= 0.84; cnp[..., 1] *= 0.74; cnp[..., 2] *= 1.02
    cnp *= (1 - 0.45 * edge[..., None])
    # 건물 아래 그림자 (크립 위에 부드럽게)
    sh_d = np.sqrt(((xx - cx) / (nw * 0.50)) ** 2 + ((yy - (by + nh * 0.86)) / (nh * 0.22)) ** 2)
    shadow = np.clip(1 - sh_d, 0, 1) ** 1.6 * 0.55
    cnp *= (1 - shadow[..., None])
    creep_rgba = np.zeros((H, W, 4), np.float32)
    creep_rgba[..., :3] = np.clip(cnp, 0, 255)
    creep_rgba[..., 3] = blob_a * 245.0
    out = Image.fromarray(creep_rgba.astype(np.uint8), 'RGBA')
    out.alpha_composite(bld2, (bx, by))
    return out


# ----------------------------------------------------------------------------
# 3) 사이언스 퍼실리티
# ----------------------------------------------------------------------------
def build_science():
    im = cutout('ScienceFacility', lo=0.50, hi=0.85, min_area=300)
    return fit_canvas(im, margin_x=10, top=12, bottom=16, sharpen=1.0, sat=1.06, con=1.04, bri=1.03)


# ----------------------------------------------------------------------------
# 4) 프로토스 코어·파일런 — 포지 + 파일런 크리스탈 합성
# ----------------------------------------------------------------------------
def build_pylon():
    W = H = 512
    forge = cutout('Forge', lo=0.30, hi=0.72, min_area=400)
    forge = trim(forge, 4)
    # 포지: 왼쪽~가운데 크게 (높이 ~ 372px)
    fh = 372
    fw = int(forge.width * fh / forge.height)
    forge2 = forge.resize((fw, fh), Image.LANCZOS)
    fx = 6
    fy = H - 22 - fh
    # 파일런: 오른쪽 앞쪽에 크리스탈 (높이 ~ 250px)
    pyl = Image.open(os.path.join(SRC, 'Pylon_SCR.png')).convert('RGBA')
    pa = np.asarray(pyl)
    ys, xs = np.nonzero(pa[..., 3] > 12)
    pyl = pyl.crop((max(0, xs.min() - 2), max(0, ys.min() - 2), min(pyl.width, xs.max() + 3), min(pyl.height, ys.max() + 3)))
    ph = 262
    pw = int(pyl.width * ph / pyl.height)
    pyl2 = pyl.resize((pw, ph), Image.LANCZOS).filter(ImageFilter.UnsharpMask(radius=1.4, percent=55, threshold=2))
    px = W - pw - 14
    py = H - 24 - ph
    out = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    # 파일런 크리스탈 발광(뒤) + 바닥 시안 링 글로우
    crystal_cx, crystal_cy = px + pw * 0.5, py + ph * 0.42
    out.alpha_composite(glow_layer(W, crystal_cx, crystal_cy, pw * 0.95, ph * 0.72, (90, 200, 255), 0.42))
    out.alpha_composite(glow_layer(W, px + pw * 0.5, py + ph * 0.93, pw * 0.66, 22, (120, 225, 255), 0.75))
    # 포지 뒤 은은한 그림자/글로우
    out.alpha_composite(forge2, (fx, fy))
    out.alpha_composite(pyl2, (px, py))
    # 크리스탈 앞쪽 하단 반짝임 (아주 옅게)
    out.alpha_composite(glow_layer(W, crystal_cx, crystal_cy + 30, pw * 0.30, ph * 0.28, (200, 245, 255), 0.20))
    return out


def main():
    jobs = {
        'bld_armory.png': build_armory,
        'bld_evo.png': build_evo,
        'bld_science.png': build_science,
        'bld_pylon.png': build_pylon,
    }
    for fn, f in jobs.items():
        im = f()
        p = os.path.join(SPR, fn)
        im.save(p, optimize=True)
        print(fn, im.size, os.path.getsize(p) // 1024, 'KB')


if __name__ == '__main__':
    main()

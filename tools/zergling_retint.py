"""저글링 애니메이션 시트(zergling_anim.png)의 크림/흰색 갑각을 원작 스타1 갈색·붉은 저글링 톤으로 리틴트.

원본 리마스터 SCR 프레임은 몸통 갑각이 크림/흰색이라, 옆의 스틸 스프라이트(zergling.png)의
갈색·붉은 톤과 나란히 두면 이질적이다. 여기서는

  · 채도가 낮고 밝은(크림/흰색) 픽셀만 골라 (S < 0.34, V > 0.34)
  · 픽셀의 명도(V)를 그대로 명암 구조로 쓰면서
  · 진한 적갈색(#3c0f0b) → 벽돌색(#8f2318) → 붉은 주황(#c4452a) → 하이라이트(#e0834f)
    그라데이션으로 색상(H)·채도(S)만 갈아 끼운다.

명암(하이라이트·그림자)은 유지되므로 6프레임 걷기 모션은 그대로 살아 있다.
사용: python3 tools/zergling_retint.py [입력] [출력]
"""
import colorsys
import os
import sys

from PIL import Image

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(BASE, "static/sprites/zergling_anim.png")
DST = sys.argv[2] if len(sys.argv) > 2 else SRC

# 진한 적갈색 → 벽돌색 → 붉은 주황 → 하이라이트 (원작 저글링 갑각 톤)
RAMP = [(0.00, (34, 10, 8)), (0.30, (96, 20, 14)), (0.58, (146, 36, 22)),
        (0.80, (192, 68, 34)), (1.00, (230, 128, 76))]


def ramp_color(t):
    t = max(0.0, min(1.0, t))
    for i in range(len(RAMP) - 1):
        a, ca = RAMP[i]
        b, cb = RAMP[i + 1]
        if t <= b or i == len(RAMP) - 2:
            k = (t - a) / ((b - a) or 1e-6)
            k = k * k * (3 - 2 * k)
            return tuple(round(ca[j] + (cb[j] - ca[j]) * k) for j in range(3))
    return RAMP[-1][1]


def smooth(a, b, v):
    t = (v - a) / ((b - a) or 1e-6)
    t = 0.0 if t < 0 else 1.0 if t > 1 else t
    return t * t * (3 - 2 * t)


def retint(im):
    im = im.convert("RGBA")
    px = im.load()
    W, H = im.size
    # 1) 크림/흰색 갑각 픽셀의 명도 분포 → 램프 위치 정규화
    vals = []
    for y in range(H):
        for x in range(W):
            r, g, b, a = px[x, y]
            if a < 40:
                continue
            h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
            if s < 0.36 and v > 0.30:
                vals.append(v)
    if not vals:
        return im
    vals.sort()
    lo = vals[int(len(vals) * 0.06)]
    hi = vals[int(len(vals) * 0.94)]
    if hi - lo < 0.12:
        lo, hi = max(0.05, lo - 0.1), min(1.0, hi + 0.1)
    # 2) 픽셀별 리틴트 — 갑각(무채색 밝음)일수록 강하게, 살짝 물든 경계는 부드럽게
    for y in range(H):
        for x in range(W):
            r, g, b, a = px[x, y]
            if a < 8:
                continue
            h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
            gray_w = smooth(0.40, 0.10, s) * smooth(0.24, 0.46, v)   # 크림/흰색일수록 1
            if gray_w <= 0.01:
                continue
            t = (v - lo) / ((hi - lo) or 1e-6)
            t = 0.05 + 0.95 * max(0.0, min(1.0, t))
            nr, ng, nb = ramp_color(t)
            # 명암 구조 보존: 램프 색의 밝기를 원본 V 에 맞춰 미세 보정
            k = 0.72 + 0.34 * v
            nr = min(255, round(nr * k))
            ng = min(255, round(ng * k))
            nb = min(255, round(nb * k))
            m = gray_w
            px[x, y] = (round(r + (nr - r) * m), round(g + (ng - g) * m),
                        round(b + (nb - b) * m), a)
    return im


def main():
    src = Image.open(SRC).convert("RGBA")
    out = retint(src)
    out.save(DST)
    print("retint OK —", SRC, "→", DST, out.size)


if __name__ == "__main__":
    main()

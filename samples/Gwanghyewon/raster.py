from local import *
import math
from detail import landdetail, parcels


# Rasterize metre-scale markings and land cover from centreline data.
def raster(res, step, x0, z0, near):
    a, b = np.meshgrid(
        np.arange(res, dtype="f") * step + x0, np.arange(res, dtype="f") * step + z0
    )
    x, y = src(a, b)
    data = cv2.remap(s2, x, y, cv2.INTER_LINEAR).astype("f")
    # Convert observed surface reflectance into summer ground albedo.
    r, g, bl = cv2.split(data)
    veget = np.clip((g - r) * 0.065, 0, 1)
    soil = np.dstack(
        [
            np.clip(r * 0.60 + 37, 42, 168),
            np.clip(g * 0.65 + 38, 59, 166),
            np.clip(bl * 0.62 + 32, 30, 151),
        ]
    )
    soil += np.dstack([veget * 7, veget * 6, veget * 0])
    img = soil.astype(np.uint8)
    del a, b, x, y, r, g, bl, soil, data, veget

    def pts(p):
        return np.int32(np.rint((np.array(p) - [x0, z0]) / step))

    def poly(p, c):
        cv2.fillPoly(img, [pts(p)], c, cv2.LINE_AA)

    def line(p, c, w=0.15, close=False):
        cv2.polylines(img, [pts(p)], close, c, max(1, round(w / step)), cv2.LINE_AA)

    def rect(x, z, w, d, c, t=0):
        poly(rectangle(x, z, w, d, t), c)

    if not near:
        parcels(img, x0, z0, step)
    for p, k in land:
        col = {
            "industrial": (143, 140, 131),
            "school": (139, 148, 100),
            "residential": (139, 135, 120),
            "farmland": (115, 142, 62),
            "parking": (107, 105, 102),
            "water": (57, 87, 81),
            "bus_station": (146, 137, 121),
            "park": (97, 126, 57),
            "pitch": (80, 130, 60),
        }.get(k)
        if col:
            poly(p, col)
    for p, w in waters:
        for c, wd in [
            ((97, 119, 65), w * 2.3),
            ((147, 139, 106), w * 1.35),
            ((61, 92, 86), w),
        ]:
            line(p, c, wd)
    for p, k, *_ in blocks:
        line(p, (138, 135, 124), 4, True)
        poly(p, (121, 120, 111))
    for p, w, cls, n, bridge in roads:
        if w < 4:
            line(p, (166, 156, 133), w)
            continue
        line(p, (165, 162, 152), w + 2.2)
        line(p, (105, 103, 99), w + 0.8)
    for p, w, cls, n, bridge in roads:
        if w >= 4:
            line(p, (78, 80, 82) if w > 7 else (102, 100, 94), w)
        if w > 7:
            line(p, (212, 172, 70), 0.13)
            for aa, bb in zip(p, p[1:]):
                ang = math.atan2(bb[1] - aa[1], bb[0] - aa[0])
                for s in [-1, 1]:
                    line(
                        [local(0, (w * 0.5 - 0.24) * s, ang, *pt) for pt in [aa, bb]],
                        (213, 209, 185),
                        0.14,
                    )
    # Shared campus layout in local coordinates
    poly(
        [
            (-121, -33),
            (13, -66),
            (58, 5),
            (41, 33),
            (56, 129),
            (-40, 139),
            (-48, 104),
            (-114, 109),
        ],
        (113, 133, 76),
    )
    poly([(-57, -41), (17, -62), (54, -1), (48, 19), (-51, 31)], (184, 173, 150))
    poly([(-106, -35), (-55, -43), (-46, 19), (-100, 22)], (163, 155, 133))
    rect(-196, 94, 154, 105, (188, 159, 111), 0.035)
    rect(-234, 78, 18, 89, (62, 124, 101))
    for z in (51, 89):
        line(rectangle(-234, z, 15, 32), (220, 217, 196), 0.14, True)
        line([(-241, z), (-227, z)], (222, 216, 187))
    rect(-101, 61, 31, 69, (161, 154, 141), -0.03)

    def sr(x, z, w, d, c):
        poly(schoolrect(x, z, w, d), c)

    def sl(p, c, w=0.14, loop=False):
        line([school(*pt) for pt in p], c, w, loop)

    def se(x, z, w, d, c, l=0.14):
        sl(
            [
                (x + w * math.cos(i * 0.05), z + d * math.sin(i * 0.05))
                for i in range(126)
            ],
            c,
            l,
            True,
        )

    def outline(x, z, w, d, c, l=0.14):
        sl(rectangle(x, z, w, d), c, l, True)

    red = (157, 58, 46)
    green = (41, 97, 58)
    white = (239, 228, 199)
    sr(0, 82, 85, 104, (107, 125, 77))
    sr(0, 81, 80, 98, red)
    sr(0, 81, 61.8, 77.5, green)
    for i in range(16):
        sr(0, 81 + (i - 7.5) * 4.8, 61, 4.8, [(47, 102, 59), (41, 93, 56)][i % 2])
    if near:
        outline(0, 81, 55, 71, white, 0.18)
        sl([(-27.5, 81), (27.5, 81)], white, 0.16)
        se(0, 81, 7, 7, white)
        for ss in [-1, 1]:
            end = 81 + 35.5 * ss
            for w, d in [(29, 11), (14, 4.8)]:
                outline(0, end - ss * d * 0.5, w, d, white, 0.18)
            sr(0, end - 8 * ss, 0.4, 0.4, white)
            sl(
                [
                    (6 * math.cos(i * 0.04), end - ss * (8 + 6 * math.sin(i * 0.04)))
                    for i in range(14, 66)
                ],
                white,
                0.15,
            )
            for xx in [-27.5, 27.5]:
                sl(
                    [
                        (
                            xx + math.copysign(-1, -xx) * math.cos(i * 0.07),
                            end - ss * math.sin(i * 0.07),
                        )
                        for i in range(22)
                    ],
                    white,
                )
        for k in range(9):
            w = 31.4 + 0.98 * k
            d = 39 + 0.98 * k
            r = 8 + 0.98 * k
            p = []
            for sx, sz, t in [
                (1, 1, 0),
                (-1, 1, math.pi * 0.5),
                (-1, -1, math.pi),
                (1, -1, 1.5 * math.pi),
            ]:
                for j in range(17):
                    p.append(
                        (
                            (w - r) * sx + r * math.cos(t + j * 0.098175),
                            81 + (d - r) * sz + r * math.sin(t + j * 0.098175),
                        )
                    )
            sl(p, (214, 176, 140), 0.11, True)
        for z in (54, 96, 103):
            sl([(31.5, z), (39.6, z)], white, 0.16)
    sr(0, 147, 79, 24, (59, 144, 131))
    sr(-3, 147, 29, 14, (49, 132, 120))
    sr(-39, 147, 16, 27, (149, 148, 142))
    for s in [-1, 1]:
        outline(-3 + 11.7 * s, 147, 5.4, 4.9, white)
        se(-3 + 9 * s, 147, 1.88, 1.88, white)
    outline(-3, 147, 29, 14, white)
    se(-3, 147, 2.5, 2.5, white)
    sl([(-3, 140), (-3, 154)], white)
    sr(0, 23, 87, 5, (168, 138, 116))
    sr(0, 18, 86, 7, (166, 158, 146))
    sr(0, -22, 100, 17, (162, 153, 134))
    for xx in (-33, -18, 20, 34):
        sr(xx, 12, 11, 3, (76, 103, 50))
    for xx in [-43, 45]:
        sr(xx, 87, 4.5, 118, (151, 126, 98))
    line([(-52, -51), (-52, 24), (-45, 103), (-38, 176)], (145, 137, 129), 5)
    for a, b in [
        ((24, -71), (64, 4)),
        ((-30, -110), (37, -124)),
        ((83, 19), (102, 88)),
        ((-107, -36), (-63, -44)),
    ]:
        t = math.atan2(b[1] - a[1], b[0] - a[0])
        l = math.dist(a, b)
        rect((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, l, 13, (102, 102, 102), t)
        for j in range(int(l / 2.75)):
            line([local(2.75 * j, z, t, *a) for z in [-6.5, -1]], (212, 210, 192), 0.1)
    for x, z, t in [
        (-57, -65, 0),
        (-6, -82, -0.21),
        (73, 128, -0.42),
        (83, 143, 1.15),
        (189, -107, 1.25),
    ]:
        for i in range(9):
            rect(
                x + (i - 4) * 0.86 * math.cos(t),
                z + (i - 4) * 0.86 * math.sin(t),
                0.48,
                3.8,
                (234, 228, 212),
                t,
            )
    if near:
        sr(0, 10, 94, 6, (178, 170, 161))
        sr(0, 16, 13, 8, (169, 151, 139))
        sr(13, 16, 9, 9, (179, 159, 142))
        sr(-3, 27, 14, 5, (168, 161, 149))
        for j in range(18):
            sr(0, 8 + j * 0.605, 84, 0.056, (125, 117, 111))
        for j in range(85):
            sr(-42 + j, 13, 0.056, 10, (119, 116, 112))
        sl([(47, 8), (45, -15), (40, -39), (26, -62)], (136, 70, 69), 4.5)
        sl([(44, 21), (44, 7), (49, 7), (59, 7)], (149, 146, 141), 6.5)
    # Finishing details
    if near:
        for i in range(11):
            z = 60 + i * 7
            sr(44, z, 0.11, 3.7, (229, 211, 171))
        for i in range(4):
            sr(0, 12 + 0.5 * i, 12.6, 0.12, (110, 110, 106))
        for xx in [-33, -20, 20, 33]:
            sr(xx, 13, 10, 2.7, (94, 104, 53))
        for x in [-45, 44]:
            sr(x, 78, 0.16, 102, (220, 202, 166))
        outline(0, 81, 55, 71, white, 0.17)
        for k in range(70):
            z = 45.3 + k
            sl(
                [(-27, z), (27, z)],
                (53, 105, 64) if (k // 5) % 2 == 1 else (45, 97, 58),
                0.06,
            )
        for x in [-123, -138]:
            for i in range(14):
                line([(x - 3, 63 + 2.8 * i), (x + 3, 63 + 2.8 * i)], white, 0.14)
        line([(-116, 48), (-122, 116)], white, 0.2)
    landdetail(img, x0, z0, step, near)
    out = R / ("campus.jpg" if near else "map.jpg")
    cv2.imwrite(str(out), img[:, :, ::-1], [cv2.IMWRITE_JPEG_QUALITY, 95])
    print(out, flush=True)


if __name__ == "__main__":
    raster(3328, 1.2, -1996.8, -1996.8, False)
    raster(3072, 0.125, -192, -140, True)

# Additional metre-scale land parcels, tree contact darkening and entrance plazas
from local import *

treeData = np.frombuffer(
    gzip.decompress((R / "trees.gz").read_bytes()), dtype="<f4"
).reshape(-1, 7)


def landdetail(img, x0, z0, step, near):
    N = img.shape[0]

    def coords(ps):
        return np.int32(np.rint((np.asarray(ps) - [x0, z0]) / step))

    occ = np.zeros(img.shape[:2], "B")
    shade = np.zeros_like(occ)
    for p, k, *_ in blocks:
        poly = coords(p)
        cv2.fillPoly(occ, [poly], 181)
        cv2.polylines(occ, [poly], True, 149, max(1, int(1.3 / step)))
    for x, z, w, d in [
        (0, 0, 83, 15),
        (-4, -32, 91, 12),
        (-86, 59, 24, 36),
        (-75, -15, 35, 12),
        (-187, 37, 95, 13),
        (-184, 1, 85, 14),
    ]:
        cv2.fillPoly(occ, [coords(schoolrect(x, z, w, d))], 210)
    for x, y, z, ht, wd, lum, mode in treeData:
        u, v = coords([[x, z]])[0]
        if -30 < u < N + 30 and -30 < v < N + 30:
            cv2.circle(
                shade, (int(u), int(v)), max(1, round(0.27 * wd / step)), 162, -1
            )
    for x, z in [(x, 26.5) for x in [-34, -26, -19, -13, 9, 16, 25, 36]] + [
        (x, 15) for x in [-39, -29, -21, -14, 24, 32]
    ]:
        u, v = coords([school(x, z)])[0]
        cv2.circle(shade, (int(u), int(v)), max(1, round(1.7 / step)), 230, -1)
    shadow = cv2.GaussianBlur(occ, (0, 0), 1.38 / step).astype("f") * 0.0019
    shadow += cv2.GaussianBlur(occ, (0, 0), 3.7 / step) * 0.001
    shadow += cv2.GaussianBlur(shade, (0, 0), 1.25 / step) * 0.00225
    r = np.random.default_rng(9992)
    noise = r.standard_normal((N, N), dtype="f") * 0.036
    for s, k in [(N // 3, 0.052), (N // 10, 0.06), (N // 47, 0.075), (N // 137, 0.042)]:
        noise += (
            cv2.resize(
                r.standard_normal((s, s), dtype="f"),
                (N, N),
                interpolation=cv2.INTER_CUBIC,
            )
            * k
        )
    for i in range(3):
        img[:, :, i] = np.clip(
            img[:, :, i].astype("f") * (1 + noise - shadow), 0, 255
        ).astype("B")


def parcels(img, x0, z0, step):
    rows, cols = img.shape[:2]

    def pixels(ps):
        return np.int32(np.rint((np.asarray(ps) - [x0, z0]) / step))

    Rng = random.Random(318)
    colors = [
        (100, 117, 57),
        (124, 135, 61),
        (81, 114, 58),
        (99, 119, 54),
        (113, 124, 83),
        (157, 139, 93),
        (78, 108, 57),
    ]
    for j in range(13000):
        x, z = Rng.uniform(-2000, 2000), Rng.uniform(-2000, 2000)
        w, d = Rng.choice([21, 32, 43, 57]), Rng.choice([23, 44, 82])
        if abs(x) < 300 and abs(z) < 300:
            continue
        r, g, b = sample(x, z)
        if g > 124 or r > 115 or r < 39 or g - r < 7:
            continue
        th = round(0.2 * math.sin(z / 140) + 0.33 * math.cos(x / 320), 1)
        c = Rng.choice(colors)
        cv2.fillPoly(img, [pixels(rectangle(x, z, w, d, th))], c)
        cv2.polylines(img, [pixels(rectangle(x, z, w, d, th))], True, (123, 131, 86), 1)
        for i in range(1, w // 4):
            cv2.line(
                img,
                *pixels([local(4 * i - w / 2, l, th, x, z) for l in [-d / 2, d / 2]]),
                tuple(int(q * 0.85) for q in c),
                1,
            )

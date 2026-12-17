from grades import *
from scipy.ndimage import gaussian_filter, maximum_filter1d


# Signed scene frame [-128 ..64, -4 ..28, -68 ..188] at two samples per metre.
# After a bake, trilinear lookup is independent of the screen resolution.
def bake():
    volume = np.zeros((512, 64, 384), "f")

    def block(x, y, z, w, h, d, weight):
        a, b, c = np.floor(
            (np.array((x, y, z)) - np.array((w, h, d)) * 0.5 + [128, 4, 68]) * 2
        ).astype(int)
        u, v, t = np.ceil(
            (np.array((x, y, z)) + np.array((w, h, d)) * 0.5 + [128, 4, 68]) * 2
        ).astype(int)
        region = volume[
            max(0, c) : max(0, t), max(0, b) : max(0, v), max(0, a) : max(0, u)
        ]
        np.maximum(region, weight, out=region)

    walls = np.fromfile("gen/school.hit", "<f4").reshape(-1, 7)
    for x, z, w, d, u, v, h in walls:
        if h > 0 and w + d > 4:
            base = 4.9 if x < -65 and z > 25 else 0.0
            if w > 5 and d < 3:
                base = h - 0.65
            block(x, (h + base) * 0.5, z, w * 2, h - base, d * 2, 0.9)
    for x, y, z, h, w, k, t in np.frombuffer(
        gzip.decompress(Path("gen/trees.gz").read_bytes()), "<f4"
    ).reshape(-1, 7):
        block(x, y + h * 0.6, z, w * 0.48, h * 0.52, w * 0.48, 0.45)
        block(x, y + h * 0.17, z, 0.4, h * 0.34, 0.4, 0.51)
    for x in [-38, -30, -23, -15, 4, 12, 19, 26, 33]:
        block(x, 4.98, 25, 3.7, 3.92, 4.51, 0.52)
        block(x, 1.98, 25, 0.32, 3.2, 0.32, 0.84)
    for x in [-0.98, 4.05, 9.1, 14.17]:
        block(x, 5.17, 10.1, 0.78, 8.18, 2.78, 1.0)
    block(6.63, 4.51, 11.73, 17.5, 0.46, 3.0, 0.82)
    block(6.63, 8.38, 10.24, 16.1, 0.51, 2.4, 0.84)
    block(-5, 0.68, 28, 12, 1.54, 3.61, 0.95)
    for x in [-44, 44]:
        block(x, 1.2, 83, 0.25, 2.0, 94, 0.25)
    for i in range(5):
        block(2.5, 1 + i * 3.53, 7.48, 78, 0.17, 0.52, 0.76)
        block(-15.1, 1 + i * 3.53, 8.49, 10, 0.17, 0.32, 0.74)
    for x in (-25, 23):
        block(x, 17.45, 0, 19, 0.66, 7, 0.68)
    topo = np.frombuffer(
        gzip.decompress(Path("gen/relief.gz").read_bytes()), "<i2"
    ).reshape(1025, 1025)
    h = topo[376:888, 256:640] * 0.01
    volume[np.arange(-4, 28, 0.5)[None, :, None] + 0.19 < h[:, None, :]] = 1.0
    ao = np.zeros_like(volume)
    for sigma, k in [(1.27, 0.53), (3.8, 0.48), (8.1, 0.39)]:
        ao += gaussian_filter(volume, (sigma, 0.80 * sigma, sigma), truncate=2.5) * k
    ao = np.clip(1.056 - ao, 0.25, 1.0)
    pack("ao.gz", (ao * 255).astype("B").tobytes())


if __name__ == "__main__":
    bake()

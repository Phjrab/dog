"""Make a transparent gouache cover from a chosen pose and up to five other views.

The pose supplies the silhouette, markings and eye placement. Every usable view
casts one vote for the coat palette, independently of image size. No face
templates, remote calls, generated poses or breed assumptions are involved.
"""
from PIL import Image, ImageChops, ImageFilter
import numpy as np

_SIZE = 900
_PAD = 26
_LUMA = np.array([.28, .62, .10], np.float32)


def _matte(image, raw):
    """Find one coherent foreground at low resolution. Keep the full-res soft edge."""
    if (not isinstance(image, Image.Image) or image.mode != 'RGB' or
            not isinstance(raw, Image.Image) or raw.mode != 'L' or raw.size != image.size or
            min(image.size) < 48 or max(image.size) > 1200):
        raise ValueError('48~1200픽셀 크기의 선명한 사진을 골라 주세요.')
    size = 112
    mask = np.asarray(raw.resize((size, size), Image.Resampling.BILINEAR))
    foreground = mask > 145
    area = foreground.sum()
    if area < foreground.size * .022 or np.count_nonzero(mask > 192) < area * .30:
        raise ValueError('강아지가 너무 작거나 흐려요. 가까이 찍은 사진을 골라 주세요.')
    if area > foreground.size * .94 or np.count_nonzero(mask < 64) < foreground.size * .04:
        raise ValueError('배경과 강아지를 구분하기 어려워요. 주변에 여백이 있는 사진을 골라 주세요.')

    # Connected components prevent isolated background flecks stretching the crop.
    todo = set(map(tuple, np.argwhere(foreground).tolist()))
    largest = []
    while todo:
        group = [todo.pop()]
        for y, x in group:
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    point = (y+dy, x+dx)
                    if point in todo:
                        todo.remove(point)
                        group.append(point)
        if len(group) > len(largest):
            largest = group
    if len(largest) < area * .68:
        raise ValueError('주인공을 고르기 어려워요. 강아지 한 마리만 나온 사진을 골라 주세요.')
    support = np.zeros(mask.shape, np.uint8)
    ys, xs = zip(*largest)
    support[ys, xs] = 255
    keep = Image.fromarray(support).filter(ImageFilter.MaxFilter(7))
    # Preserve tags and tiny markings that the saliency net can mistake for holes.
    interior = keep.filter(ImageFilter.MinFilter(7)).filter(ImageFilter.MinFilter(5))
    interior = interior.resize(raw.size, Image.Resampling.BILINEAR)
    keep = keep.resize(raw.size, Image.Resampling.BILINEAR)
    alpha = np.clip((np.arange(256)-102)/141, 0, 1)
    smooth = (255*alpha**2*(3-2*alpha)).round().astype(np.uint8)
    matte = ImageChops.multiply(keep, raw.point(smooth.tolist()))
    return ImageChops.lighter(matte, interior)


def _sample(image, matte):
    """Sample interior colors in equal numbers, preserving small minority patches."""
    shape = (104, 104)
    colors = np.asarray(image.resize(shape, Image.Resampling.BOX))
    inside = np.asarray(matte.resize(shape, Image.Resampling.BOX)) > 216
    pixels = colors[inside].astype(np.float32)
    if len(pixels) < 80:
        raise ValueError('강아지 윤곽을 찾지 못했어요. 다른 사진으로 시도해 주세요.')
    idx = np.argsort(pixels @ _LUMA)
    return pixels[idx[np.linspace(0, len(idx)-1, 1536, dtype=int)]]


def _palette(samples):
    """A compact color key with at most four actual coat tones."""
    pixels = np.concatenate(samples)
    # Give chroma some weight alongside value, including small tan markings.
    luminance = (pixels @ _LUMA)[:, None]
    coord = luminance + 4.1*(pixels-luminance)
    centers = np.stack([np.median(coord, axis=0)])
    for count in range(1, 5):
        for _ in range(6):
            distances = np.stack([np.square(coord-c).sum(1) for c in centers])
            labels = distances.argmin(0)
            weights = np.bincount(labels, minlength=len(centers))
            centers = np.stack([coord[labels == j].mean(0) if w else centers[j]
                                for j, w in enumerate(weights)])
        errors = distances.min(0)
        if count == 4 or np.percentile(errors, 99) < 32**2:
            break
        centers = np.vstack((centers, coord[np.argmax(errors)]))
    colors = []
    for j in weights.argsort()[::-1]:
        if weights[j] < .006*len(pixels):
            continue
        rgb = pixels[labels == j].mean(0)
        if all(np.linalg.norm(c-rgb) > 19 for c in colors):
            colors.append(rgb)
    return ['#%02x%02x%02x' % tuple(c.round().astype(int)) for c in colors]


def _color_curve(samples, base):
    """Transfer shadow, midtone and highlight tints, never another view's geometry."""
    swatches = np.stack(samples).reshape(len(samples), 8, -1, 3).mean(axis=2)
    primary = swatches[base]
    diff = swatches-primary
    # Bound the effect of color casts and mismatched background spill in any view.
    avg = .7*np.clip(diff, -48, 48).mean(0) + .3*np.clip(np.median(diff, axis=0), -48, 48)
    centers = primary @ _LUMA
    xs, indices = np.unique(centers, return_inverse=True)
    offsets = np.stack([avg[indices.reshape(-1) == j].mean(0) for j in range(len(xs))])
    lum = np.arange(256)
    protect = np.clip(np.minimum(lum, 255-lum)/40, .10, 1)
    return np.stack([.45*protect*np.interp(lum, xs, offsets[:, j])
                     for j in range(3)], axis=1).astype(np.float32)


def _noise(rng, shape, period):
    h, w = shape
    field = rng.standard_normal((max(2, h//period), max(2, w//period)), dtype=np.float32)
    if period == 1:
        return field
    return np.asarray(Image.fromarray(field).resize((w, h), Image.Resampling.BICUBIC))


def _blur(layer, radius):
    return np.asarray(layer.filter(ImageFilter.GaussianBlur(radius)), np.float32)


def _brush(light, rng):
    """Lay dry pencil hatching along coat contours and broader wet washes underneath."""
    shape = (light.height, light.width)
    source = np.asarray(light, np.float32)
    small = _blur(light, 1)
    broad = _blur(light, 5)
    gy, gx = np.gradient(_blur(light, 2.5))
    angle = np.arctan2(-gx, gy)
    flat = (gx*gx+gy*gy) < 1
    flow = _noise(rng, shape, 43)
    angle[flat] = (.95+.47*flow[flat])
    tx, ty = np.cos(angle), np.sin(angle)
    # Sample a single grain field along each stroke, keeping the paper stationary.
    y, x = np.ogrid[:light.height, :light.width]
    grain = _noise(rng, shape, 1)
    hatch = grain.copy()
    for step in (-6, -4, -2, -1, 1, 2, 4, 6):
        sy = np.clip(y+step*ty, 0, light.height-1).round().astype(np.int32)
        sx = np.clip(x+step*tx, 0, light.width-1).round().astype(np.int32)
        hatch += grain[sy, sx]
    hatch *= .33
    # Keep the pupils, highlights and nose crisp. Deposit more ink on dark edges.
    edge = small-broad
    crisp = np.clip(np.abs(edge)/14, .06, 1)
    ink = np.clip(edge*.55, -38, 4) + np.clip((source-small)*.4, -17, 15)
    watercolor = 5*flow + 4.4*_noise(rng, shape, 13) + 2.5*_noise(rng, shape, 4)
    wash = broad+edge*crisp+watercolor
    pigment = 5.1*np.sin(wash*.21) + 5.4*hatch + 2.1*grain
    return crisp, ink+pigment+watercolor


def _paint(image, matte, curve):
    box = matte.point(lambda v: 255 if v >= 16 else 0).getbbox()
    width, height = box[2]-box[0], box[3]-box[1]
    scale = (_SIZE-2*_PAD)/max(width, height)
    size = (max(2, round(width*scale)), max(2, round(height*scale)))
    crop = image.crop(box)
    crop.putalpha(matte.crop(box))
    cut = crop.resize(size, Image.Resampling.LANCZOS)
    alpha = cut.getchannel('A')
    # Extend the nearest interior pigments to avoid black fringes in the brush blur.
    color = cut.convert('RGB')
    premult = cut.convert('RGBa')
    weight = np.clip(_blur(alpha, 6), 1, None)
    planes = []
    for k, layer in enumerate(color.split()):
        bleed = (_blur(premult.getchannel(k), 6)*255/weight).clip(0, 255)
        channel = Image.composite(layer, Image.fromarray(bleed.astype(np.uint8)), alpha)
        planes.append(channel)
    color = Image.merge('RGB', planes)
    light = color.convert('L')
    rng = np.random.default_rng(2708)
    sharp, grain = _brush(light, rng)
    level = np.asarray(light)
    # Warm reflected paper beneath shellac ink.
    lightness = level.astype(np.float32)
    reflected = .42*np.sin(lightness*(np.pi/255))
    result = []
    for k, layer in enumerate(planes):
        under = _blur(layer, 3)
        strokes = under + sharp*(_blur(layer, .65)-under)
        strokes += reflected*(strokes-lightness) + curve[level, k] + grain
        strokes = strokes*(1., .977, .943)[k] + (14, 11, 14)[k]
        result.append(Image.fromarray(strokes.clip(0, 255).astype(np.uint8)))
    # Break up the contour slightly so it follows the paper texture.
    y, x = np.ogrid[:size[1], :size[0]]
    shape = (size[1], size[0])

    def offset():
        return .82*_noise(rng, shape, 5) + .36*_noise(rng, shape, 1)

    sy = np.clip(y+offset(), 0, size[1]-1).round().astype(np.int32)
    sx = np.clip(x+offset(), 0, size[0]-1).round().astype(np.int32)
    pixels = np.asarray(Image.merge('RGBA', result+[alpha]))[sy, sx]
    # Zero hidden RGB too, including interpolation residue in transparent margins.
    pixels[pixels[:, :, 3] < 9] = 0
    canvas = Image.new('RGBA', (_SIZE, _SIZE))
    canvas.paste(Image.fromarray(pixels), ((_SIZE-size[0])//2, _SIZE-_PAD-size[1]))
    return canvas


def render(images, masks, pose=0):
    """Return (RGBA image, JSON metadata). All indices are zero-based."""
    if (not 1 <= len(images) <= 6 or len(masks) != len(images) or
            type(pose) is not int or not 0 <= pose < len(images)):
        raise ValueError('사진 1~6장과 기준 사진 한 장을 골라 주세요.')
    samples, used, skipped = [], [], []
    for i, (image, mask) in enumerate(zip(images, masks)):
        try:
            matte = _matte(image, mask)
            samples.append(_sample(image, matte))
        except ValueError as error:
            if i == pose:
                raise ValueError('기준 사진을 확인해 주세요. '+str(error)) from error
            skipped.append(i)
            continue
        used.append(i)
        if i == pose:
            silhouette = matte
    curve = _color_curve(samples, used.index(pose))
    illustration = _paint(images[pose], silhouette, curve)
    return illustration, dict(colors=_palette(samples), used=used, skipped=skipped, pose=pose)

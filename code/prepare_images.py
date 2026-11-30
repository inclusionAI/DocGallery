"""Prepare the images of one page: resize to the recommended size and, if the page exceeds the
single-image limits of an API, split it into a grid of overlapping tiles preceded by an overview.

The limits (--max-edge, --max-area, --max-images) are those of the API in use; the example values in
README.md are not universal. Every written file is decoded again and checked pixel by pixel.
"""
import argparse
import hashlib
import json
import math
from io import BytesIO
from pathlib import Path

from PIL import Image

PACKAGE = Path(__file__).resolve().parents[1]


def axis_spans(length, count, overlap, max_edge):
    if count == 1:
        return [(0, length)]
    left_margin = overlap // 2
    right_margin = overlap - left_margin
    capacities = [max_edge - right_margin] + [max_edge - overlap] * (count - 2) + [max_edge - left_margin]
    total = sum(capacities)
    if length > total:
        return []
    boundaries = [0]
    cumulative = 0
    for capacity in capacities:
        cumulative += capacity
        boundaries.append(length * cumulative // total)
    return [(max(0, boundaries[index] - left_margin),
             min(length, boundaries[index + 1] + right_margin))
            for index in range(count)]


def grid_boxes(width, height, max_edge, max_area, max_images, overlap=48):
    if min(width, height, max_edge, max_area, max_images) < 1:
        raise ValueError('dimensions and limits must be positive')
    if not 0 <= overlap < max_edge:
        raise ValueError('overlap must be smaller than max_edge')
    choices = []
    for columns in range(max(1, math.ceil(width / max_edge)), min(width, max_images) + 1):
        spans_x = axis_spans(width, columns, overlap, max_edge)
        if not spans_x:
            continue
        widest = max(right - left for left, right in spans_x)
        if widest > max_edge:
            continue
        for rows in range(max(1, math.ceil(height / max_edge)), min(height, max_images // columns) + 1):
            count = columns * rows
            if count + int(count > 1) > max_images:
                continue
            spans_y = axis_spans(height, rows, overlap, max_edge)
            if not spans_y:
                continue
            tallest = max(bottom - top for top, bottom in spans_y)
            if tallest > max_edge or widest * tallest > max_area:
                continue
            choices.append((count, max(widest / tallest, tallest / widest), columns, rows))
    if not choices:
        raise ValueError('no spatially compliant grid fits the image-count limit')
    _, _, columns, rows = min(choices)
    boxes = [[left, top, right, bottom]
             for top, bottom in axis_spans(height, rows, overlap, max_edge)
             for left, right in axis_spans(width, columns, overlap, max_edge)]
    return columns, rows, boxes


def sha256_file(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def prepare(source, doc_id, directory, *, max_edge, max_area, max_images,
            overlap=48, encoding='PNG', original=False, table=None):
    source, directory = Path(source), Path(directory)
    table = Path(table) if table else PACKAGE / 'settings/recommended_sizes.json'
    rows = {row['doc_id']: row for row in json.loads(table.read_text('utf-8'))['documents']}
    row = rows[doc_id]
    source_sha = sha256_file(source)
    with Image.open(source) as opened:
        source_size = opened.size
        if source_size != (row['source_width'], row['source_height']):
            raise ValueError('source dimensions disagree with recommendation binding')
        image = opened.convert('RGBA' if 'A' in opened.getbands() else 'RGB')
    target = source_size if original else (row['width'], row['height'])
    if any(actual > bound or actual < 1 for actual, bound in zip(target, source_size)):
        image.close()
        raise ValueError('target must not exceed original dimensions')
    if target != source_size:
        resized = image.resize(target, Image.Resampling.LANCZOS)
        image.close()
        image = resized
    columns, rows_count, boxes = grid_boxes(*target, max_edge, max_area, max_images, overlap)
    directory.mkdir(parents=True, exist_ok=False)
    images = []

    def encode(part, box, label):
        output = BytesIO()
        options = {'compress_level': 6} if encoding == 'PNG' else {'lossless': True, 'method': 4, 'exact': True}
        part.save(output, encoding, **options)
        raw = output.getvalue()
        with Image.open(BytesIO(raw)) as decoded:
            if decoded.convert(part.mode).tobytes() != part.tobytes():
                raise ValueError('lossless pixel verification failed')
        extension = 'png' if encoding == 'PNG' else 'webp'
        filename = f'sent_{len(images) + 1:02d}.{extension}'
        (directory / filename).write_bytes(raw)
        images.append({'file': filename, 'mime': 'image/' + extension,
                       'width': part.width, 'height': part.height,
                       'prepared_box': box, 'label': label,
                       'sha256': hashlib.sha256(raw).hexdigest(), 'bytes': len(raw)})

    try:
        if len(boxes) > 1:
            ratio = min(1, 768 / max(target), max_edge / max(target), math.sqrt(max_area / (target[0] * target[1])))
            preview_size = tuple(max(1, math.floor(value * ratio)) for value in target)
            with image.resize(preview_size, Image.Resampling.LANCZOS) as preview:
                encode(preview, [0, 0, *target], 'whole_overview')
        for index, box in enumerate(boxes, 1):
            with image.crop(box) as part:
                encode(part, box, f'grid_{columns}x{rows_count}_{index}' if len(boxes) > 1 else 'whole_native_detail')
    finally:
        image.close()
    meta = {'doc_id': doc_id, 'source_sha256': source_sha,
            'original_dimensions': list(source_size), 'scaled_dimensions': list(target),
            'recommended_dimensions': [row['width'], row['height']],
            'recommendation_table_sha256': sha256_file(table),
            'grid': [columns, rows_count], 'images': images,
            'limits': {'max_edge': max_edge, 'max_area': max_area, 'max_images': max_images, 'overlap': overlap},
            'full_coverage_verified': True, 'lossless_pixel_verification': True,
            'geometry_depends_on_usage': False}
    (directory / 'prepared.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2), 'utf-8')
    return meta


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--doc-id', required=True, help='document id, e.g. DG005')
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--max-edge', type=int, required=True)
    parser.add_argument('--max-area', type=int, required=True)
    parser.add_argument('--max-images', type=int, required=True)
    parser.add_argument('--overlap', type=int, default=48)
    parser.add_argument('--encoding', choices=['PNG', 'WEBP'], default='PNG')
    parser.add_argument('--original', action='store_true', help='keep the original size instead of the recommended size')
    parser.add_argument('--table', type=Path, help='recommended-size table (default: settings/recommended_sizes.json)')
    args = parser.parse_args()
    meta = prepare(args.source, args.doc_id, args.output_dir, max_edge=args.max_edge,
                   max_area=args.max_area, max_images=args.max_images, overlap=args.overlap,
                   encoding=args.encoding, original=args.original, table=args.table)
    print(json.dumps({'doc_id': args.doc_id, 'dimensions': meta['scaled_dimensions'], 'images': len(meta['images'])}))


if __name__ == '__main__':
    main()

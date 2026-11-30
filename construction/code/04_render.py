"""Render a given HTML page to an image and record the boxes of its regions marked with data-r."""
import argparse
from pathlib import Path
import subprocess
from _dataset import output_dir


def render(source, output, width, height=0, scale=2):
    target = output_dir(output)
    renderer = Path(__file__).resolve().parent / 'examples/render.mjs'
    subprocess.run(['node', str(renderer), str(Path(source).resolve()), str(target / 'render.png'),
                    str(target / 'render.json'), str(width), str(height), str(scale)], check=True)
    return target / 'render.png'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--html', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--width', type=int, required=True)
    parser.add_argument('--height', type=int, default=0)
    parser.add_argument('--scale', type=float, default=2)
    args = parser.parse_args()
    print(render(args.html, args.output, args.width, args.height, args.scale))

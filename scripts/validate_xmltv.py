"""Reject unusable XMLTV release assets before publishing."""

import sys
from pathlib import Path
from xml.etree import ElementTree


ASSETS = ('grxmltv_nat_el.xml', 'xmltv_GREECE_el.xml')


def validate(directory: Path) -> None:
    for name in ASSETS:
        path = directory / name
        try:
            root = ElementTree.parse(path).getroot()
        except (OSError, ElementTree.ParseError) as exc:
            raise ValueError(f'{path}: cannot read valid XML: {exc}') from exc
        if root.tag != 'tv' or root.find('channel') is None or root.find('programme') is None:
            raise ValueError(f'{path}: expected tv root with channels and programmes')
        print(f'{path}: valid, with channels and programmes')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(f'Usage: {sys.argv[0]} DIRECTORY')
    try:
        validate(Path(sys.argv[1]))
    except ValueError as exc:
        sys.exit(str(exc))

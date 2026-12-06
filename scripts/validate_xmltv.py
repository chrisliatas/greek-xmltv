"""Reject unusable XMLTV release assets before publishing."""

import sys
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree

ASSETS = ('grxmltv_nat_el.xml', 'xmltv_GREECE_el.xml')
TIME_FORMAT = '%Y%m%d%H%M%S %z'


def validate(directory: Path) -> None:
    for name in ASSETS:
        path = directory / name
        try:
            root = ElementTree.parse(path).getroot()
        except (OSError, ElementTree.ParseError) as exc:
            raise ValueError(f'{path}: cannot read valid XML: {exc}') from exc
        channels, programmes = root.findall('channel'), root.findall('programme')
        if root.tag != 'tv' or not channels or not programmes:
            raise ValueError(f'{path}: expected tv root with channels and programmes')
        ids = [channel.get('id') for channel in channels]
        if any(not ident or not ident.strip() for ident in ids) or len(ids) != len(set(ids)):
            raise ValueError(f'{path}: empty or duplicate channel IDs')
        unknown = 0
        for programme in programmes:
            if programme.get('channel') not in ids:
                raise ValueError(f'{path}: unknown programme channel {programme.get("channel")!r}')
            try:
                start = datetime.strptime(programme.get('start', ''), TIME_FORMAT)
                stop = programme.get('stop')
                if stop is None:
                    unknown += 1
                elif datetime.strptime(stop, TIME_FORMAT) <= start:
                    raise ValueError('stop is not after start')
            except ValueError as exc:
                raise ValueError(f'{path}: invalid programme time: {exc}') from exc
        print(f'{path}: valid, {len(channels)} channels, {len(programmes)} programmes; {unknown} unknown stops')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(f'Usage: {sys.argv[0]} DIRECTORY')
    try:
        validate(Path(sys.argv[1]))
    except ValueError as exc:
        sys.exit(str(exc))

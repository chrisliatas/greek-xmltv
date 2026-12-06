import asyncio
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qs

import pytest

from xmltv.spiders.digea import DigeaSpider
from xmltv.spiders.ertprog import ErtprogSpider, START_URL


ROOT = Path(__file__).resolve().parents[1]
ASSETS = ('grxmltv_nat_el.xml', 'xmltv_GREECE_el.xml')


def test_spider_start_requests(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    async def collect(spider):
        return [request async for request in spider.start()]

    digea = DigeaSpider()
    request, = asyncio.run(collect(digea))
    assert request.url == 'https://www.digea.gr/el/api/epg/get-perioxes'
    assert request.method == 'POST'
    assert parse_qs(request.body.decode()) == {'action': ['get_perioxes'], 'lang': ['el']}
    assert request.callback == digea.parse_regions
    assert (tmp_path / 'export').is_dir()

    ert = ErtprogSpider()
    request, = asyncio.run(collect(ert))
    assert request.url == START_URL
    assert request.method == 'GET'
    assert request.callback == ert.parse_channel_index


@pytest.mark.parametrize('bad_xml', [None, '', '<tv>', '<wrong><channel/><programme/></wrong>',
                                     '<tv><programme/></tv>', '<tv><channel/></tv>'])
@pytest.mark.parametrize('bad_asset', ASSETS)
def test_release_gate_rejects_bad_assets(tmp_path, bad_xml, bad_asset):
    for name in ASSETS:
        if name != bad_asset or bad_xml is not None:
            (tmp_path / name).write_text('<tv><channel id="x"/><programme channel="x" start="20261204060000 +0200"/></tv>' if name != bad_asset else bad_xml)
    result = subprocess.run([sys.executable, str(ROOT / 'scripts/validate_xmltv.py'), str(tmp_path)], capture_output=True, text=True)
    assert result.returncode != 0
    assert bad_asset in result.stderr


def test_release_gate_accepts_valid_assets(tmp_path):
    for name in ASSETS:
        (tmp_path / name).write_text('<tv><channel id="x"/><programme channel="x" start="20261204060000 +0200"/></tv>')
    result = subprocess.run([sys.executable, str(ROOT / 'scripts/validate_xmltv.py'), str(tmp_path)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize('bad', [
    '<channel id="x"/><channel id="x"/><programme channel="x" start="20261204060000 +0200"/>',
    '<channel id="x"/><programme channel="y" start="20261204060000 +0200"/>',
    '<channel id="x"/><programme channel="x" start="20261204060000 +0200" stop="20261204060000 +0200"/>',
    '<channel id="x"/><programme channel="x" start="bad"/>',
])
def test_release_gate_rejects_broken_references_and_times(tmp_path, bad):
    valid = '<tv><channel id="x"/><programme channel="x" start="20261204060000 +0200"/></tv>'
    (tmp_path / ASSETS[0]).write_text(f'<tv>{bad}</tv>')
    (tmp_path / ASSETS[1]).write_text(valid)
    result = subprocess.run([sys.executable, str(ROOT / 'scripts/validate_xmltv.py'), str(tmp_path)], capture_output=True, text=True)
    assert result.returncode != 0

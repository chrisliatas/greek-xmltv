import json
from pathlib import Path
import runpy
import xml.etree.ElementTree as ET

import pytest
from scrapy.http import HtmlResponse, TextResponse, Request

from xmltv.spiders.digea import DigeaSpider
from xmltv.spiders.ertprog import ErtprogSpider

ROOT = Path(__file__).resolve().parents[1]


def station(identity, name, region, programmes):
    return {'id': [identity], 'name': [name], 'region': [region], 'programmes': programmes}


def programme(start, end=None):
    return {'airDateTime': start, 'end': end, 'title': 'Show', 'desc': 'Description'}


def test_entry_point_two_exports_with_cold_cache(tmp_path, monkeypatch):
    from scrapy.crawler import CrawlerProcess
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv('PYTHONPATH', str(tmp_path))
    (tmp_path / 'export').mkdir()
    monkeypatch.setattr(CrawlerProcess, 'crawl', lambda *args, **kwargs: None)
    monkeypatch.setattr(CrawlerProcess, 'start', lambda *args, **kwargs: None)
    p = [programme('20261204223000 +0200', '20261205010000 +0200')]
    first = [station('ert:ert-cosmos', 'ERT Cosmos', 'National-public', p),
             station('ert:ert-cosmos-cyprus', 'ERT Cosmos Cyprus', 'National-public', p),
             station('digea:12', 'ALPHA', 'Nationwide', p),
             station('digea:33', 'Other', 'Crete-R-Z-10', p)]
    def run(items):
        (tmp_path / 'export' / 'source.json').write_text(json.dumps(items))
        runpy.run_path(str(ROOT / 'xmltv/main.py'))
        return [ET.parse(tmp_path / 'export' / filename).getroot() for filename in
                ('xmltv_GREECE_el.xml', 'grxmltv_nat_el.xml')]
    def identities(root):
        return {c.findtext('display-name'): c.get('id') for c in root.findall('channel')}
    a = run(first)
    # A legacy cache must not influence identity or reuse old numeric IDs.
    (tmp_path / 'cache' / 'channels_id.json').write_text('{"digea:12":{"id":"1"}}')
    b = run([first[2], station('digea:44', 'New', 'Nationwide', p), first[1], first[0]])
    for before, after in zip(a, b):
        old, new = identities(before), identities(after)
        for name in old.keys() & new.keys():
            assert old[name] == new[name]
        assert old['ALPHA'] == 'digea-sd-12'
        assert old['ALPHA HD'] == 'digea-hd-12'
        assert old['ERT Cosmos'] != old['ERT Cosmos Cyprus']
        ids = {x.get('id') for x in after.findall('channel')}
        assert all(x.get('channel') in ids for x in after.findall('programme'))
    assert identities(a[0])['ALPHA'] == identities(a[1])['ALPHA']
    assert 'Other' not in identities(a[1])


def test_timing_export(tmp_path, monkeypatch):
    from xmltv.postproc import JsonToXmltv
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv('PYTHONPATH', str(tmp_path))
    (tmp_path / 'export').mkdir()
    values = [programme('20261025013000 +0300', '20261025023000 +0300'),
              programme('20261025023000 +0300', 'bad'),
              programme('20261025033000 +0200', '20261025010000 +0200'),
              programme('20261025033000 +0200', None),
              programme('20261025223000 +0200', '20261025060000 +0200')]
    (tmp_path / 'export' / 'input.json').write_text(json.dumps([station('digea:1', 'Test', 'Nationwide', values)]))
    generator = JsonToXmltv(multi_json=True)
    generator.generate_xmltv()
    out = ET.parse(tmp_path / 'export' / 'xmltv_GREECE_el.xml').getroot().findall('programme')
    assert [x.get('stop') for x in out] == ['20261025023000 +0300', '20261025033000 +0200', None, '20261025223000 +0200', None]


def test_spiders_keep_missing_or_malformed_end_unknown():
    digea = DigeaSpider()
    events = [{'actual_time': '2026-12-04T22:30:00', 'end_time': 'invalid', 'title': 'X'}]
    assert digea._parse_programmes(events)[0]['end'] is None
    response = HtmlResponse(url='https://www.ert.gr/tv/program/ert-cosmos/', body=b'<article data-start-time="2026-12-04 22:30:00" data-end-time="bad"></article>', encoding='utf8')
    assert ErtprogSpider._parse_programme(response.xpath('//article')[0])['end'] is None
    item = next(ErtprogSpider().parse(response))
    assert item['id'] == ['ert:ert-cosmos']

"""Xác minh static SVG độc lập với phép chạy Chromium."""

import os
import xml.etree.ElementTree as ET

import httpx
import pytest


@pytest.mark.parametrize("name", ["welcome", "login", "products"])
def test_svg_is_served_by_gateway(name):
    base = os.getenv("F168_GATEWAY_URL", "http://127.0.0.1:8080")
    with httpx.Client(base_url=base, timeout=10, trust_env=False) as http:
        response = http.get(f"/illustrations/{name}.svg")
    assert response.status_code == 200 and response.headers["content-type"].startswith("image/svg+xml")
    svg = ET.fromstring(response.content)
    assert svg.tag == "{http://www.w3.org/2000/svg}svg"
    assert svg.attrib["viewBox"] and len(svg.findall(".//{http://www.w3.org/2000/svg}path")) >= 8
    for element in svg.iter():
        assert element.tag not in ("{http://www.w3.org/2000/svg}script", "{http://www.w3.org/2000/svg}image")
        assert not any("href" in key and not str(value).startswith("#") for key, value in element.attrib.items())


def test_unknown_svg_is_not_spa():
    base = os.getenv("F168_GATEWAY_URL", "http://127.0.0.1:8080")
    with httpx.Client(base_url=base, timeout=10, trust_env=False) as http:
        response = http.get("/illustrations/missing.svg")
    assert response.status_code == 404 and 'id="root"' not in response.text

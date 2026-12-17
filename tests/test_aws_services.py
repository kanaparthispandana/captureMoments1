"""Tests for AWS service wrappers, upload security validation, health checks, and production guards."""

import io
import pytest
from werkzeug.datastructures import FileStorage

from app import create_app
from config import TestingConfig
from services.s3_service import S3MediaService


def test_s3_media_validation_blocks_bad_headers_and_scripted_svg():
    svc = S3MediaService(backend="local", max_upload_mb=1)

    # Bad PNG header
    bad_png = FileStorage(stream=io.BytesIO(b"not-a-png"), filename="fake.png")
    ok, err, _, _ = svc.validate_file(bad_png)
    assert ok is False
    assert "Invalid PNG" in err

    # Bad WEBP header
    bad_webp = FileStorage(stream=io.BytesIO(b"RIFF1234JUNK"), filename="fake.webp")
    ok, err, _, _ = svc.validate_file(bad_webp)
    assert ok is False
    assert "Invalid WEBP" in err

    # Scripted SVG blocked
    xss_svg = FileStorage(
        stream=io.BytesIO(b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'),
        filename="xss.svg",
    )
    ok, err, _, _ = svc.validate_file(xss_svg)
    assert ok is False
    assert "executable script" in err

    # Valid PNG accepted
    valid_png = FileStorage(
        stream=io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"\x00" * 32),
        filename="valid.png",
    )
    ok, err, data, ext = svc.validate_file(valid_png)
    assert ok is True
    assert ext == "png"
    assert len(data) == 40


def test_health_endpoint_standard_and_deep(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.get_json()
    assert body["status"] == "ok"
    assert body["database"]["status"] == "ok"

    deep = client.get("/api/health?deep=1")
    assert deep.status_code == 200
    dbody = deep.get_json()
    assert dbody["media"]["status"] == "ok"
    assert dbody["notifications"]["status"] == "ok"
    assert dbody["ai"]["status"] == "ok"


def test_production_rejects_default_secret_key():
    class BadProdConfig(TestingConfig):
        TESTING = False
        FLASK_ENV = "production"
        SECRET_KEY = "dev-capturemoments-insecure-key-change-me"

    with pytest.raises(RuntimeError, match="insecure default SECRET_KEY"):
        create_app(BadProdConfig)

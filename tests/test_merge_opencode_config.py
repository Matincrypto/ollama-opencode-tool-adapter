import json
from pathlib import Path

from scripts.merge_opencode_config import merge_config


def test_merge_creates_provider(tmp_path: Path):
    cfg = tmp_path / "opencode.json"
    merge_config(model_id="my-model:7b", adapter_port=11435, config_path=cfg)
    data = json.loads(cfg.read_text(encoding="utf-8"))
    assert data["model"] == "ollama-adapter/my-model:7b"
    provider = data["providers"]["ollama-adapter"]
    assert provider["settings"]["baseURL"] == "http://127.0.0.1:11435/v1"
    assert "my-model:7b" in provider["models"]


def test_merge_preserves_existing_model_metadata(tmp_path: Path):
    cfg = tmp_path / "opencode.json"
    cfg.write_text(
        json.dumps(
            {
                "providers": {
                    "ollama-adapter": {
                        "settings": {"headerTimeout": 999},
                        "models": {
                            "my-model:7b": {
                                "name": "Custom label",
                                "limit": {"context": 8192},
                            }
                        },
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    merge_config(model_id="my-model:7b", adapter_port=11435, config_path=cfg)
    data = json.loads(cfg.read_text(encoding="utf-8"))
    entry = data["providers"]["ollama-adapter"]["models"]["my-model:7b"]
    assert entry["name"] == "Custom label"
    assert entry["limit"]["context"] == 8192
    assert data["providers"]["ollama-adapter"]["settings"]["headerTimeout"] == 999
    assert data["providers"]["ollama-adapter"]["settings"]["baseURL"] == "http://127.0.0.1:11435/v1"


def test_merge_adds_rtl_plugin(tmp_path: Path):
    cfg = tmp_path / "opencode.json"
    merge_config(model_id="m:1", adapter_port=11435, config_path=cfg, rtl_language="fa")
    data = json.loads(cfg.read_text(encoding="utf-8"))
    plugins = data["plugins"]
    assert any(
        (p == "opencode-rtl") or (isinstance(p, dict) and p.get("package") == "opencode-rtl")
        for p in plugins
    )
    rtl = next(p for p in plugins if isinstance(p, dict) and p.get("package") == "opencode-rtl")
    assert rtl["options"]["language"] == "fa"


def test_merge_reads_utf8_bom(tmp_path: Path):
    cfg = tmp_path / "opencode.json"
    cfg.write_bytes(
        b"\xef\xbb\xbf" + b'{"providers":{"other":{"name":"x"}}}'
    )
    merge_config(model_id="m:1", adapter_port=11435, config_path=cfg)
    data = json.loads(cfg.read_text(encoding="utf-8"))
    assert data["model"] == "ollama-adapter/m:1"


def test_merge_preserves_other_providers(tmp_path: Path):
    cfg = tmp_path / "opencode.json"
    cfg.write_text(
        json.dumps({"providers": {"other": {"name": "Keep"}}}),
        encoding="utf-8",
    )
    merge_config(model_id="x:1", adapter_port=99, config_path=cfg)
    data = json.loads(cfg.read_text(encoding="utf-8"))
    assert data["providers"]["other"]["name"] == "Keep"
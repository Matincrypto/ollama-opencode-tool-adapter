"""Merge ollama-adapter provider into OpenCode config (idempotent)."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

PROVIDER_ID = "ollama-adapter"
RTL_PLUGIN = "opencode-rtl"


def _default_config_path() -> Path:
    profile = os.environ.get("USERPROFILE") or os.path.expanduser("~")
    return Path(profile) / ".config" / "opencode" / "opencode.json"


def _default_model_entry(model_id: str) -> dict[str, Any]:
    return {
        "name": f"{model_id} (via adapter)",
        "modelID": model_id,
        "capabilities": {"tools": True, "input": ["text"], "output": ["text"]},
    }


def _provider_block(model_id: str, adapter_port: int) -> dict[str, Any]:
    return {
        "name": "Ollama Tool Adapter",
        "env": ["OLLAMA_API_KEY"],
        "package": "@opencode/ai/providers/openai-compatible",
        "settings": {
            "baseURL": f"http://127.0.0.1:{adapter_port}/v1",
            "apiKey": "ollama-local",
            "headerTimeout": 600000,
        },
        "models": {model_id: _default_model_entry(model_id)},
        "discovery": {"format": "openai"},
    }


def _rtl_plugin_entry(language: str) -> dict[str, Any]:
    return {
        "package": RTL_PLUGIN,
        "options": {
            "language": language,
            "systemGuidance": True,
            "isolateUserMessages": "always",
            "isolateAssistantText": "always",
            "forceDirection": "rtl",
            "alignRtlParagraphs": True,
            "rtlWrapColumn": 88,
            "rtlAlignColumn": 88,
            "includeLanguageHint": True,
            "notifyOnStart": True,
        },
    }


def merge_rtl_plugin(data: dict[str, Any], *, language: str = "fa") -> None:
    """Add or update opencode-rtl for Persian/Arabic terminal bidi (community plugin)."""
    entry = _rtl_plugin_entry(language)
    plugins = data.get("plugins")
    if not isinstance(plugins, list):
        data["plugins"] = [entry]
        return
    for i, item in enumerate(plugins):
        if item == RTL_PLUGIN:
            plugins[i] = entry
            return
        if isinstance(item, dict) and item.get("package") == RTL_PLUGIN:
            merged_opts = dict(entry["options"])
            existing = item.get("options")
            if isinstance(existing, dict):
                for key, value in existing.items():
                    if key not in merged_opts or key == "language":
                        merged_opts[key] = value
            plugins[i] = {**item, "options": merged_opts}
            return
    plugins.append(entry)


def merge_config(
    *,
    model_id: str,
    adapter_port: int,
    config_path: Path,
    rtl_language: str | None = None,
) -> dict[str, Any]:
    config_path.parent.mkdir(parents=True, exist_ok=True)
    if config_path.is_file():
        # Windows editors (Notepad, PowerShell) often write UTF-8 with BOM.
        with config_path.open(encoding="utf-8-sig") as f:
            data: dict[str, Any] = json.load(f)
    else:
        data = {"$schema": "https://opencode.ai/config.json"}

    providers = data.get("providers")
    if not isinstance(providers, dict):
        providers = {}
    provider = providers.get(PROVIDER_ID)
    if not isinstance(provider, dict):
        provider = {}
    incoming = _provider_block(model_id, adapter_port)

    merged_provider = dict(provider)
    for key, value in incoming.items():
        if key == "settings" and isinstance(value, dict):
            settings = merged_provider.get("settings")
            if not isinstance(settings, dict):
                settings = {}
            else:
                settings = dict(settings)
            for sk, sv in value.items():
                if sk in ("baseURL", "apiKey") or sk not in settings:
                    settings[sk] = sv
            merged_provider["settings"] = settings
        elif key == "models" and isinstance(value, dict):
            continue
        else:
            merged_provider[key] = value

    models = merged_provider.get("models")
    if not isinstance(models, dict):
        models = {}
    else:
        models = dict(models)
    existing_entry = models.get(model_id)
    default_entry = incoming["models"][model_id]
    if isinstance(existing_entry, dict):
        entry = dict(existing_entry)
        entry.setdefault("name", default_entry["name"])
        entry.setdefault("modelID", model_id)
        models[model_id] = entry
    else:
        models[model_id] = default_entry
    merged_provider["models"] = models
    providers[PROVIDER_ID] = merged_provider
    data["providers"] = providers
    data["model"] = f"{PROVIDER_ID}/{model_id}"
    if rtl_language:
        merge_rtl_plugin(data, language=rtl_language)

    with config_path.open("w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    return data


def main() -> None:
    parser = argparse.ArgumentParser(description="Merge adapter provider into opencode.json")
    parser.add_argument("--model", required=True, help="Ollama model id, e.g. qwen2.5-coder:7b")
    parser.add_argument("--port", type=int, default=11435, help="Adapter listen port")
    parser.add_argument("--config", type=Path, default=None, help="Path to opencode.json")
    parser.add_argument(
        "--rtl",
        default=None,
        metavar="LANG",
        help="Enable opencode-rtl plugin (e.g. fa for Persian, ar for Arabic)",
    )
    args = parser.parse_args()
    path = args.config or _default_config_path()
    merge_config(
        model_id=args.model,
        adapter_port=args.port,
        config_path=path,
        rtl_language=args.rtl,
    )
    print(f"Updated OpenCode config: {path}")
    print(f"Default model: {PROVIDER_ID}/{args.model}")


if __name__ == "__main__":
    main()
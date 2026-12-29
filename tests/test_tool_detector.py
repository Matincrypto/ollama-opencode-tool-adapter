import pytest

from app.services.tool_detector import detect_tool_calls_in_content


def test_detect_name_arguments():
    content = '{"name":"get_weather","arguments":{"city":"Tehran"}}'
    r = detect_tool_calls_in_content(content)
    assert r.kind == "single"
    assert len(r.calls) == 1
    assert r.calls[0].name == "get_weather"
    assert r.calls[0].arguments == {"city": "Tehran"}


def test_detect_tool_key():
    content = '{"tool":"read","arguments":{"path":"composer.json"}}'
    r = detect_tool_calls_in_content(content)
    assert r.kind == "single"
    assert r.calls[0].name == "read"


def test_detect_multiple():
    content = (
        '[{"name":"glob","arguments":{"pattern":"**/*"}},'
        '{"name":"read","arguments":{"path":"a.txt"}}]'
    )
    r = detect_tool_calls_in_content(content)
    assert r.kind == "multiple"
    assert len(r.calls) == 2


def test_markdown_fence():
    content = '```json\n{"name":"glob","arguments":{"pattern":"**/*"}}\n```'
    r = detect_tool_calls_in_content(content)
    assert r.kind == "single"
    assert r.calls[0].name == "glob"


def test_normal_text_not_tool():
    r = detect_tool_calls_in_content("Here is your answer: 42")
    assert r.kind == "none"


def test_arbitrary_json_not_tool():
    r = detect_tool_calls_in_content('{"city":"Tehran","temp":30}')
    assert r.kind == "none"


def test_invalid_json():
    r = detect_tool_calls_in_content("{not json}")
    assert r.kind == "none"


def test_empty_content():
    r = detect_tool_calls_in_content("   ")
    assert r.kind == "none"


def test_detect_consecutive_json_objects():
    content = (
        '{"name": "glob", "arguments": {"pattern": "**/*.php", "path": "."}}\n'
        '{"name": "read", "arguments": {"path": "composer.json"}}'
    )
    r = detect_tool_calls_in_content(content)
    assert r.kind == "multiple"
    assert len(r.calls) == 2
    assert r.calls[0].name == "glob"
    assert r.calls[1].name == "read"


def test_consecutive_mixed_tool_key():
    content = (
        '{"tool":"glob","arguments":{"pattern":"**/*"}}\n'
        '{"name":"read","arguments":{"path":"a.txt"}}'
    )
    r = detect_tool_calls_in_content(content)
    assert r.kind == "multiple"
    assert [c.name for c in r.calls] == ["glob", "read"]


def test_consecutive_non_tool_second_object_rejected():
    content = (
        '{"name":"glob","arguments":{"pattern":"**/*"}}\n'
        '{"city":"Tehran"}'
    )
    r = detect_tool_calls_in_content(content)
    assert r.kind == "none"


def test_trailing_prose_after_tool_json_still_detected():
    content = '{"name":"glob","arguments":{"pattern":"**/*"}} extra'
    r = detect_tool_calls_in_content(content)
    assert r.kind == "single"
    assert r.calls[0].name == "glob"


def test_detect_openai_function_wrapper():
    content = '{"function":{"name":"get_weather","arguments":{"city":"Tehran"}}}'
    r = detect_tool_calls_in_content(content)
    assert r.kind == "single"
    assert r.calls[0].name == "get_weather"
    assert r.calls[0].arguments == {"city": "Tehran"}


def test_embedded_tool_json_in_prose():
    content = 'Use this tool now: {"name":"glob","arguments":{"pattern":"**/*"}}'
    r = detect_tool_calls_in_content(content)
    assert r.kind == "single"
    assert r.calls[0].name == "glob"


def test_embedded_non_tool_json_rejected():
    content = 'Result: {"city":"Tehran","temp":30}'
    r = detect_tool_calls_in_content(content)
    assert r.kind == "none"


def test_malformed_tool_json_passthrough():
    r = detect_tool_calls_in_content('{"name":"glob","arguments":')
    assert r.kind == "none"
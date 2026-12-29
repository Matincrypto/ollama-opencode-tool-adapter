import logging

from app.logging_config import StructuredExtraFormatter


def test_structured_formatter_includes_extra_fields():
    formatter = StructuredExtraFormatter(
        fmt="%(levelname)s %(name)s %(message)s",
    )
    record = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname="",
        lineno=0,
        msg="chat completion processed",
        args=(),
        exc_info=None,
    )
    record.request_id = "abc123"
    record.action = "passthrough_validation_failed"
    record.rejected = [{"tool": "unknown", "reason": "tool not in request: unknown"}]
    line = formatter.format(record)
    assert "abc123" in line
    assert "passthrough_validation_failed" in line
    assert "unknown" in line
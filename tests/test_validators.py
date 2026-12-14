from tokenwise.validators import validate_output


def test_validates_json_only_when_the_task_requests_json_output():
    assert validate_output("Return valid JSON", '{"ok": true}') is True
    assert validate_output("Return valid JSON", "{invalid}") is False
    assert validate_output("Explain how JSON parsing works", "JSON parsing reads text.") is True

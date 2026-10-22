"""Test-only checker for the exact checked-in schema vocabulary, not a general validator."""

from datetime import date
import math
import re

KEYWORDS = {'$schema', 'title', 'description', 'type', 'const', 'enum', 'pattern', 'format',
            'minimum', 'maximum', 'required', 'properties', 'additionalProperties', 'items',
            'uniqueItems', 'allOf', 'anyOf', 'if', 'then', 'else'}


def validate(value, schema):
    assert not set(schema) - KEYWORDS, 'Unsupported test schema vocabulary'
    kinds = {'object': type(value) is dict, 'array': type(value) is list, 'null': value is None,
             'number': type(value) in (int, float), 'integer': type(value) is int, 'string': type(value) is str}
    if 'type' in schema:
        types = schema['type'] if isinstance(schema['type'], list) else [schema['type']]
        assert any(kinds[t] for t in types)
    if 'const' in schema:
        assert value == schema['const']
    if 'enum' in schema:
        assert value in schema['enum']
    if type(value) in (int, float):
        assert math.isfinite(value)
        assert schema.get('minimum', -math.inf) <= value <= schema.get('maximum', math.inf)
    if isinstance(value, str):
        assert 'pattern' not in schema or re.search(schema['pattern'], value)
        if schema.get('format') == 'date':
            assert date.fromisoformat(value).isoformat() == value
    if isinstance(value, dict):
        assert not set(schema.get('required', [])) - value.keys()
        properties = schema.get('properties', {})
        if schema.get('additionalProperties') is False:
            assert not value.keys() - properties.keys()
        for key in value.keys() & properties.keys():
            validate(value[key], properties[key])
    if isinstance(value, list):
        if schema.get('uniqueItems'):
            assert len(value) == len(set(value))
        if 'items' in schema:
            for item in value:
                validate(item, schema['items'])
    for rule in schema.get('allOf', []):
        validate(value, rule)
    if 'anyOf' in schema:
        assert any(matches(value, rule) for rule in schema['anyOf'])
    if 'if' in schema:
        branch = 'then' if matches(value, schema['if']) else 'else'
        if branch in schema:
            validate(value, schema[branch])


def matches(value, schema):
    try:
        validate(value, schema)
        return True
    except (AssertionError, ValueError):
        return False

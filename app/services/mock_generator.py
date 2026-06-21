import re
import json
import yaml
import random
from typing import Any, Dict, Optional, List, Tuple
from datetime import datetime, date

from openapi_spec_validator import validate


def parse_spec(spec_content: str, spec_format: str = "json") -> Dict[str, Any]:
    if spec_format == "yaml" or spec_format == "yml":
        return yaml.safe_load(spec_content)
    else:
        return json.loads(spec_content)


def validate_openapi_spec(spec_dict: Dict[str, Any]) -> List[str]:
    errors = []
    try:
        validate(spec_dict)
    except Exception as e:
        errors.append(str(e))
    return errors


def _resolve_ref(spec: Dict[str, Any], ref: str) -> Dict[str, Any]:
    parts = ref.lstrip("#/").split("/")
    current = spec
    for part in parts:
        part = part.replace("~1", "/").replace("~0", "~")
        current = current.get(part, {})
    return current


def _get_schema_from_response(spec: Dict[str, Any], response_spec: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    content = response_spec.get("content", {})
    json_content = content.get("application/json", {})
    schema = json_content.get("schema")
    if schema and "$ref" in schema:
        schema = _resolve_ref(spec, schema["$ref"])
    return schema


def _get_example_from_response(response_spec: Dict[str, Any]) -> Optional[Any]:
    content = response_spec.get("content", {})
    json_content = content.get("application/json", {})

    if "example" in json_content:
        return json_content["example"]

    examples = json_content.get("examples", {})
    if examples:
        first_key = next(iter(examples))
        return examples[first_key].get("value")

    return None


def _generate_value_from_schema(schema: Dict[str, Any], spec: Dict[str, Any]) -> Any:
    if "$ref" in schema:
        schema = _resolve_ref(spec, schema["$ref"])

    if "example" in schema:
        return schema["example"]

    if "default" in schema:
        return schema["default"]

    schema_type = schema.get("type", "object")

    if schema_type == "string":
        return _generate_string(schema)
    elif schema_type == "integer":
        return _generate_integer(schema)
    elif schema_type == "number":
        return _generate_number(schema)
    elif schema_type == "boolean":
        return random.choice([True, False])
    elif schema_type == "array":
        return _generate_array(schema, spec)
    elif schema_type == "object":
        return _generate_object(schema, spec)
    elif isinstance(schema_type, list):
        return _generate_value_from_schema({"type": schema_type[0]}, spec)
    else:
        return {}


def _generate_string(schema: Dict[str, Any]) -> str:
    format_type = schema.get("format")
    enum_values = schema.get("enum")

    if enum_values:
        return random.choice(enum_values)

    if format_type == "date":
        return date.today().isoformat()
    elif format_type == "date-time":
        return datetime.utcnow().isoformat() + "Z"
    elif format_type == "email":
        return "user@example.com"
    elif format_type == "uuid":
        return "550e8400-e29b-41d4-a716-446655440000"
    elif format_type == "uri":
        return "https://example.com/resource"
    elif format_type == "ipv4":
        return "192.168.1.1"
    elif format_type == "hostname":
        return "example.com"
    else:
        min_length = schema.get("minLength", 1)
        max_length = schema.get("maxLength", 20)
        length = random.randint(min_length, max_length)
        return "mock_string_" + "x" * max(0, length - 12)


def _generate_integer(schema: Dict[str, Any]) -> int:
    minimum = schema.get("minimum", 0)
    maximum = schema.get("maximum", 100)
    if isinstance(minimum, bool):
        minimum = 0
    if isinstance(maximum, bool):
        maximum = 100
    if schema.get("exclusiveMinimum"):
        minimum += 1
    if schema.get("exclusiveMaximum"):
        maximum -= 1
    return random.randint(min(minimum, maximum), max(minimum, maximum))


def _generate_number(schema: Dict[str, Any]) -> float:
    minimum = schema.get("minimum", 0.0)
    maximum = schema.get("maximum", 100.0)
    return round(random.uniform(float(minimum), float(maximum)), 2)


def _generate_array(schema: Dict[str, Any], spec: Dict[str, Any]) -> List[Any]:
    items = schema.get("items", {})
    min_items = schema.get("minItems", 1)
    max_items = schema.get("maxItems", 3)
    count = random.randint(min_items, max_items)
    return [_generate_value_from_schema(items, spec) for _ in range(count)]


def _generate_object(schema: Dict[str, Any], spec: Dict[str, Any]) -> Dict[str, Any]:
    result = {}
    properties = schema.get("properties", {})
    required = schema.get("required", [])

    for prop_name, prop_schema in properties.items():
        if prop_name in required or random.choice([True, False]):
            result[prop_name] = _generate_value_from_schema(prop_schema, spec)

    return result


def _find_matching_example(
    examples: Dict[str, Any],
    query_params: Dict[str, str],
    headers: Dict[str, str],
) -> Optional[Any]:
    for example_name, example_data in examples.items():
        match_on = example_data.get("x-match-on", {})
        query_match = match_on.get("query", {})
        header_match = match_on.get("headers", {})

        if not query_match and not header_match:
            continue

        matched = True
        for key, value in query_match.items():
            if str(query_params.get(key, "")) != str(value):
                matched = False
                break
        if not matched:
            continue

        for key, value in header_match.items():
            if str(headers.get(key, "")) != str(value):
                matched = False
                break

        if matched:
            return example_data.get("value")

    return None


def _find_response_by_status(responses: Dict[str, Any], status_code: str) -> Optional[Dict[str, Any]]:
    if status_code in responses:
        return responses[status_code]
    if "default" in responses:
        return responses["default"]
    return None


def generate_mock_response(
    spec: Dict[str, Any],
    path: str,
    method: str,
    query_params: Dict[str, str],
    headers: Dict[str, str],
) -> Tuple[int, Any, str]:
    paths = spec.get("paths", {})
    matched_path_spec = None
    matched_path_key = None

    for path_key, path_spec in paths.items():
        if _path_matches(path_key, path):
            matched_path_spec = path_spec
            matched_path_key = path_key
            break

    if matched_path_spec is None:
        return 404, {"error": "Not Found", "path": path}, "application/json"

    method_lower = method.lower()
    operation_spec = matched_path_spec.get(method_lower)
    if operation_spec is None:
        return 405, {"error": "Method Not Allowed"}, "application/json"

    responses = operation_spec.get("responses", {})

    success_response = _find_response_by_status(responses, "200")
    if success_response is None:
        success_response = _find_response_by_status(responses, "201")
    if success_response is None:
        for status_key in responses.keys():
            if status_key.startswith("2"):
                success_response = responses[status_key]
                break

    if success_response is None:
        return 500, {"error": "No response defined in spec"}, "application/json"

    if isinstance(success_response, dict) and "$ref" in success_response:
        success_response = _resolve_ref(spec, success_response["$ref"])

    content = success_response.get("content", {})
    json_content = content.get("application/json", {})
    examples = json_content.get("examples", {})

    if examples:
        matched_example = _find_matching_example(examples, query_params, headers)
        if matched_example is not None:
            return 200, matched_example, "application/json"

    direct_example = _get_example_from_response(success_response)
    if direct_example is not None:
        return 200, direct_example, "application/json"

    schema = _get_schema_from_response(spec, success_response)
    if schema:
        mock_data = _generate_value_from_schema(schema, spec)
        return 200, mock_data, "application/json"

    return 200, {}, "application/json"


def _path_matches(pattern: str, actual: str) -> bool:
    pattern_parts = pattern.strip("/").split("/")
    actual_parts = actual.strip("/").split("/")

    if len(pattern_parts) != len(actual_parts):
        return False

    for pat, act in zip(pattern_parts, actual_parts):
        if pat.startswith("{") and pat.endswith("}"):
            continue
        if pat != act:
            return False

    return True


def generate_404_response(spec: Dict[str, Any], path: str, method: str) -> Tuple[int, Any, str]:
    paths = spec.get("paths", {})

    for path_key, path_spec in paths.items():
        if _path_matches(path_key, path):
            method_lower = method.lower()
            operation_spec = path_spec.get(method_lower)
            if operation_spec:
                responses = operation_spec.get("responses", {})
                not_found = responses.get("404")
                if not_found:
                    if isinstance(not_found, dict) and "$ref" in not_found:
                        not_found = _resolve_ref(spec, not_found["$ref"])
                    example = _get_example_from_response(not_found)
                    if example:
                        return 404, example, "application/json"
                    schema = _get_schema_from_response(spec, not_found)
                    if schema:
                        return 404, _generate_value_from_schema(schema, spec), "application/json"
                    return 404, {"error": "Not Found"}, "application/json"

    return 404, {"error": "Not Found", "path": path}, "application/json"


def extract_paths_from_spec(spec: Dict[str, Any]) -> List[Dict[str, str]]:
    paths_info = []
    paths = spec.get("paths", {})

    for path, path_spec in paths.items():
        for method in ["get", "post", "put", "delete", "patch", "options", "head"]:
            if method in path_spec:
                operation = path_spec[method]
                paths_info.append({
                    "method": method.upper(),
                    "path": path,
                    "summary": operation.get("summary", ""),
                })

    return paths_info

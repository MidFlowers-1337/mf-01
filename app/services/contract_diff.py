from typing import Dict, Any, List

from app.services.mock_generator import parse_spec


def _resolve_all_refs(spec: Dict[str, Any], node: Any, depth: int = 0, max_depth: int = 10) -> Any:
    if depth > max_depth:
        return node

    if isinstance(node, dict):
        if "$ref" in node:
            ref = node["$ref"]
            if ref.startswith("#/"):
                parts = ref.lstrip("#/").split("/")
                current = spec
                for part in parts:
                    part = part.replace("~1", "/").replace("~0", "~")
                    current = current.get(part, {})
                return _resolve_all_refs(spec, current, depth + 1, max_depth)
        return {k: _resolve_all_refs(spec, v, depth + 1, max_depth) for k, v in node.items()}
    elif isinstance(node, list):
        return [_resolve_all_refs(spec, item, depth + 1, max_depth) for item in node]
    else:
        return node


def _extract_paths_simplified(paths: Dict[str, Any]) -> Dict[str, Any]:
    result = {}
    for path, path_spec in paths.items():
        path_result = {}
        for method in ["get", "post", "put", "delete", "patch", "options", "head"]:
            if method in path_spec:
                op = path_spec[method]
                method_result = {
                    "summary": op.get("summary"),
                    "description": op.get("description"),
                    "parameters": op.get("parameters", []),
                    "responses": {},
                }

                responses = op.get("responses", {})
                for status, resp in responses.items():
                    method_result["responses"][status] = resp

                request_body = op.get("requestBody")
                if request_body:
                    method_result["requestBody"] = request_body

                path_result[method] = method_result
        result[path] = path_result
    return result


def diff_contracts(
    spec_a_content: str,
    spec_b_content: str,
    spec_format: str = "json",
) -> Dict[str, Any]:
    spec_a = parse_spec(spec_a_content, spec_format)
    spec_b = parse_spec(spec_b_content, spec_format)

    paths_a = _extract_paths_simplified(spec_a.get("paths", {}))
    paths_b = _extract_paths_simplified(spec_b.get("paths", {}))

    all_paths = set(paths_a.keys()) | set(paths_b.keys())

    added_paths = []
    removed_paths = []
    changed_paths = []

    for path in sorted(all_paths):
        in_a = path in paths_a
        in_b = path in paths_b

        if in_a and not in_b:
            removed_paths.append({
                "path": path,
                "methods": list(paths_a[path].keys()),
            })
        elif not in_a and in_b:
            added_paths.append({
                "path": path,
                "methods": list(paths_b[path].keys()),
            })
        else:
            path_changes = _diff_path(path, paths_a[path], paths_b[path])
            if path_changes:
                changed_paths.append({
                    "path": path,
                    "changes": path_changes,
                })

    schemas_a = _resolve_all_refs(spec_a, spec_a.get("components", {}).get("schemas", {}))
    schemas_b = _resolve_all_refs(spec_b, spec_b.get("components", {}).get("schemas", {}))

    schema_diff = _diff_schemas(schemas_a, schemas_b)

    return {
        "summary": {
            "added_paths": len(added_paths),
            "removed_paths": len(removed_paths),
            "changed_paths": len(changed_paths),
        },
        "added_paths": added_paths,
        "removed_paths": removed_paths,
        "changed_paths": changed_paths,
        "schema_changes": schema_diff,
    }


def _diff_path(path: str, path_a: Dict[str, Any], path_b: Dict[str, Any]) -> List[Dict[str, Any]]:
    changes = []

    methods_a = set(path_a.keys())
    methods_b = set(path_b.keys())

    added_methods = methods_b - methods_a
    removed_methods = methods_a - methods_b
    common_methods = methods_a & methods_b

    for method in sorted(added_methods):
        changes.append({
            "type": "method_added",
            "method": method,
        })

    for method in sorted(removed_methods):
        changes.append({
            "type": "method_removed",
            "method": method,
        })

    for method in sorted(common_methods):
        method_changes = _diff_method(method, path_a[method], path_b[method])
        if method_changes:
            changes.extend(method_changes)

    return changes


def _diff_method(method: str, op_a: Dict[str, Any], op_b: Dict[str, Any]) -> List[Dict[str, Any]]:
    changes = []

    if op_a.get("summary") != op_b.get("summary"):
        changes.append({
            "type": "summary_changed",
            "method": method,
            "old": op_a.get("summary"),
            "new": op_b.get("summary"),
        })

    params_a = {p.get("name", "") + "_" + p.get("in", "") for p in op_a.get("parameters", [])}
    params_b = {p.get("name", "") + "_" + p.get("in", "") for p in op_b.get("parameters", [])}

    added_params = params_b - params_a
    removed_params = params_a - params_b

    if added_params:
        changes.append({
            "type": "parameters_added",
            "method": method,
            "parameters": sorted(list(added_params)),
        })
    if removed_params:
        changes.append({
            "type": "parameters_removed",
            "method": method,
            "parameters": sorted(list(removed_params)),
        })

    resp_a = set(op_a.get("responses", {}).keys())
    resp_b = set(op_b.get("responses", {}).keys())

    added_resp = resp_b - resp_a
    removed_resp = resp_a - resp_b

    if added_resp:
        changes.append({
            "type": "responses_added",
            "method": method,
            "status_codes": sorted(list(added_resp)),
        })
    if removed_resp:
        changes.append({
            "type": "responses_removed",
            "method": method,
            "status_codes": sorted(list(removed_resp)),
        })

    return changes


def _diff_schemas(schemas_a: Dict[str, Any], schemas_b: Dict[str, Any]) -> Dict[str, Any]:
    all_schema_names = set(schemas_a.keys()) | set(schemas_b.keys())

    added = []
    removed = []
    changed = []

    for name in sorted(all_schema_names):
        in_a = name in schemas_a
        in_b = name in schemas_b

        if in_a and not in_b:
            removed.append(name)
        elif not in_a and in_b:
            added.append(name)
        else:
            props_a = schemas_a.get(name, {}).get("properties", {})
            props_b = schemas_b.get(name, {}).get("properties", {})

            field_names_a = set(props_a.keys())
            field_names_b = set(props_b.keys())

            added_fields = field_names_b - field_names_a
            removed_fields = field_names_a - field_names_b
            common_fields = field_names_a & field_names_b

            changed_fields = []
            for field in common_fields:
                type_a = props_a[field].get("type")
                type_b = props_b[field].get("type")
                if type_a != type_b:
                    changed_fields.append({
                        "field": field,
                        "old_type": type_a,
                        "new_type": type_b,
                    })

            if added_fields or removed_fields or changed_fields:
                changed.append({
                    "schema": name,
                    "added_fields": sorted(list(added_fields)),
                    "removed_fields": sorted(list(removed_fields)),
                    "changed_fields": changed_fields,
                })

    return {
        "added_schemas": added,
        "removed_schemas": removed,
        "changed_schemas": changed,
    }

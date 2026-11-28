"""Derive conservative model roots from effective data and historical distributions.

Predicate and display-only references remain visible; the reviewed compatibility
contract classifies them separately from actual producers. Java-produced roots
are explicit and source-reviewed, not inferred from arbitrary string literals.
"""
import json
import re
from collections import defaultdict
from matcha_nbt import decode_nbt


def norm(value):
    return value if ':' in value else 'minecraft:' + value


def derive(data, histories):
    catalog = defaultdict(list)
    parse_errors = []

    def walk(value, source, label, pointer='$', scope='current'):
        def record(model, kind=scope, **details):
            catalog[norm(model)].append(dict(scope=kind, source=source, provider=label,
                                             pointer=pointer, **details))
        if isinstance(value, dict):
            components = value.get('components', {})
            if isinstance(value.get('id'), str) and isinstance(components, dict) and components:
                if not any(k in components for k in ('minecraft:item_model', 'item_model')):
                    if '.components.minecraft:entity_data' not in pointer and not pointer.endswith('entity_data'):
                        record(value['id'], 'default_' + scope, components=components)
            if value.get('type') in ('minecraft:item', 'item') and isinstance(value.get('name'), str):
                functions = value.get('functions', [])
                if any(isinstance(f, dict) and f.get('function') in ('set_components', 'minecraft:set_components', 'set_custom_model_data', 'minecraft:set_custom_model_data') for f in functions):
                    if not any('item_model' in json.dumps(f) for f in functions):
                        record(value['name'], 'default_' + scope, components={'loot_functions': functions})
            for key, child in value.items():
                if (key == 'minecraft:item_model' or key == 'item_model' and pointer.endswith('.components')) and isinstance(child, str):
                    record(child, components=value)
                walk(child, source, label, pointer + '.' + key, scope)
        elif isinstance(value, list):
            for index, child in enumerate(value):
                walk(child, source, label, pointer + f'[{index}]', scope)

    def scan(files, scope):
        for source, (label, payload) in files.items():
            if source.endswith('.nbt'):
                walk(decode_nbt(payload), source, label, scope=scope)
            elif source.endswith('.json'):
                try:
                    parsed = json.loads(payload)
                except ValueError as exc:
                    parse_errors.append(dict(source=source, provider=label, scope=scope, error=str(exc)))
                else:
                    walk(parsed, source, label, scope=scope)
            elif source.endswith('.mcfunction'):
                for number, line in enumerate(payload.decode().splitlines(), 1):
                    if line.lstrip().startswith('#'):
                        continue
                    for model in re.findall(r'(?:minecraft:)?item_model[\"\x27]?\s*[:=]\s*[\"\x27]([^\"\x27]+)[\"\x27]', line):
                        catalog[norm(model)].append(dict(scope=scope, source=source, provider=label,
                                                        pointer=f'line {number}', line=line))

    scan(data, 'current')
    for label, scope, files in histories:
        scan({p: (label, b) for p, b in files.items()
              if p.startswith('data/') and p.endswith(('.json', '.mcfunction', '.nbt'))}, scope)
    for model, source in [('matcha:opal', 'MatchaStackCatalog.java'),
                          ('matcha:heart_container', 'MatchaHeartDeathCompat.java')]:
        catalog[model].append(dict(scope='java', source=source, provider='Workbench',
                                   pointer='explicit stack construction'))
    return dict(catalog), parse_errors

"""Static 26.2 item/model/atlas dependency checks; never a gameplay-success claim.

Resource providers are ordered low to high. All selector branches are visited;
parent texture bindings are merged before resolving variables. Unsupported atlas
or item model types fail closed. Native generated/entity terminals and explicit
empty models are valid, not missing files.
"""
import json
import re
from hashlib import sha256


def norm(key):
    return key if ':' in key else 'minecraft:' + key


def path(key, kind):
    namespace, tail = norm(key).split(':', 1)
    return f'assets/{namespace}/{kind}/{tail}' + ('.png' if kind == 'textures' else '.json')


class AssetStack:
    def __init__(self):
        self.assets = {}
        self.atlases = []
        self.collisions = {}

    def add(self, label, files):
        metadata = json.loads(files.get('pack.mcmeta', b'{}'))
        if metadata.get('overlays', {}).get('entries'):
            raise ValueError(f'{label}: explicit pack overlay selection is required')
        for rule in metadata.get('filter', {}).get('block', []):
            for p in list(self.assets):
                _, namespace, tail = p.split('/', 2)
                if re.fullmatch(rule.get('namespace', '.*'), namespace) and re.fullmatch(rule.get('path', '.*'), tail):
                    del self.assets[p]
            self.atlases = [(a, p, b) for a, p, b in self.atlases
                            if not (re.fullmatch(rule.get('namespace', '.*'), p.split('/')[1])
                                    and re.fullmatch(rule.get('path', '.*'), p.split('/', 2)[2]))]
        for p, data in files.items():
            if not p.startswith('assets/'):
                continue
            self.collisions.setdefault(p, []).append(label)
            self.assets[p] = (label, data)
            if p in ('assets/minecraft/atlases/items.json', 'assets/minecraft/atlases/blocks.json'):
                self.atlases.append((label, p, data))

    def json(self, p):
        return json.loads(self.assets[p][1])

    def sprites(self):
        result = {}
        self.atlas_errors = []
        for label, p, data in self.atlases:
            for source in json.loads(data).get('sources', []):
                typ = source['type'].removeprefix('minecraft:')
                if typ == 'directory':
                    for name in self.assets:
                        match = re.fullmatch('assets/([^/]+)/textures/' + re.escape(source['source']) + '/(.+)\\.png', name)
                        if match:
                            result[match[1] + ':' + source['prefix'] + match[2]] = [name]
                elif typ == 'single':
                    result[norm(source.get('sprite', source['resource']))] = [path(source['resource'], 'textures')]
                elif typ == 'paletted_permutations':
                    for base in source['textures']:
                        for suffix, palette in source['permutations'].items():
                            result[norm(base) + '_' + suffix] = [path(k, 'textures') for k in (base, palette, source['palette_key'])]
                else:
                    self.atlas_errors.append([label, p, 'unsupported-atlas-source', typ])
        for sprite, dependencies in result.items():
            for dependency in dependencies:
                if dependency not in self.assets:
                    self.atlas_errors.append([sprite, 'missing-atlas-input', dependency])
        self.sprite_map = result
        return result

    def resolve(self, key):
        errors, trace, branches = [], set(), []
        def error(kind, ref, caller):
            errors.append((kind, ref, caller, self.assets.get(caller, ('absent',))[0]))

        def model(key, caller, seen=()):
            key = norm(key)
            p = path(key, 'models')
            trace.add(p)
            if key in ('minecraft:builtin/generated', 'minecraft:builtin/entity'):
                return {}, None, key
            if key in seen:
                error('parent-cycle', key, caller)
                return {}, None, None
            if p not in self.assets:
                error('model', key, caller)
                return {}, None, None
            obj = self.json(p)
            textures, elements, base = {}, None, None
            if 'parent' in obj:
                textures, elements, base = model(obj['parent'], p, (*seen, key))
            textures.update(obj.get('textures', {}))
            textures = {k: (v.get('sprite', v.get('texture')) if isinstance(v, dict) else v) for k, v in textures.items()}
            if 'elements' in obj:
                elements = obj['elements']
            return textures, elements, base

        def leaf(key, caller):
            textures, elements, base = model(key, caller)
            refs = list(textures.values())
            if base == 'minecraft:builtin/generated':
                refs += ['#layer' + str(i) for i in range(5) if 'layer' + str(i) in textures]
            if elements is not None:
                refs += [f['texture'] for el in elements for f in el.get('faces', {}).values() if 'texture' in f]
            for ref in refs:
                seen = set()
                value = ref
                while isinstance(value, str) and value.startswith('#'):
                    if value in seen or value[1:] not in textures:
                        error('texture-variable', value, path(key, 'models'))
                        break
                    seen.add(value)
                    value = textures[value[1:]]
                else:
                    if not isinstance(value, str):
                        error('invalid-texture', str(value), path(key, 'models'))
                    elif norm(value) not in self.sprite_map:
                        error('sprite', norm(value), path(key, 'models'))
                    else:
                        for dependency in self.sprite_map[norm(value)]:
                            trace.add(dependency)
                            if dependency not in self.assets:
                                error('texture', dependency, path(key, 'models'))

        def node(obj, caller, pointer='$'):
            if not isinstance(obj, dict):
                error('invalid-item-node', str(obj), caller)
                return
            typ = obj.get('type', '').removeprefix('minecraft:')
            branches.append({'pointer': pointer, 'type': typ})
            if typ == 'model':
                leaf(obj['model'], caller)
            elif typ == 'special':
                leaf(obj['base'], caller)
                # Renderer textures are direct resources, outside the block/item atlas.
                special = obj['model']
                renderer = special['type'].removeprefix('minecraft:')
                if renderer in ('bed', 'chest', 'shulker_box', 'head') and 'texture' in special:
                    prefix = {'bed': 'entity/bed/', 'chest': 'entity/chest/', 'shulker_box': 'entity/shulker/', 'head': ''}[renderer]
                    ns, tail = norm(special['texture']).split(':', 1)
                    dependency = path(ns + ':' + prefix + tail, 'textures')
                    trace.add(dependency)
                    if dependency not in self.assets:
                        error('special-texture', dependency, caller)
            elif typ == 'condition':
                for branch in ('on_true', 'on_false'):
                    node(obj[branch], caller, pointer + '.' + branch)
            elif typ in ('select', 'range_dispatch'):
                for i, entry in enumerate(obj['cases' if typ == 'select' else 'entries']):
                    node(entry['model'], caller, pointer + f'.branch[{i}]')
                if 'fallback' in obj:
                    node(obj['fallback'], caller, pointer + '.fallback')
            elif typ == 'composite':
                for i, child in enumerate(obj['models']):
                    node(child, caller, pointer + f'.models[{i}]')
            elif typ not in ('empty', 'bundle/selected_item'):
                error('unsupported-item-type', typ, caller)

        p = path(key, 'items')
        trace.add(p)
        if p not in self.assets:
            error('item-definition', norm(key), p)
        else:
            try:
                node(self.json(p)['model'], p)
            except (ValueError, KeyError, TypeError) as exc:
                error('invalid-definition', str(exc), p)
        return {'errors': sorted(set(errors)), 'branches': branches,
                'trace': [{'path': p, 'provider': self.assets.get(p, ('native-terminal',))[0],
                           'sha256': sha256(self.assets[p][1]).hexdigest() if p in self.assets else None}
                          for p in sorted(trace)]}

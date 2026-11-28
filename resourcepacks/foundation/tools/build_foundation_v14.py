"""Restore audited Matcha historical definitions using verified equivalent models.

Historical selectors/tints are copied structurally; only model/base leaves change.
Distinct historical art is recovered from the pinned distribution, never inferred
from a similarly named current item. Existing v13 payloads cannot be overwritten.
"""
import argparse
from copy import copy, deepcopy
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from asset_resolution import norm, path
from matcha_inputs import arguments, load, CONTRACT


def encoded(obj):
    return (json.dumps(obj, indent=2, ensure_ascii=False) + '\n').encode('utf-8')


def candidate(key):
    ns, tail = norm(key).split(':', 1)
    if ns != 'minecraft':
        return norm(key)
    parts = tail.split('/')
    parts[-1] = parts[-1].replace('bronze_', 'hepatizon_')
    if parts[-1] == 'palatinate_sword':
        parts[-1] = 'shakudo_sword'
    return 'matcha:' + '/'.join(parts)


class Repair:
    def __init__(self, packs, stack):
        self.packs, self.stack = packs, stack
        self.additions, self.provenance, self.model_routes = {}, {}, []
        self.cache = {}
        self.unresolved = {}
        self.atlas_sources = set()
        self.pngs = {}
        for p, (_, data) in stack.assets.items():
            if p.endswith('.png'):
                metadata = stack.assets.get(p + '.mcmeta', (None, b''))[1]
                self.pngs.setdefault((sha256(data).hexdigest(), metadata), p)

    def add(self, p, data, source):
        if p in self.packs['base']:
            assert self.packs['base'][p] == data, f'Would alter v13: {p}'
            return
        if p in self.additions:
            assert self.additions[p] == data, f'Conflicting repairs: {p}'
            return
        self.additions[p] = data
        self.provenance[p] = source

    def historical_assets(self, version):
        # Foundation artwork takes precedence over original historical artwork.
        return self.packs['vanilla'] | self.packs[version] | self.packs['base']

    def register_sprite(self, key):
        if key in self.stack.sprite_map:
            return
        self.atlas_sources.add(key)
        p = 'assets/minecraft/atlases/items.json'
        assert p not in self.packs['base']
        self.additions[p] = encoded({'sources': [{'type': 'minecraft:single', 'resource': k} for k in sorted(self.atlas_sources)]})
        self.provenance[p] = {'distribution': 'client', 'operation': 'register existing unused sprites without copying PNGs'}

    def signature(self, key, assets, seen=()):
        """Compare geometry/display/material semantics, not similar filenames."""
        key = norm(key)
        if key in ('minecraft:builtin/generated', 'minecraft:builtin/entity'):
            return {'builtin': key}
        assert key not in seen, key
        p = path(key, 'models')
        if p not in assets:
            return {'missing-model': key}
        obj = json.loads(assets[p])
        if 'parent' in obj:
            obj['parent'] = self.signature(obj['parent'], assets, (*seen, key))
        for binding, value in obj.get('textures', {}).items():
            if not isinstance(value, str) or value.startswith('#'):
                continue
            tp = path(value, 'textures')
            if tp in assets:
                obj['textures'][binding] = {'sha256': sha256(assets[tp]).hexdigest(),
                                            'metadata': assets.get(tp + '.mcmeta', b'').decode()}
            else:
                # Keep exact native generated-atlas identifiers (e.g. trims).
                obj['textures'][binding] = {'sprite': norm(value)}
        return obj

    def texture(self, key, version):
        if key.startswith('#'):
            return key
        key = norm(key)
        p = path(key, 'textures')
        historical = self.historical_assets(version)
        if p not in historical:
            if key in self.stack.sprite_map:
                return key
            raise ValueError(f'Unrecoverable texture {version}: {key}')
        data = historical[p]
        metadata = historical.get(p + '.mcmeta', b'')
        if p in self.stack.assets and self.stack.assets[p][1] == data:
            return key
        existing = self.pngs.get((sha256(data).hexdigest(), metadata))
        if existing:
            _, ns, _, tail = existing.split('/', 3)
            target = ns + ':' + tail[:-4]
            self.register_sprite(target)
            return target
        # Namespace prevents restored historical files from overriding native/current resources.
        target = 'foundation_compat:' + key.split(':', 1)[1]
        tp = path(target, 'textures')
        self.add(tp, data, {'distribution': version, 'path': p, 'operation': 'exact historical bytes'})
        if metadata:
            self.add(tp + '.mcmeta', metadata, {'distribution': version, 'path': p + '.mcmeta'})
        self.pngs[(sha256(data).hexdigest(), metadata)] = tp
        return target

    def model(self, key, version):
        key = norm(key)
        if (version, key) in self.cache:
            return self.cache[version, key]
        p = path(key, 'models')
        historical = self.historical_assets(version)
        effective = {n: b for n, (_, b) in self.stack.assets.items()}
        # Prefer canonical current route; native fallbacks remain native when equivalent.
        for target in dict.fromkeys((candidate(key), key)):
            if path(target, 'models') in effective and self.signature(key, historical) == self.signature(target, effective):
                self.cache[version, key] = target
                self.model_routes.append({'historical': key, 'distribution': version, 'target': target, 'reason': 'identical geometry, display and texture payloads'})
                return target
        if key in ('minecraft:builtin/generated', 'minecraft:builtin/entity'):
            return key
        if key in ('minecraft:item/music_disc_elegy_of_the_abbey', 'minecraft:item/music_disc_crete', 'minecraft:item/music_disc_malachite') and version == 'history':
            # 1.12.1 references a nonexistent sprite. The exact same named official
            # 1.12.3 model supplies the publisher's recovered artwork.
            target = candidate(key)
            assert not self.stack.resolve(target.replace(':item/', ':'))['errors']
            self.cache[version, key] = target
            self.model_routes.append({'historical': key, 'distribution': version, 'target': target, 'reason': 'official successor repairs missing 1.12.1 sprite'})
            return target
        if p not in historical:
            raise ValueError(f'Unrecoverable model {version}: {key}')
        obj = deepcopy(json.loads(historical[p]))
        target = 'foundation_compat:' + key.split(':', 1)[1]
        self.cache[version, key] = target
        if 'parent' in obj:
            obj['parent'] = self.model(obj['parent'], version)
        for binding, value in obj.get('textures', {}).items():
            assert isinstance(value, str), (p, value)
            obj['textures'][binding] = self.texture(value, version)
        self.add(path(target, 'models'), encoded(obj), {'distribution': version, 'path': p, 'operation': 'preserved historical model; dependency references only'})
        self.model_routes.append({'historical': key, 'distribution': version, 'target': target, 'reason': 'distinct historical model/material; restored original chain'})
        return target

    def definition(self, key, version):
        p = path(key, 'items')
        obj = json.loads(self.packs[version][p])
        def rewrite(value):
            if isinstance(value, dict):
                typ = value.get('type', '').removeprefix('minecraft:')
                field = 'base' if typ == 'special' else 'model' if typ == 'model' else None
                if field:
                    value[field] = self.model(value[field], version)
                for child in value.values():
                    rewrite(child)
            elif isinstance(value, list):
                for child in value:
                    rewrite(child)
        rewrite(obj)
        self.add(p, encoded(obj), {'distribution': version, 'path': p, 'operation': 'all selectors and tints preserved; model leaves only'})

    def dormant(self, key):
        tail = key.split(':', 1)[1]
        p = path('minecraft:item/' + tail, 'models')
        version = 'old' if p in self.packs['old'] else 'history'
        obj = json.loads(self.packs[version][p])
        # The publisher retained the actual dandelion sprite at unused/.
        if tail == 'dandelion_classic':
            obj['textures']['layer0'] = 'matcha:unused/dandelion_classic'
            self.register_sprite('matcha:unused/dandelion_classic')
        else:
            obj['textures'] = {k: self.texture(v, version) for k, v in obj.get('textures', {}).items()}
        if 'parent' in obj:
            obj['parent'] = self.model(obj['parent'], version)
        self.add(path('matcha:item/' + tail, 'models'), encoded(obj), {'distribution': version, 'path': p, 'operation': 'restore declared dormant model from original; reuse available textures'})


def build(packs, stack, base_path, output):
    repair = Repair(packs, stack)
    for group, version in [('legacy', 'old'), ('historical', 'history'), ('icon', 'old')]:
        for key in CONTRACT['groups'][group]:
            repair.definition(key, version)
    recoverable = ('amnestic', 'cold_freshwater', 'cold_saltwater', 'dandelion_classic',
                   'electrum_horse_armor', 'pumpkin_slice', 'tropical_freshwater', 'warm_saltwater')
    for tail in recoverable:
        repair.dormant('matcha:' + tail)
    # Also restore recoverable dormant historical definitions, even when no
    # stack producer put them in the audit's 816-root data catalog. Never replace
    # a native/current definition merely because history used the same key.
    stack.add('v14-repairs', repair.additions)
    stack.sprites()
    for version in ('old', 'history'):
        for p in sorted(packs[version]):
            if not (p.startswith('assets/') and '/items/' in p and p.endswith('.json')):
                continue
            if p in stack.assets or p in repair.additions:
                continue
            _, ns, _, tail = p.split('/', 3)
            key = ns + ':' + tail[:-5]
            snapshot = deepcopy((repair.additions, repair.provenance, repair.model_routes, repair.cache, repair.pngs, repair.atlas_sources))
            try:
                repair.definition(key, version)
                repair.unresolved.pop(key, None)
            except ValueError as exc:
                repair.additions, repair.provenance, repair.model_routes, repair.cache, repair.pngs, repair.atlas_sources = snapshot
                repair.unresolved[key] = str(exc)
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(base_path) as base, ZipFile(output, 'w') as result:
        for entry in base.infolist():
            data = base.read(entry)
            if entry.filename == 'pack.mcmeta':
                meta = json.loads(data)
                meta['pack']['description'] = 'Foundation v14'
                data = encoded(meta)
            result.writestr(copy(entry), data)
        for p, data in sorted(repair.additions.items()):
            entry = ZipInfo(p, (2026, 11, 28, 0, 0, 0))
            entry.compress_type = ZIP_DEFLATED
            entry.external_attr = 0o100644 << 16
            result.writestr(entry, data)
    with ZipFile(output) as result, ZipFile(base_path) as base:
        assert result.testzip() is None
        assert set(result.namelist()) == set(base.namelist()) | repair.additions.keys()
        assert all(result.read(n) == base.read(n) for n in base.namelist() if n != 'pack.mcmeta')
    return repair


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    arguments(parser)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    packs, hashes, stack, _, _ = load(args)
    repair = build(packs, stack, args.root / 'resourcepacks/foundation/artifacts/Foundation v13.zip', args.output)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_bytes(encoded({'inputs': hashes, 'added': repair.provenance, 'model_routes': repair.model_routes, 'unresolved_historical_definitions': repair.unresolved,
                                     'artifact': {'filename': args.output.name, 'sha256': sha256(args.output.read_bytes()).hexdigest()}}))
    print(json.dumps({'added': len(repair.additions), 'pngs': sum(p.endswith('.png') for p in repair.additions),
                      'artifact_sha256': sha256(args.output.read_bytes()).hexdigest()}))


if __name__ == '__main__':
    main()

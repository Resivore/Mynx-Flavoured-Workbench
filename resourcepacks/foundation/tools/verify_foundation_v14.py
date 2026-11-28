"""Validate the complete derived Matcha catalog before/after Foundation v14.

Uses standard-library PNG integrity checks. Emits a compact durable report plus a
full catalog with sources, branches, dependency hashes and winning providers.
This is static resource resolution, not native client loading or runtime testing.
"""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import struct
import zlib
from asset_resolution import path
from build_foundation_v14 import encoded
from matcha_catalog import derive
from matcha_inputs import arguments, load, archive, CONTRACT

UNRECOVERABLE = {'matcha:' + name for name in (
    'buttered_apple', 'deep_dark', 'raw_curry', 'raw_green_curry', 'raw_paneer_makhani', 'raw_ramen')}


def verify_png(payload):
    assert payload[:8] == b'\x89PNG\r\n\x1a\n'
    position, compressed, tags = 8, b'', []
    while position < len(payload):
        length = int.from_bytes(payload[position:position + 4], 'big')
        tag = payload[position + 4:position + 8]
        data = payload[position + 8:position + 8 + length]
        crc = int.from_bytes(payload[position + 8 + length:position + 12 + length], 'big')
        assert zlib.crc32(tag + data) == crc
        tags.append(tag)
        if tag == b'IHDR':
            width, height, depth, color, compression, filtering, interlace = struct.unpack('>IIBBBBB', data)
            assert width > 0 and height > 0 and compression == filtering == 0
        if tag == b'IDAT':
            compressed += data
        position += 12 + length
        if tag == b'IEND':
            break
    assert position <= len(payload) and tags[0] == b'IHDR' and tags[-1] == b'IEND'
    trailing_bytes = len(payload) - position
    raw = zlib.decompress(compressed)
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color]
    passes = [(0, 0, 1, 1)] if interlace == 0 else [(0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4), (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2)]
    assert interlace in (0, 1)
    offset = 0
    for x, y, dx, dy in passes:
        w, h = max(0, (width - x + dx - 1) // dx), max(0, (height - y + dy - 1) // dy)
        if not w or not h:
            continue
        stride = (w * channels * depth + 7) // 8 + 1
        for _ in range(h):
            assert raw[offset] <= 4
            offset += stride
    assert offset == len(raw)
    return trailing_bytes


def selector_contract(obj):
    obj = deepcopy(obj)
    def visit(value):
        if isinstance(value, dict):
            typ = value.get('type', '').removeprefix('minecraft:')
            if typ in ('model', 'special'):
                value['base' if typ == 'special' else 'model'] = '<model-reference>'
            for child in value.values():
                visit(child)
        elif isinstance(value, list):
            for child in value:
                visit(child)
    visit(obj)
    return obj


def shear_leaf(obj, damage):
    while obj['type'] == 'minecraft:condition':
        assert obj['property'] == 'minecraft:component'
        assert obj['predicate'] == 'minecraft:damage'
        bounds = obj['value']['damage']
        obj = obj['on_true' if bounds['min'] <= damage <= bounds['max'] else 'on_false']
    assert obj['type'] == 'minecraft:model'
    return obj['model']


def verify(args):
    packs, inputs, stack, data, jars = load(args)
    catalog, parse_errors = derive(data, [('1.12', 'legacy', packs['old']),
                                         ('1.12.1', 'historical', packs['history']),
                                         ('1.12.3', 'historical', packs['data123'])])
    assert len(catalog) >= 816, len(catalog)
    assert parse_errors == [dict(source='data/minecraft/loot_table/advancement/custom/root.json',
                                 provider='1.12', scope='legacy',
                                 error='Expecting value: line 1 column 1 (char 0)')], parse_errors
    roots = set(catalog)
    for source in ('client', 'base', 'old', 'history'):
        for p in packs[source]:
            if p.startswith('assets/') and '/items/' in p and p.endswith('.json'):
                _, ns, _, tail = p.split('/', 3)
                roots.add(ns + ':' + tail[:-5])
    before = {key: stack.resolve(key) for key in sorted(roots)}
    assert not stack.atlas_errors, stack.atlas_errors
    final, digest = archive(args.pack)
    added = sorted(final.keys() - packs['base'].keys())
    deleted = sorted(packs['base'].keys() - final.keys())
    changed = sorted(p for p in final.keys() & packs['base'].keys() if final[p] != packs['base'][p])
    assert not deleted and changed == ['pack.mcmeta'], (deleted, changed)
    assert json.loads(final['pack.mcmeta'])['pack']['description'] == 'Foundation v14'
    stack.add('foundation-v14', final)
    stack.sprites()
    assert not stack.atlas_errors, stack.atlas_errors
    after = {key: stack.resolve(key) for key in sorted(roots)}
    groups = {}
    for group, keys in CONTRACT['groups'].items():
        groups[group] = {'count': len(keys), 'before_failed': sum(bool(before[k]['errors']) for k in keys),
                         'after_failed': sum(bool(after[k]['errors']) for k in keys)}
    for group in ('legacy', 'historical', 'icon'):
        assert groups[group]['before_failed'] == groups[group]['count']
        assert groups[group]['after_failed'] == 0, (group, {k: after[k]['errors'] for k in CONTRACT['groups'][group] if after[k]['errors']})
    remaining = {k for k in roots if after[k]['errors']}
    historical_unrecoverable = {'minecraft:' + k.split(':')[1] for k in UNRECOVERABLE if k != 'matcha:deep_dark'}
    historical_unrecoverable |= {'minecraft:' + name for name in ('lyre', 'titanium_dolabra', 'titanium_mattock', 'titanium_reinforced_bow')}
    expected = UNRECOVERABLE | historical_unrecoverable | set(CONTRACT['groups']['orphan']) | set(CONTRACT['groups']['predicate'])
    assert remaining == expected, {k: after[k]['errors'] for k in remaining ^ expected}
    assert all(not after[k]['errors'] for k in roots if not before[k]['errors'])
    # All non-reference selector fields, including tint/equipment/animation
    # conditions and thresholds, must equal the historical distribution.
    for group, version in [('legacy', 'old'), ('historical', 'history'), ('icon', 'old')]:
        for key in CONTRACT['groups'][group]:
            p = path(key, 'items')
            assert selector_contract(json.loads(final[p])) == selector_contract(json.loads(packs[version][p])), key
    focus = {}
    for namespace in ('minecraft', 'matcha'):
        key = namespace + ':copper_shears'
        obj = stack.json(path(key, 'items'))['model']
        states = {str(d): shear_leaf(obj, d) for d in (0, 60, 61, 120, 121, 180, 181, 299, 300, 999, 1000)}
        assert list(states.values()) == ['matcha:item/copper_shears'] * 2 + ['matcha:item/copper_shears_exposed'] * 2 + ['matcha:item/copper_shears_weathered'] * 2 + ['matcha:item/copper_shears_oxidized'] * 4 + ['matcha:item/copper_shears']
        focus[key] = {'damage_boundaries': states, 'errors': after[key]['errors']}
        key = namespace + ':beacon_kindling'
        assert stack.json(path(key, 'items'))['model']['model'] == 'matcha:item/beacon_kindling'
        focus[key] = after[key]
    # Decode/verify each reachable physical PNG and its metadata. Generated trim
    # sprites contribute all source/palette dependencies to this set.
    pngs = {r['path'] for result in after.values() for r in result['trace'] if r['path'].endswith('.png')}
    png_notes = []
    for p in sorted(pngs):
        if p not in stack.assets:
            continue  # Only the explicitly enumerated dormant defects may lack assets.
        payload = stack.assets[p][1]
        try:
            trailing_bytes = verify_png(payload)
            if trailing_bytes:
                png_notes.append({'path': p, 'provider': stack.assets[p][0], 'bytes_after_IEND': trailing_bytes})
        except Exception as exc:
            raise AssertionError(f'Invalid PNG: {p}: {exc}') from exc
        if p + '.mcmeta' in stack.assets:
            json.loads(stack.assets[p + '.mcmeta'][1])
    # Added PNGs must be exact source bytes and not duplicates of existing PNGs.
    original_pngs = {sha256(b).hexdigest() for source in ('old', 'history') for p, b in packs[source].items() if p.endswith('.png')}
    prior_pngs = {sha256(b).hexdigest() for source in ('vanilla', 'client', 'base') for p, b in packs[source].items() if p.endswith('.png')}
    new_png_hashes = [sha256(final[p]).hexdigest() for p in added if p.endswith('.png')]
    assert all(h in original_pngs and h not in prior_pngs for h in new_png_hashes)
    assert len(new_png_hashes) == len(set(new_png_hashes))
    # Actual effective producer evidence, including JSON, functions and NBT.
    acquisition = {}
    for tail in ('copper_shears', 'beacon_kindling'):
        key = 'matcha:' + tail
        p = f'data/matcha/recipe/crafting/{tail}.json'
        provider, raw = data[p]
        assert json.loads(raw)['result']['components']['minecraft:item_model'] == key
        assert not [r for r in catalog['minecraft:' + tail] if r['scope'] in ('current', 'java')]
        acquisition[key] = {'recipe_provider': provider, 'recipe_sha256': sha256(raw).hexdigest(),
                            'current_references': [r for r in catalog[key] if r['scope'] in ('current', 'java')]}
    fixture = json.loads(jars['enderscape-integration']['enderscape_integration/beacon_kindling.json'])
    assert fixture['components']['minecraft:item_model'] == 'matcha:beacon_kindling'
    acquisition['enderscape_jei_kindling_fixture'] = fixture
    corrected = sorted(k for k in roots if before[k]['errors'] and not after[k]['errors'])
    report = {'kind': 'static-resource-resolution', 'runtime': 'NOT_TESTED',
              'artifact': {'filename': args.pack.name, 'sha256': digest, 'bytes': args.pack.stat().st_size},
              'inputs': inputs, 'audit_contract': CONTRACT, 'groups': groups,
              'catalog_roots': len(catalog), 'all_roots': len(roots),
              'official_client_definitions': sum('/items/' in p and p.endswith('.json') for p in packs['client']),
              'before_failed': sum(bool(v['errors']) for v in before.values()),
              'after_failed': len(remaining), 'corrected_identities': corrected,
              'remaining': {k: after[k]['errors'] for k in sorted(remaining)},
              'pngs_verified': len(pngs), 'png_notes': png_notes, 'parse_exceptions': parse_errors,
              'focus': focus, 'acquisition': acquisition,
              'archive_diff': {'preserved_members': len(packs['base']) - len(changed), 'deleted': deleted,
                               'changed': [{'path': p, 'before_sha256': sha256(packs['base'][p]).hexdigest(), 'after_sha256': sha256(final[p]).hexdigest()} for p in changed],
                               'added': [{'path': p, 'sha256': sha256(final[p]).hexdigest()} for p in added]}}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_bytes(encoded(report))
    args.catalog.parent.mkdir(parents=True, exist_ok=True)
    args.catalog.write_bytes(encoded({k: {'sources': catalog.get(k, []), 'before': before[k], 'after': after[k]} for k in sorted(roots)}))
    print(json.dumps({k: report[k] for k in ('catalog_roots', 'all_roots', 'before_failed', 'after_failed', 'pngs_verified', 'groups')}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    arguments(parser)
    parser.add_argument('--pack', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--catalog', type=Path, required=True)
    verify(parser.parse_args())

"""Negative fixtures for defects the old existence-only migration check missed."""
import json
import unittest
from asset_resolution import AssetStack, path
from verify_foundation_v14 import selector_contract


def blob(obj):
    return json.dumps(obj).encode()


class AssetResolutionTest(unittest.TestCase):
    def setUp(self):
        self.stack = AssetStack()
        self.files = {
            'assets/minecraft/atlases/items.json': blob({'sources': [{'type': 'minecraft:directory', 'source': 'item', 'prefix': 'item/'}]}),
            path('test:root', 'items'): blob({'model': {'type': 'minecraft:model', 'model': 'test:item/child'}}),
            path('test:item/parent', 'models'): blob({'textures': {'side': '#material'}, 'elements': [{'faces': {'north': {'texture': '#side'}}}]}),
            path('test:item/child', 'models'): blob({'parent': 'test:item/parent', 'textures': {'material': 'test:item/texture'}}),
            path('test:item/texture', 'textures'): b'fixture texture existence',
        }

    def resolve(self, extra=None):
        self.stack.add('base', self.files)
        if extra:
            self.stack.add('higher-priority', extra)
        self.stack.sprites()
        return self.stack.resolve('test:root')

    def test_inherited_binding_resolves_at_child(self):
        self.assertEqual(self.resolve()['errors'], [])

    def test_missing_inherited_variable_is_rejected(self):
        self.files[path('test:item/child', 'models')] = blob({'parent': 'test:item/parent'})
        self.assertEqual(self.resolve()['errors'][0][0], 'texture-variable')

    def test_missing_parent_is_rejected(self):
        del self.files[path('test:item/parent', 'models')]
        self.assertIn('model', [e[0] for e in self.resolve()['errors']])

    def test_parent_cycle_is_rejected(self):
        self.files[path('test:item/parent', 'models')] = blob({'parent': 'test:item/child'})
        self.assertEqual(self.resolve()['errors'][0][0], 'parent-cycle')

    def test_high_priority_model_replaces_lower_one(self):
        result = self.resolve({path('test:item/child', 'models'): blob({'parent': 'test:item/parent', 'textures': {'material': 'test:item/absent'}})})
        self.assertEqual(result['errors'][0][0], 'sprite')
        self.assertEqual(result['errors'][0][-1], 'higher-priority')

    def test_every_conditional_branch_is_checked(self):
        leaf = {'type': 'minecraft:model', 'model': 'test:item/child'}
        self.files[path('test:root', 'items')] = blob({'model': {
            'type': 'minecraft:condition', 'property': 'minecraft:damaged', 'on_true': leaf,
            'on_false': {'type': 'minecraft:select', 'property': 'minecraft:display_context',
                         'cases': [{'when': 'gui', 'model': leaf}],
                         'fallback': {'type': 'minecraft:range_dispatch', 'property': 'minecraft:damage',
                                      'entries': [{'threshold': 0.5, 'model': leaf}],
                                      'fallback': {'type': 'minecraft:model', 'model': 'test:item/missing'}}}}})
        self.assertEqual(self.resolve()['errors'][0][1], 'test:item/missing')

    def test_native_generated_and_explicit_empty_are_valid(self):
        self.files[path('test:root', 'items')] = blob({'model': {'type': 'minecraft:composite', 'models': [
            {'type': 'minecraft:empty'}, {'type': 'minecraft:model', 'model': 'test:item/empty'},
            {'type': 'minecraft:model', 'model': 'test:item/generated'}]}})
        self.files[path('test:item/empty', 'models')] = blob({'elements': []})
        self.files[path('test:item/generated', 'models')] = blob({'parent': 'minecraft:builtin/generated', 'textures': {'layer0': 'test:item/texture'}})
        self.assertEqual(self.resolve()['errors'], [])

    def test_invisible_name_does_not_waive_missing_model(self):
        self.files[path('test:root', 'items')] = blob({'model': {'type': 'minecraft:model', 'model': 'test:invisible'}})
        self.assertEqual(self.resolve()['errors'][0][0], 'model')

    def test_atlas_single_source_adds_existing_unused_texture(self):
        self.files[path('test:item/child', 'models')] = blob({'parent': 'test:item/parent', 'textures': {'material': 'test:unused/texture'}})
        self.files[path('test:unused/texture', 'textures')] = b'original'
        self.assertEqual(self.resolve()['errors'][0][0], 'sprite')
        self.stack.add('atlas-fix', {'assets/minecraft/atlases/items.json': blob({'sources': [{'type': 'minecraft:single', 'resource': 'test:unused/texture'}]})})
        self.stack.sprites()
        self.assertEqual(self.stack.resolve('test:root')['errors'], [])

    def test_palette_inputs_are_required(self):
        self.files['assets/minecraft/atlases/blocks.json'] = blob({'sources': [{'type': 'minecraft:paletted_permutations', 'textures': ['test:item/texture'], 'palette_key': 'test:palette', 'permutations': {'gold': 'test:gold'}}]})
        self.resolve()
        self.assertEqual(len(self.stack.atlas_errors), 2)

    def test_resource_filter_removes_lower_asset(self):
        result = self.resolve({'pack.mcmeta': blob({'filter': {'block': [{'namespace': 'test', 'path': 'models/item/parent.json'}]}})})
        self.assertEqual(result['errors'][0][0], 'model')

    def test_unknown_item_type_fails_closed(self):
        self.files[path('test:root', 'items')] = blob({'model': {'type': 'future:unknown'}})
        self.assertEqual(self.resolve()['errors'][0][0], 'unsupported-item-type')

    def test_selector_comparison_keeps_predicates_and_tints(self):
        before = {'model': {'type': 'minecraft:condition', 'predicate': 'minecraft:damage', 'value': {'damage': {'max': 60}}, 'on_true': {'type': 'minecraft:model', 'model': 'minecraft:item/tool', 'tints': [{'type': 'minecraft:dye', 'default': 123}]}, 'on_false': {'type': 'minecraft:empty'}}}
        after = json.loads(json.dumps(before))
        after['model']['on_true']['model'] = 'matcha:item/tool'
        self.assertEqual(selector_contract(before), selector_contract(after))
        after['model']['value']['damage']['max'] = 59
        self.assertNotEqual(selector_contract(before), selector_contract(after))


if __name__ == '__main__':
    unittest.main()

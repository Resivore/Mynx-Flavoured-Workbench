"""Read immutable distribution inputs and retained canonical artifacts, never profiles."""
import json
import re
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
from asset_resolution import AssetStack

ROOT = Path(__file__).resolve().parents[3]
CONTRACT = json.loads(Path(__file__).with_name('matcha_asset_contract.json').read_bytes())
PINS = {
    'data': '966843d0aeb3860479721ef34791a631e62bc225fdaa918dd2ad90c49977e5b4',
    'data123': 'd2f32a5f6a0f0cea8cc14ab7d4a06a5d5c3acadb8d39e2998a71630eeaad32fd',
    'old': '6209783021c358044abedabacee471faff5bd4080437d4e3b5e51963f1804248',
    'history': '853069915909f7a8ade6a4476bea65e93f4b8d1bd33221939397c48f15b48325',
    'preview': '39caf330895281becda4b9d67257ae721bcf8a86bc4791316012ce3845cc840e',
    'client': '6b76122a3db1f299816efb3627e5a28f7f121a4edbd33e4de19ca9427955a8b7',
    'base': 'fbdf6df9962cf99b0f806f1be2974b16753efdb83687045c531c8e90a0791478',
}
KNOWN_UNAVAILABLE = {
    'matcha-noxious-redstone': '31e6f1fae99bfc787ed91fabc33e8b7cf258f1deda4dbe0f000e693eae3d7c3d',
    'radial-slot-cycler': '3fe7e539eaafda97ab5a5a301544b25563f896fee354b729607074f404bdbc21',
}


def archive(p, expected=None):
    digest = sha256(p.read_bytes()).hexdigest()
    if expected and digest != expected:
        raise ValueError(f'Input hash mismatch: {p}: {digest}')
    with ZipFile(p) as z:
        assert z.testzip() is None, p
        assert len(z.namelist()) == len(set(z.namelist())), p
        return {n: z.read(n) for n in z.namelist() if not n.endswith('/')}, digest


def data_overlay(data, label, files, prefix=''):
    metadata = json.loads(files.get(prefix + 'pack.mcmeta', b'{}'))
    for rule in metadata.get('filter', {}).get('block', []):
        for p in list(data):
            _, namespace, tail = p.split('/', 2)
            if re.fullmatch(rule.get('namespace', '.*'), namespace) and re.fullmatch(rule.get('path', '.*'), tail):
                del data[p]
    for p, b in files.items():
        if p.startswith(prefix + 'data/') and p.endswith(('.json', '.mcfunction', '.nbt')):
            data[p[len(prefix):]] = (label, b)


def arguments(parser):
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--inputs', type=Path, required=True,
                        help='Directory containing the official 1.12.1, 1.12.2 pre, 1.12.3 RP/DP archives')
    parser.add_argument('--vanilla', type=Path, required=True, help='Native 26.2 client JAR from build cache')


def load(args):
    root = args.root.resolve()
    paths = {
        'old': root / 'originals/resourcepacks/Matcha_Flavoured_1_12.zip',
        'history': args.inputs / 'Matcha_Flavoured_1_12_1.zip',
        'preview': args.inputs / 'Matcha_RP_1_12_2_pre.zip',
        'client': args.inputs / 'MF_RP_1_12_3_26_2.zip',
        'data123': args.inputs / 'MF_DP_1_12_3_26_2.zip',
        'base': root / 'resourcepacks/foundation/artifacts/Foundation v13.zip',
        'vanilla': args.vanilla,
        'data': root / 'projects/matcha-flavoured-data/upstream/MF_1_12_5_26_2.zip',
    }
    packs, hashes = {}, {}
    for label, p in paths.items():
        packs[label], digest = archive(p, PINS.get(label))
        hashes[label] = {'filename': p.name, 'sha256': digest}
    assert json.loads(packs['vanilla']['version.json'])['id'] == '26.2'
    stack, data = AssetStack(), {}
    stack.add('vanilla', packs['vanilla'])
    data_overlay(data, 'upstream', packs['data'])
    jars = {}
    for manifest in sorted((root / 'projects').glob('*/WORKBENCH_STATUS.json')):
        current = json.loads(manifest.read_bytes())['state']['releases']['current']
        if not current:
            continue
        p = manifest.parent / 'artifacts' / current['artifact']['filename']
        if p.suffix != '.jar':
            continue
        if not p.exists():
            assert KNOWN_UNAVAILABLE.get(manifest.parent.name) == current['artifact']['sha256'], f'New missing canonical artifact: {p}'
            hashes[manifest.parent.name] = {'filename': p.name, 'unavailable': True,
                                          'expected_sha256': current['artifact']['sha256']}
            continue
        files, digest = archive(p, current['artifact']['sha256'])
        label = manifest.parent.name
        hashes[label] = {'filename': p.name, 'sha256': digest, 'canary': current['canary']}
        jars[label] = files
        stack.add(label, files)
        data_overlay(data, label, files)
    for p in sorted((root / 'originals/mods').glob('*.jar')):
        if p.stem.startswith(('enderscape-', 'InventoryParticles-')):
            files, digest = archive(p)
            stack.add(p.name, files)
            hashes[p.name] = {'filename': p.name, 'sha256': digest}
    overlays = [
        ('matcha-flavoured-data', 'advancement_repairs'),
        ('coal-consolidation', 'coal_recipes'),
        ('enderscape-integration', 'enderscape_integration'),
        ('matcha-heart-death-compat', 'heart_progression'),
        ('mynx-matcha-trade-tweaks', 'mynx_matcha_trade_tweaks'),
        ('matcha-vanilla-village-restoration', 'vanilla_villages'),
    ]
    for label, folder in overlays:
        data_overlay(data, label, jars[label], f'resourcepacks/{folder}/')
    provider = jars['matcha-flavoured-data']
    prefix = 'resourcepacks/matcha_flavoured_1_12_5/'
    assert all(provider[prefix + p] == b for p, b in packs['data'].items())
    stack.add('client', packs['client'])
    stack.add('foundation-v13', packs['base'])
    stack.sprites()
    return packs, hashes, stack, data, jars

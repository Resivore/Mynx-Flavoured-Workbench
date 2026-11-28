"""Stage hash-verified private compile/test providers; never package their code."""
import argparse, hashlib, pathlib, zipfile
p=argparse.ArgumentParser();p.add_argument('--betterdays',type=pathlib.Path,required=True);p.add_argument('--xaero',type=pathlib.Path,required=True);a=p.parse_args()
out=pathlib.Path(__file__).resolve().parents[1]/'test-builds/private/reference';out.mkdir(parents=True,exist_ok=True)
for source,name,expected,nested,target in [
 (a.betterdays,'betterdays.jar','58441a6be44ebce67c8054f0fe9017a381ed6dc36ae199ab0acbf20615de275f','META-INF/jars/whitenoise-26.2-fabric-2.2.1.jar','whitenoise.jar'),
 (a.xaero,'xaerominimap.jar','69284892d2eb853c9aefa85a4c9b74232c322da00207994c67ab8aeed8a64048','META-INF/jars/xaerolib-fabric-26.2-1.7.1.jar','xaerolib.jar')]:
 data=source.read_bytes();assert hashlib.sha256(data).hexdigest()==expected,source
 (out/name).write_bytes(data)
 with zipfile.ZipFile(source) as z:(out/target).write_bytes(z.read(nested))
 print(name,expected)

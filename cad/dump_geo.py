"""Write the layout constants of elevsim/geometry.py to cad/geo.json for cad/machine.py."""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
from elevsim import geometry as GEO

out = {k: (list(v) if isinstance(v, tuple) else v) for k, v in vars(GEO).items()
       if k.isupper() and isinstance(v, (int, float, tuple)) and all(isinstance(a, (int, float)) for a in (v if isinstance(v, tuple) else [v]))}
json.dump(out, open(os.path.join(HERE, "geo.json"), "w"), indent=1, sort_keys=True)
print(len(out), "constants")

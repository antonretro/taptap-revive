import xml.etree.ElementTree as ET
import json

path = r'C:\Users\Anthony\Documents\01_Video_and_Media_Production\Show\Skating - Vince Guaraldi.xsq'
tree = ET.parse(path)
root = tree.getroot()

models_with_effects = {}
for elem in root.findall('.//Element'):
    if elem.attrib.get('type') == 'model':
        name = elem.attrib.get('name')
        effects = []
        for eff in elem.findall('.//Effect'):
            effects.append({
                'name': eff.attrib.get('name'),
                'start': int(eff.attrib.get('startTime', 0)),
                'end': int(eff.attrib.get('endTime', 0)),
                'palette': eff.attrib.get('palette')
            })
        if effects:
            models_with_effects[name] = effects

print(f"Models with sequenced effects: {list(models_with_effects.keys())}")
for m, effs in models_with_effects.items():
    print(f"  - {m}: {len(effs)} effects (from {effs[0]['start']}ms to {effs[-1]['end']}ms)")

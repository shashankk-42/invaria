from collections import Counter
from decimal import Decimal
from pathlib import Path
import re
from zipfile import ZipFile
from lxml import etree as E

out = Path('output/invaria-publication')
source = out / 'Invaria_Research_Paper_Draft.docx'
target = out / 'Invaria_Research_Paper_Corrected.docx'
pattern = re.compile(r'^(-?\d+(?:\.\d+)?)pt$')
w = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
changes = Counter()

with ZipFile(source) as original, ZipFile(target, 'w') as corrected:
    for item in original.infolist():
        data = original.read(item.filename)
        if item.filename.startswith('word/') and item.filename.endswith('.xml'):
            root = E.fromstring(data)
            changed = False
            for node in root.iter():
                for key, value in list(node.attrib.items()):
                    match = pattern.fullmatch(value) if key.startswith(w) else None
                    if not match:
                        continue
                    points = Decimal(match[1])
                    if node.tag == w+'spacing' and key == w+'line' and node.get(w+'lineRule') in (None,'auto'):
                        if item.filename == 'word/document.xml' and points == Decimal('13.80'):
                            paragraph = node.getparent().getparent()
                            starts = ''.join(paragraph.itertext()).lstrip()
                            points = Decimal('10.8') if re.match(r'^\[\d+\]', starts) else Decimal('13.2')
                        node.set(w+'lineRule', 'exact')
                    node.set(key,str(int(points * 20)))
                    changed = True
                    changes[item.filename] += 1
            if changed:
                data = E.tostring(root, encoding='UTF-8', xml_declaration=True, standalone=True)
        corrected.writestr(item, data)
print(dict(changes))

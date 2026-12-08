import fitz
from pathlib import Path
from PIL import Image,ImageDraw
base=Path(__file__).parent
for f in sorted(base.glob("*.pdf")):
    if not f.stem.startswith("Invaria"): continue
    doc=fitz.open(f)
    prefix="pat" if "Patent" in f.stem else "paper"
    for start in range(0,len(doc),3):
        montage=Image.new("RGB",(1440,650),"#dbe2e7")
        dr=ImageDraw.Draw(montage)
        for j,p in enumerate(doc[start:start+3]):
            matrix=fitz.Matrix(.71,.71)
            pix=p.get_pixmap(matrix=matrix,alpha=False)
            montage.paste(Image.frombytes("RGB",(pix.width,pix.height),pix.samples),(j*480+18,30))
            dr.text((j*480+18,10),f"Page {p.number+1}",fill="black")
            p.get_pixmap(matrix=fitz.Matrix(1.25,1.25),alpha=False).save(base/f"{prefix}-page-{p.number+1}.png")
            text=" ".join(p.get_text().split())
            print(prefix,p.number+1,len(text),text[:100].encode("ascii","replace").decode(),"...",text[-100:].encode("ascii","replace").decode())
        montage.save(base/f"{prefix}-review-{start+1}.png")


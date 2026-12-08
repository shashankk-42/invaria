from pathlib import Path
import fitz
import re
from PIL import Image

base=Path(__file__).resolve().parent
for tag,file in [("author","Invaria_Research_Paper_Final.pdf"),("anon","Anonymous_Conference_Manuscript.pdf")]:
    doc=fitz.open(base/file)
    print(tag,len(doc),tuple(doc[0].rect),doc.metadata.get("author"))
    text=" ".join(" ".join(p.get_text().split()) for p in doc)
    assert len(doc)==7 if tag=="author" else 5<=len(doc)<=8
    for token in ["incorrect disappearances", "44", "20", "24", "16", "40", "53.97"]:
        assert token in text,token
    assert "[?]" not in text
    if tag=="anon":
        for token in ("shashank","omkar","pune","moholkar","pardeshi","@vit.edu","7ddce1c","github.com/shashank","Invaria"):
            assert token.lower() not in text.lower(),token
        assert not doc.metadata.get("author")
        assert round(doc[0].rect.width)==612 and round(doc[0].rect.height)==792
    for start in range(0,len(doc),3):
        spread=Image.new("RGB",(3*560,800),"#dbe2e7")
        for j,pg in enumerate(doc[start:start+3]):
            words=pg.get_text("words")
            assert len(words)>100
            assert all(-1<=w[0] and w[2]<=pg.rect.width+1 and -1<=w[1] and w[3]<=pg.rect.height+1 for w in words)
            print(pg.number+1,len(words),len(pg.get_images()),[l.strip() for l in pg.get_text().splitlines() if re.match(r'^(?:[IVX]+\. |REFERENCES|TABLE|Fig\.)',l)])
            pix=pg.get_pixmap(matrix=fitz.Matrix(.88,.88),alpha=False)
            spread.paste(Image.frombytes("RGB",(pix.width,pix.height),pix.samples),(j*560+10,10))
        spread.save(base/f"{tag}-{start+1}.png")


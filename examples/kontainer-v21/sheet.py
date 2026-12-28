from PIL import Image
from pathlib import Path
import sys
imgs=sorted(Path(sys.argv[1]).glob('*.png'));out=Image.new('RGB',(1200,225*((len(imgs)+2)//3)))
for i,p in enumerate(imgs):out.paste(Image.open(p).resize((400,225)),(i%3*400,i//3*225))
out.save(sys.argv[2],quality=94)

"""Generate periodic fractal clouds, the contact-shadow falloff and startup wordmark."""
from PIL import Image,ImageFont,ImageDraw
from scipy.ndimage import map_coordinates
import numpy as np
from pathlib import Path
out=Path(__file__).resolve().parents[1]/'game/textures'
rng=np.random.default_rng(59)
axis=np.mgrid[0:768,0:768]/768
noise=sum(map_coordinates(rng.normal(size=(n,n)),axis*n,order=3,mode='grid-wrap')*(5/n)**.62 for n in (5,10,20,40,80,160,320))
Image.fromarray(np.clip(128+noise*40,0,255).astype('uint8')).save(out/'cloud.png')
y,x=np.abs(np.mgrid[-1:1:256j,-1:1:128j])
a=np.exp(-np.maximum(x-.29,0)**2*9-np.maximum(y-.62,0)**2*29)
Image.fromarray(np.uint8(255*np.dstack([a*0,a*0,a*0,a]))).save(out/'shade.png')
im=Image.new('RGBA',(700,250)); d=ImageDraw.Draw(im)
def text(x,y,label,size,color):
 f=ImageFont.truetype(str(out.parent/'fonts/OpenSans-ExtraBold.ttf'),size); d.text((x,y),label,font=f,anchor='mm',fill=color)
text(350,104,'НЕВСКИЙ',96,'#ffffff')
text(350,188,'С А Н К Т - П Е Т Е Р Б У Р Г',19,'#62e3ed')
im.save(out/'splash.png')

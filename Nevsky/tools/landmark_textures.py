"""Generate seamless, multiscale wear for the masonry and patinated copper."""
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
root = Path(__file__).resolve().parents[1] / 'game' / 'world' / 'landmarks'
root.mkdir(exist_ok=True,parents=True)
rng = np.random.default_rng(1322)
size=512
def octave(s):
    f=gaussian_filter(rng.normal(size=(size,size)),s,mode='wrap')
    return (f-f.mean())/f.std()
def bake(arr,path):
    Image.fromarray(arr.clip(0,255).astype('uint8')).save(root/(path+'.png'),optimize=True)
pit=octave(.72)
grit=octave(0)
wear=octave(5)
bands=octave((28,2.1))
tarnish=octave(32)
washed=(bands*.4+wear*.64+tarnish*.63).clip(-2,1.58)
base=225+washed*9.5+grit*6+pit*7-((pit>1.3)*13)
bake(np.dstack((base+3,base,base-2.8*tarnish-4.1)), 'masonry')
height=pit*.64+grit*.44+wear*1.25+.8*bands
du,dv=(np.roll(height,-1,k)-np.roll(height,1,k) for k in [1,0])
bake(np.dstack((127-23*du,127+23*dv,253-8*(du**2+dv**2))), 'relief')
metal=207+tarnish*18+washed*12+bands*6+grit*4
bake(np.dstack((metal-6*bands-5,metal+6,metal)), 'verdigris')
# Facade glazing with shallow, soft reflected sky and elevations.
x,y=np.meshgrid(np.linspace(0,1,size,endpoint=False),np.linspace(0,1,size,endpoint=False))
walls=(.4+.22*np.sin(2*np.pi*(x*3+.75*tarnish*.005))>.51)
sky=(np.cos(2*np.pi*y)>.03+.55*walls)
glare=gaussian_filter((sky*79+walls*12).astype(float),3,mode='wrap')
bmp=138+glare+grit*3+12*washed+13*np.abs(np.sin(np.pi*x*7))
bake(np.dstack((bmp,bmp+6,bmp+15)), 'glazing')

# Soft clustered leaves: the cutout is concentrated in interstices. Alpha
# coverage is preserved at distance by the mip chain.
branches=octave(8.7)
leaves=octave(2.6)
forest=185+branches*23+leaves*29+grit*13+pit*13
opacity=194+branches*60+leaves*82+pit*13
bake(np.dstack((forest+7,forest+14,forest-9,opacity)), 'leaves')

# Art Nouveau bookshop window for the Singer House.
from PIL import ImageDraw, ImageFont, ImageFilter
import random as rand
rand.seed(366)
canvas=Image.new('RGB',(size,size),'#262225')
g=ImageDraw.Draw(canvas)
palette=['#544741','#884135','#a59472','#9f785c','#704131','#d78751',
         '#554d3d','#cb8c59','#806456','#daba7b','#617378','#ab7055','#9d4533','#e5cda9']
def bookrow(x,y,count):
    j=0
    while j<count:
        w=rand.randrange(3,10);h=rand.randrange(18,34)
        g.rectangle((x,y-h,x+w,y),fill=rand.choice(palette))
        g.rectangle((x,y-h,x+w,y-h+1),fill='#554538')
        g.line((x+1,y-6,x+w-1,y-6),fill=rand.choice(['#ac9e85','#674f39']))
        if j%2==0:g.line((x+1,y-11,x+w-1,y-11),fill='#c6a575')
        j+=1;x+=w+1
for i in range(10):
    y=82+i*42
    bookrow(0,y,83)
    g.rectangle((0,y,512,y+9),fill='#573626')
    g.rectangle((0,y,512,y+2),fill='#bc8c5a')
for x in [0,97,225,249,352,479]:
    g.rectangle((x,46,x+14,512),fill='#4c3226')
    g.rectangle((x,46,x+1,512),fill='#be8b6c')
    g.rectangle((x+9,46,x+13,512),fill='#724530')
for x in [65,199,325,461]:
    g.rectangle((x,0,x+1,46),fill='#c49b65')
    g.ellipse((x-17,44,x+17,80),fill='#ffdea4')
    g.rectangle((x-12,44,x+12,49),fill='#754c31')
    g.ellipse((x-9,48,x+9,69),fill='#fff5d5')
    g.rectangle((x-13,1,x+13,4),fill='#a48350')
canvas=canvas.filter(ImageFilter.GaussianBlur(1.05))
g=ImageDraw.Draw(canvas)
titles=[('НОВИНКИ','КНИЖНЫЙ ДОМ','#295051','#e3bc69'),('НЕВА','БЕЛЫЕ НОЧИ','#702f27','#e2c992')]
font_file='/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf'
for i in range(2):
    cx=i*256+128
    title,subtitle,m,t=titles[i]
    g.rectangle((cx-76,133,cx+76,313),fill=m,outline=t,width=3)
    g.rectangle((cx-70,139,cx+70,307),outline=t,width=1)
    g.ellipse((cx-34,157,cx+34,224),outline=t,width=2)
    for k in range(3):g.arc((cx-29,179+k*8,cx+29,196+k*8),0,180,fill=t,width=2)
    g.text((cx,249),title,font=ImageFont.truetype(font_file,22),fill=t,anchor='mm')
    g.text((cx,284),subtitle,font=ImageFont.truetype(font_file,11),fill=t,anchor='mm')
    for j in range(4):
        x0=i*256+8+62*j
        y0=rand.randrange(341,383)
        g.rectangle((x0,y0,x0+54,423),fill=rand.choice(palette))
        g.rectangle((x0+2,y0+2,x0+52,421),outline='#e5c795')
        g.rectangle((x0+6,y0+11,x0+48,y0+16),fill='#e8ccaa')
        g.rectangle((x0+11,y0+22,x0+43,y0+24),fill='#e8ccaa')
g.rectangle((0,424,512,512),fill='#513222')
for y0 in [429,458,466,501]:g.line((0,y0,512,y0),fill='#ba905b',width=2)
light=np.zeros((size,size))
for cx in [65,199,325,461]:light+=np.exp(-(((x-cx/size)/.078)**2+((y-.131)/.219)**2))
reflect=glare/79.
bake(np.asarray(canvas)*(.84+.27*light[:,:,None])+light[:,:,None]*np.array([93,65,21])+reflect[:,:,None]*np.array([21,37,51])+grit[:,:,None]*2,'books')

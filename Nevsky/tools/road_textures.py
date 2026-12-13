"""Generate seamlessly repeating road materials and street signs. Python 3, Pillow, numpy, scipy."""
from pathlib import Path
import math
import re
import random as R
import numpy as np
from scipy import ndimage as ndi
from PIL import Image,ImageDraw,ImageFont,ImageFilter

dst = Path(__file__).resolve().parents[1] / 'game' / 'world' / 'roads'
dst.mkdir(parents=True,exist_ok=True)
R.seed(2417)
rng=np.random.default_rng(55118)
n=1024
y,x=np.indices((n,n),dtype='float32')

def noise(k):
    if k==n: return rng.standard_normal((n,n),dtype='float32')
    return ndi.map_coordinates(rng.standard_normal((k,k),dtype='float32'), [y*k/n,x*k/n], order=3, mode='grid-wrap')

def save(name,m):
    Image.fromarray(np.uint8(np.clip(m,0,255))).save(dst/(name+'.png'))

def normal(name,h,amount=1):
    a=amount*np.stack([np.roll(h,1,1)-np.roll(h,-1,1),np.roll(h,-1,0)-np.roll(h,1,0),np.full_like(h,1)],-1)
    a[:,:,2]=1
    save(name,127.5+127.5*a/np.linalg.norm(a,axis=-1,keepdims=True))

def asphalt():
    # Cracks wrap over all four tiles. Weathering is packed into alpha of the albedo map.
    mask=Image.new('L',(n,n))
    d=ImageDraw.Draw(mask)
    def crack(x,y,r,num):
        pts=[(x,y)]
        for i in range(num):
            a=R.gauss(r,.5)
            x+=9*math.cos(a)
            y+=9*math.sin(a)
            pts.append((x,y))
            if num>18 and R.random()<.14: crack(x,y,a-1,R.randint(3,14))
        w=1 if num<18 else 2
        for dx in [-n,0,n]:
            for dy in [-n,0,n]:
                d.line([(x+dx,y+dy) for x,y in pts],R.randint(90,255),w)
    for i in range(7):
        crack(R.randrange(n),R.randrange(n),R.uniform(0,math.tau),R.randint(10,55))
    fissure=np.array(mask,dtype='float32')/255.
    stone=noise(n)
    chips=noise(710)
    medium=noise(115)
    grain=.73*stone+.63*chips+.19*medium
    patches=noise(9)*.54+noise(4)*.43+noise(2)*.22+noise(32)*.18
    h=grain*.105+patches*.28-.3*fissure
    col=grain*16+patches*8+noise(38)*2+noise(144)*2+np.maximum(0,grain-1.11)*14-28*fissure-27*ndi.gaussian_filter(fissure,2,mode='wrap')
    save('asphalt',np.dstack([col+78, col+79, col+81+noise(22)*1.8, 131+59*patches+17*medium+grain*21]))
    normal('asphalt_n',h,.9)

def paving():
    # Brick-laid rectangular granite with worn edges and recessed mortar.
    rows=12
    cols=6
    warp=noise(380)*.26+noise(45)*.34
    ux=(x+(np.floor(y*rows/n)%2)*n/cols/2+warp)*cols/n
    uy=(y+warp)*rows/n
    dist=np.minimum((.5-np.abs(ux%1-.5))*n/cols,(.5-np.abs(uy%1-.5))*n/rows)
    weight=np.clip(dist/2.5,0,1)
    g=rng.standard_normal((rows,cols),dtype='float32')[np.int32(np.floor(uy))%rows,np.int32(np.floor(ux))%cols]
    grain=noise(n)+.55*noise(512)+.25*noise(79)
    fleck=noise(380)
    low=noise(8)
    col=grain*11+fleck*6+noise(51)*3+low*5+g*6-45*(1-weight)+12*(np.abs(dist-3)<.66)
    save('paving',np.dstack([col+146, col+143, col+140]))
    normal('paving_n',grain*.06+fleck*.02+weight*.65+low*.15)
    
def signs():
    a=Image.new('RGBA',(2048,2048))
    def tile():
        global t,d
        t=Image.new('RGBA',(512,512))
        d=ImageDraw.Draw(t)
    def add(i):
        a.paste(t.resize((504,504),Image.Resampling.LANCZOS),(i%4*512+4,i//4*512+4))
        tile()
    tile()
    blue='#0457b6'
    w='#fbfcfa'
    navy='#101e2b'
    red='#db2436'
    black='#151a23'
    gold='#ecc98b'
    def label(x,y,txt,size,c,bold=False,anchor='mm',serif=False):
        font='/usr/share/fonts/truetype/'+ ('liberation/LiberationSerif' if serif else 'noto/NotoSans') + ('-Bold' if bold else '-Regular')+'.ttf'
        d.text((x,y),txt,c,ImageFont.truetype(font,size),anchor=anchor)
    def bus(ox,oy):
        d.rounded_rectangle((ox-164,oy-71,ox+164,oy+47),22,black)
        for k in range(5):
            x=ox-149+60*k
            d.rectangle((x,oy-56,x+50,oy-6),w)
        d.rectangle((ox+150,oy-48,ox+158,oy+7),w)
        for x in (ox-101,ox+102):
            d.ellipse((x-25,oy+24,x+25,oy+74),black)
    d.rounded_rectangle((0,0,511,511),22,blue,w,9)
    d.rectangle((49,45,462,359),w)
    bus(256,209)
    label(256,426,'24   •   191',68,w,True)
    add(0)
    d.rounded_rectangle((0,0,511,511),20,'#d7f44a')
    d.rounded_rectangle((43,43,469,469),22,blue,w,10)
    d.polygon([(256,86),(63,418),(449,418)],w)
    d.ellipse((249,173,291,215),black)
    d.line([(256,214),(220,292)],black,34)
    for pts in [[(219,287),(209,329),(165,362)],[(220,286),(270,314),(291,370)],[(247,228),(287,258),(315,251)],[(248,227),(207,230),(175,282)]]:
        d.line(pts,black,20,joint='curve')
    for j in range(5):
        x=126+j*60
        d.polygon([(x,376),(x+31,376),(x+28,395),(x-22,395)],black)
    add(1)
    d.ellipse((0,0,511,511),red,w,8)
    d.ellipse((45,45,467,467),blue)
    d.line((106,106,406,406),red,41)
    d.line((406,106,106,406),red,41)
    add(2)
    d.ellipse((0,0,511,511),w,blue,15)
    for i in (0,1):
        p=[(257,320),(133,106),(72,385),(118,385),(148,230),(231,385),(257,385)]
        d.polygon([(512-x if i else x,y) for x,y in p],blue)
    add(3)
    d.ellipse((0,0,511,511),blue,w,10)
    d.polygon([(256,69),(374,229),(295,200),(295,428),(217,428),(217,200),(138,229)],w)
    add(4)
    for j,c in [(0,w),(12,black),(25,w),(65,'#efbb36')]:
        d.polygon([(256,j),(512-j,256),(256,512-j),(j,256)],c)
    add(5)
    d.ellipse((0,0,511,511),red,w,9)
    d.ellipse((56,56,456,456),w)
    label(256,228,'60',277,black,True)
    add(6)
    d.rounded_rectangle((0,0,511,511),25,blue,w,12)
    d.rectangle((136,190,374,382),w)
    d.rectangle((157,212,353,300),blue)
    d.polygon([(256,44),(388,155),(276,132),(276,185),(236,185),(236,132),(123,155)],w)
    d.rectangle((147,370,191,422),w)
    d.rectangle((320,370,364,422),w)
    for k in (177,335): d.ellipse((k-18,324,k+18,360),blue)
    add(7)
    d.rectangle((0,0,512,512),'#14223e')
    label(256,35,'С Е З О Н   И С К У С С Т В',21,gold)
    d.ellipse((112,141,400,417),'#e96445')
    for i in range(14):
        x=43+i*33
        h=12+15*abs(7-i)
        d.polygon([(x,420),(x,335-h),(x+28,320-h),(x+28,394)],'#1d4665')
    label(256,112,'Белые ночи',79,w,True,serif=True)
    label(256,439,'АНИЧКОВ ДВОРЕЦ',40,w,True)
    label(256,482,'СИМФОНИЧЕСКИЙ ОРКЕСТР',22,gold)
    add(8)
    d.rectangle((0,0,512,512),'#f4dbb8')
    label(256,48,'КОФЕЙНЯ   •   С  8:00',27,'#71401f',True)
    label(256,122,'Зёрна',104,'#71311d',True,serif=True)
    d.ellipse((80,200,432,443),'#b5572f')
    d.ellipse((287,275,407,353),outline=w,width=18)
    d.pieslice((137,136,369,390),0,180,w)
    d.ellipse((137,229,369,294),w)
    d.ellipse((154,240,352,285),'#652714')
    label(256,469,'Н Е В С К И Й   П Р.   6 8',24,'#71401f',True)
    add(9)
    d.rectangle((0,0,512,512),'#f9f8f2')
    d.rectangle((0,0,512,97),blue)
    label(20,40,'НЕВСКИЙ ПРОСПЕКТ',38,w,True,'lm')
    label(20,78,'Центральный район     /     Saint Petersburg',17,w,False,'lm')
    for i,b in enumerate((24,191)):
        y=105+i*204
        d.rounded_rectangle((23,y+8,137,y+69),8,'#15696c')
        label(80,y+33,str(b),48,w,True)
        label(155,y+28,'пл. Александра Невского' if i==0 else 'Троицкое поле',24,navy,True,'lm')
        label(155,y+53,'05:45 — 00:25    /    7–12 мин',18,navy,False,'lm')
        d.line((35,y+101,470,y+101),blue,7)
        for j in range(12):
            x=35+j*39
            d.ellipse((x-7,y+94,x+7,y+108),red if j==2 else w,blue,3)
            for k in range(5):
                d.line((x-12,y+123+k*10,x+R.randrange(1,18),y+123+k*10),navy,2)
    add(10)
    d.rounded_rectangle((0,0,511,511),24,'#153457',w,11)
    d.rounded_rectangle((29,29,482,482),12,outline=w,width=4)
    label(256,173,'НЕВСКИЙ',81,w,True,serif=True)
    label(256,294,'ПРОСПЕКТ',56,w,serif=True)
    label(256,385,'Nevsky Prospekt',43,w)
    add(11)
    d.ellipse((0,0,511,511),'#202326')
    for r in (234,219,207,187,94,83):
        d.ellipse((256-r,256-r,256+r,256+r),outline='#616063',width=7)
    for i in range(32):
        ang=i*math.tau/32
        d.line([(256+r*math.cos(ang),256+r*math.sin(ang)) for r in (115,169)],'#555559',9)
    label(256,251,'К',99,'#63646a',True)
    add(12)
    d.rectangle((14,40,498,465),'#232326',outline='#716d6a',width=12)
    for i in range(9): d.rectangle((54+i*46,64,76+i*46,440),'#656566')
    d.line((36,256,475,256),'#656566',16)
    add(13)
    # Road paint, stretched longitudinally by the road mesh.
    label(256,230,'А',509,w,True)
    add(14)
    d.polygon([(256,20),(431,204),(289,158),(289,492),(223,492),(223,158),(81,204)],w)
    add(15)
    a.save(dst/'signs.png')

def leaves():
    im=Image.new('RGBA',(768,768))
    d=ImageDraw.Draw(im)
    for i in range(290):
        t=R.uniform(0,math.tau)
        r=R.uniform(0.1,1)**.65
        x=384+math.cos(t)*r*R.uniform(235,313)
        y=384+math.sin(t)*r*R.uniform(235,313)
        l=min(1.,max(.14,R.gauss(.58-(y-384)*.00074,.15)))
        for j in range(33):
            xx=R.gauss(x,22)
            yy=R.gauss(y,23)
            angle=R.uniform(-math.pi,math.pi)
            col=R.gauss(l,.14)
            color=(int(13+101*col),int(41+114*col),int(16+42*col))
            if xx<18 or xx>750 or yy<18 or yy>750: continue
            d.polygon([(xx+math.cos(angle)*u+math.sin(angle)*v,yy+math.sin(angle)*u-math.cos(angle)*v) for u,v in [(17,0),(5,7),(-7,6),(-16,0),(-6,-7),(5,-7)]],color)
    im.resize((512,512),Image.Resampling.LANCZOS).save(dst/'elm.png')

def names():
    route=(dst.parents[1]/'scripts'/'route.gd').read_text()
    stops=re.findall(r'\[[-0-9.]+,\s*"([^"]+)"\]', route.split('var stops = [')[1].split('\n]')[0])
    waters=['река Мойка','канал Грибоедова','река Фонтанка']
    a=Image.new('RGB',(2048,1024),'#172e42')
    d=ImageDraw.Draw(a)
    for i,txt in enumerate(stops+waters):
        x=i%2*1024
        y=i//2*128
        is_stop=i<len(stops)
        white='#f3f5f3'
        c='#114457' if is_stop else '#183557'
        d.rectangle((x+1,y+1,x+1022,y+126),c)
        if is_stop:
            d.rounded_rectangle((x+15,y+12,x+138,y+116),9,'#06978e')
            d.text((x+76,y+55),'24',white,ImageFont.truetype('/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf',64),anchor='mm')
            d.rectangle((x+156,y+109,x+1006,y+113),'#06978e')
        else:
            d.rounded_rectangle((x+12,y+13,x+1011,y+114),6,outline=white,width=3)
        fsize=72
        font='/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf'
        while d.textlength(txt,ImageFont.truetype(font,fsize))>824:
            fsize-=1
        d.text((x+(579 if is_stop else 512),y+56),txt,white,ImageFont.truetype(font,fsize),anchor='mm')
    a.save(dst/'stops.png')

if __name__=='__main__':
    names()
    asphalt()
    paving()
    signs()
    leaves()

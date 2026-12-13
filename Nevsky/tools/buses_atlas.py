"""Generate stand-alone UV atlas. Run python3 tools/buses_atlas.py before Blender."""
from pathlib import Path
from PIL import Image,ImageFont,ImageDraw
import json, math, random
random.seed(317)
target=Path(__file__).resolve().parents[1]/'art'
s=2048
im=Image.new('RGB',(s,s),'#161c20')
uv={}
folder='/usr/share/fonts/truetype/dejavu/'
def font(size,bold=True):
    return ImageFont.truetype(folder+('DejaVuSansCondensed-Bold.ttf' if bold else 'DejaVuSansCondensed.ttf'),size)
def write(d,xy,string,size,color,bold=True):
    d.text(xy,string,font=font(size,bold),fill=color,anchor='mm')
u=v=6
hmax=0
def atlas(key,w,h,bg):
    global u,v,hmax,a,p
    if u+w>s-6:
        u=6;v+=hmax+12;hmax=0
    assert v+h<s,(key,v,h)
    uv[key]=[u,v,w,h]
    u+=w+12
    hmax=max(hmax,h)
    a=Image.new('RGB',(w,h),bg)
    p=ImageDraw.Draw(a)
def end():
    im.paste(a,tuple(list(uv.values())[-1][:2]))
def led(key,string,w,h,size):
    atlas(key,w,h,'#101722')
    write(p,(w*.5,h*.47),string,size,'#ffb243')
    for y in range(0,h,4):
        p.line((0,y,w,y),fill='#673e14')
    for x in range(0,w,4):
        p.line((x,0,x,h),fill='#673e14')
    end()
led('route','24  АЛ. НЕВСКОГО',1180,152,125)
led('short','24',204,152,140)
led('stop','НЕВСКИЙ ПРОСПЕКТ',600,84,54)
for i,n in enumerate([6604,6578,1447]):
    num=('Р 599 УЕ','Н 713 ТА','С 922 АР')[i]
    atlas('plate'+str(i),440,86,'#e3e5e3')
    p.rounded_rectangle((1,1,438,84),radius=10,outline='#121722',width=5)
    write(p,(161,40),num,64,'#141520')
    p.line((321,2,321,84),fill='#111420',width=4)
    write(p,(373,26),'178',42,'#141420')
    write(p,(355,63),'RUS',19,'#10161a')
    for j,c in enumerate(['white','#1956ae','#c33434']):
        p.line((381,54+j*7,421,54+j*7),fill=c,width=7)
    end()
    atlas('fleet'+str(i),212,84,'#141820' if i==0 else ('#59d6e5' if i==1 else '#72cadb'))
    write(p,(106,41),str(n),74,'#e0e4e6' if i==0 else '#1a3b55')
    end()
for key,string,w,c,bg in [
    ('brand','V O L G A B U S',542,'#cbccd0','#131923'),
    ('warning','НЕ ПРИСЛОНЯТЬСЯ',388,'#eec244','#171919'),
    ('livery','ПАССАЖИРАВТОТРАНС',816,'#d7efff','#133b61'),
    ('name','САНКТ-ПЕТЕРБУРГ',652,'#dae9ec','#14496b')]:
    atlas(key,w,74,bg)
    write(p,(w/2,36),string,min(57,int(w/len(string)*1.48)),c)
    end()
atlas('badge',170,210,'#cfbd82')
p.polygon(((4,4),(166,4),(166,160),(85,206),(4,160)),fill='#ad2532')
for k in [-1,1]:
    def coord(x,y): return 85+k*x,y
    p.ellipse((85-43*k-8,20,85-43*k+8,36),outline='#ddd',width=4)
    p.line((coord(-43,36),coord(43,150)),fill='#e8e8e5',width=7)
    p.line((coord(-54,62),coord(-17,32)),fill='#e8e8e5',width=6)
    p.line((coord(22,158),coord(45,151),coord(57,122)),fill='#e8e8e5',width=7)
p.line((85,59,85,180),fill='#d3b45f',width=8)
p.ellipse((75,40,95,60),fill='#e2be69')
end()
atlas('access',164,164,'#f3f6ff')
p.rectangle((6,6,157,157),fill='#194f9d')
p.ellipse((55,19,80,44),fill='white')
p.arc((23,59,109,144),30,269,fill='white',width=9)
p.line(((67,49),(74,90),(115,90),(129,126),(143,119)),fill='white',width=10)
p.line((72,69,106,69),fill='white',width=7)
end()
atlas('noentry',128,128,'#121820')
p.ellipse((5,5,123,123),fill='#c52b36',outline='#fff',width=5)
p.rectangle((20,53,108,75),fill='#eee')
end()
atlas('grille',456,208,'#151c20')
for y in range(16,202,15):
    p.rounded_rectangle((8,y,448,y+9),4,fill='#3a4651')
    p.line((15,y,442,y),fill='#798189',width=2)
end()
atlas('seats',218,206,'#294a79')
for j in range(22):
    for i in range(24):
        x=i*10-(j%2)*4
        y=j*10
        p.line((x,y,x+7,y+6),fill=random.choice(['#518ab3','#4477a5','#233c69','#336190']),width=3)
end()
for key,limit,unit in [('speed',120,'km/h'),('tach',30,'x100')]:
    N=416
    atlas(key,N,N,'#151b22')
    radius=N*.5
    p.ellipse((6,6,N-7,N-7),fill='#0a1119',outline='#5f707d',width=7)
    p.arc((20,20,N-21,N-21),138,402,fill='#4996a8',width=4)
    def pt(i,r):
        angle=math.radians(138+i*264/60)
        return radius+r*math.cos(angle),radius+r*math.sin(angle)
    step=5 if key=='speed' else 10
    for i in range(61):
        major=i%step==0
        c='#f16645' if i>=49 else '#fbfaf2'
        p.line((pt(i,182),pt(i,158 if major else 168)),fill=c,width=6 if major else 3)
        if major: write(p,pt(i,135),str(round(i*limit/60)),27,c)
    write(p,(radius,270),unit,28,'#b5cad4',False)
    p.rounded_rectangle((128,308,288,342),4,fill='#124650')
    write(p,(radius,324),'024318' if key=='speed' else '  7.6 BAR',25,'#b9eeec')
    end()
atlas('terminal',370,442,'#142335')
p.rectangle((0,0,369,62),fill='#1d8590')
write(p,(186,30),'БОРТОВОЙ ТЕРМИНАЛ',25,'#f8fffb')
write(p,(185,136),'24',98,'#ffc156')
write(p,(185,218),'ПЛ. АЛ. НЕВСКОГО',30,'#edffff')
p.line((23,250,347,250),fill='#5b7788',width=2)
write(p,(185,286),'В  Л И Н И И',28,'#51e3be')
for i,c in enumerate(['#39736e','#316074','#8a453e']):
    p.rounded_rectangle((14+120*i,345,114+120*i,413),6,fill=c)
    write(p,(64+120*i,378),('СВЯЗЬ','ЗВУК','SOS')[i],22,'#f7ffff')
end()
atlas('board',408,200,'#10161d')
for j,l in enumerate(['ОТОПЛЕНИЕ','ДВЕРИ','СВЕТ']):
    for i in range(6):
        x=34+67*i;y=32+66*j
        p.rounded_rectangle((x-26,y-28,x+26,y+28),6,fill='#242c32',outline='#080a0f',width=3)
        p.line((x-16,y-16,x+16,y-16),fill='#5bd3ae' if i%2 else '#52646d',width=5)
        write(p,(x,y+5),('H','↔','◀','◉','I','0')[i],22,'#c4d2de')
end()
atlas('bus',282,160,'#101c23')
p.rounded_rectangle((44,40,243,114),9,outline='#aff3ee',width=5)
for i in range(6):
    p.rectangle((52+31*i,50,78+31*i,79),fill='#387677')
for i in [92,203]:
    p.ellipse((i-12,106,i+12,130),fill='#c8f4f3')
end()
atlas('motor',288,157,'#153e43')
write(p,(144,35),'ТЕМП.  86°С',31,'#defcec')
write(p,(144,85),'24,2 V',31,'#defcec')
for i in range(14): p.rectangle((15+i*19,118,28+i*19,143),fill='#71dda9' if i<11 else '#2a6566')
end()
im.save(target/'buses_atlas.png')
(target/'buses_atlas.json').write_text(json.dumps(uv))
print('Atlas height',v+hmax)

"""Architectural study in local metres. +X roughly southeast, +Y roughly northeast."""
from math import *
import random, json
from pathlib import Path
from collections import defaultdict
random.seed(183)
pick=random.choice
U=random.uniform
meshes=defaultdict(lambda:[[],[],[]])
group="00 ground"
walls=[]
def mesh(c,vertices,faces):
 v,f,m=meshes[group];n=len(v)
 v.extend(vertices);f.extend(tuple(i+n for i in a) for a in faces);m.extend([c]*len(faces))
def poly(c,p,z):
 if sum((b[0]-a[0])*(a[1]+b[1]) for a,b in zip(p,p[1:]+p[:1]))>0:p=p[::-1]
 mesh(c,[(x,y,z) for x,y in p],[range(len(p))])
def prism(c,p,z,h):
 if sum((b[0]-a[0])*(a[1]+b[1]) for a,b in zip(p,p[1:]+p[:1]))>0:p=p[::-1]
 n=len(p);mesh(c,[(x,y,a) for a in (z,z+h) for x,y in p],[list(range(n-1,-1,-1)),list(range(n,n*2))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)])
def box(c,x,y,z,w,d,h,solid=False):
 if solid:walls.append([x,y,z,x+w,y+d,z+h])
 p=[(x,y),(x+w,y),(x+w,y+d),(x,y+d)]
 if h:prism(c,p,z,h)
 else:poly(c,p,z)
def line(c,a,b,w,z,h=0):
 x,y=a;X,Y=b;r=w/(2*hypot(X-x,Y-y));u,v=(Y-y)*r,(x-X)*r
 p=[(x+u,y+v),(X+u,Y+v),(X-u,Y-v),(x-u,y-v)]
 if h:prism(c,p,z,h)
 else:poly(c,p,z)
def ring(x,y,r,n=32):
 return [(x+r*cos(t*tau/n),y+r*sin(t*tau/n)) for t in range(n)]
def cyl(c,x,y,z,r,h,n=12):prism(c,ring(x,y,r,n),z,h)
def path(c,pts,w,z,h=0):
 for a,b in zip(pts,pts[1:]):line(c,a,b,w,z,h)
def cir(c,x,y,r,w,z):
 p=ring(x,y,r,52);path(c,p+p[:1],w,z)
def crown(c,x,y,z,r,rz,jitter=.13,n=9,levels=6):
 pts=[];faces=[]
 for k in range(levels+1):
  a=(k/levels-.5)*pi
  for j in range(n):
   t=(j+(k%2)*.5)*tau/n
   s=U(1-jitter,1+jitter)
   pts.append((x+r*max(.003,cos(a))*cos(t)*s,y+r*max(.003,cos(a))*sin(t)*s,z+rz*sin(a)*s))
   if k:
    i=(k-1)*n+j;l=(k-1)*n+(j+1)%n
    faces.extend([(i,l,l+n),(i,l+n,i+n)])
 mesh(c,pts,faces)
stone='d9d5c9';white='fffaf0';side='f3eada';metal='54717c';slate='425369';glass='346074';dark='244554';grass='8fbd7c';street='818f99';teal='158e99'
lawn='96bd73';cool='cddcda'
def tree(x,y,s=1):
 c=pick(['639b66','609f6b','71a653','8fba57','509576','78b760','a3bb55','428565','5c9a5a','76a975'])
 h=U(3.6,5.1)*s;r=U(1.8,3.2)*s
 cyl('836e56',x,y,0,.21*s,h,7)
 crown(c,x,y,h,r,r*U(1,1.45))
 for k in range(3):
  t=(k+.2)*tau/3;crown(c,x+.63*r*cos(t),y+.63*r*sin(t),h-.22*r,.66*r,.76*r,n=6,levels=4)
def row(x,y,X,Y,n,s=1):
 for j in range(n):
  t=j/max(n-1,1);tree(x+(X-x)*t+U(-.55,.55),y+(Y-y)*t+U(-.55,.55),s*U(.85,1.15))
def hedge(x,y,w,d):
 box('629d59',x,y,.13,w,d,.7)
 for j in range(max(1,int(w*d/2))):crown(pick(['8ab958','88bc67','95be57']),U(x,x+w),U(y,y+d),.9,.75,.59,n=6,levels=3)
# model base and perimeter street
arc=[(113-165*cos(i*.5*pi/44),65-165*sin(i*.5*pi/44)) for i in range(45)]
border=[(-52,231)]+arc+[(186,-100),(186,231)]
prism('d9e3df',border,-4.2,4);prism('f2ede1',border,-.2,.25)
road=[(-45,231)]+[(113-158*cos(i*.5*pi/44),65-158*sin(i*.5*pi/44)) for i in range(45)]+[(179,-93),(179,224),(-45,224)]
for j,(a,b) in enumerate(zip(road,road[1:])):line(street,a,b,11,.07+j*.00047)
for x,y in [(179,-93),(179,224),(-45,224)]:box(street,x-5.5,y-5.5,.096,11,11,0)
for a,b in zip(road,road[1:]):
 n=max(1,round(dist(a,b)/6))
 pts=lambda t:tuple(a[i]+(b[i]-a[i])*t/n for i in range(2))
 for j in range(n):line('fff4c8',pts(j+.28),pts(j+.75),.22,.098)
for y in (-59,5,42,201):
 for j in range(8):box('f5f3ea',173.7+j*1.37,y,.11,.72,4.2,0)
for x in (73,160):
 for j in range(8):box('f5f3ea',x,218.5+j*1.4,.11,4,.8,0)
poly(lawn,[(-36,215)]+[(113-149*cos(i*.5*pi/44),65-149*sin(i*.5*pi/44)) for i in range(45)]+[(170,-84),(170,215)],.115)
box(stone,-5,-6,.13,106,219,0)
box(stone,90,-12,.14,76,69,0)
box(stone,86,58,.135,82,154,0)
box('e6e0d8',32,-44,.13,129,31,0)
# southern plaza
for x in range(102,167,5):box('d6cebf',x,-11,.165,.17,67,0)
for y in range(-10,58,5):box('d6cebf',100,y,.166,66,.17,0)
for y in [-5,48]:
 for x in [106,118,130,148,158]:
  box('b7bdb3',x-2,y-2,.17,4,4,.34);box(grass,x-1.75,y-1.75,.53,3.5,3.5,.03);tree(x,y,.82)
for x in (151,155,159):
 box('94a098',x,7,.17,1.7,22,.22)

# campus architectural language
def roof(x,y,w,d,h,c=slate,rise=2.3):
 x-=.65;y-=.65;w+=1.3;d+=1.3
 box('eee9de',x,y,h-.17,w,d,.42)
 h+=.25
 if w>d:
  v=[(x,y,h),(x+w,y,h),(x+w,y+d,h),(x,y+d,h),(x+d*.34,y+d/2,h+rise),(x+w-d*.34,y+d/2,h+rise)]
  mesh(c,v,[(0,1,5,4),(1,2,5),(2,3,4,5),(3,0,4)])
  box('445969',x+d*.34,y+d/2-.19,h+rise-.08,w-d*.68,.38,.32)
 else:
  v=[(x,y,h),(x+w,y,h),(x+w,y+d,h),(x,y+d,h),(x+w/2,y+w*.34,h+rise),(x+w/2,y+d-w*.34,h+rise)]
  mesh(c,v,[(0,1,4),(1,2,5,4),(2,3,5),(3,0,4)])
def building(x,y,w,d,n=4,c=slate,flat=False):
 H=n*4.1+.53
 box(side,x,y,.18,w,d,H-.18,True)
 box('a1a7a1',x-.15,y-.15,.16,w+.3,d+.3,.85)
 for j in range(n):
  z=j*4.1+.56
  box(white,x-.28,y-.28,z+3.43,w+.56,d+.56,.5)
  for Y in (y-.13,y+d+.03):
   nw=int(w/3.7)
   for i in range(nw):
    X=x+(i+.5)*w/nw;wid=w/nw*.72
    box(pick([glass,'477187','3b6679']),X-wid/2,Y,z+1.05,wid,.11,2.1)
    box(white,X-.05,Y-.04,z+1.05,.10,.19,2.1)
    box('d1d6cf',X-wid/2-.10,Y-.13,z+.9,wid+.2,.4,.17)
  for X in (x-.12,x+w+.01):
   for i in range(int(d/4)):
    box(glass,X,y+(i+.5)*d/int(d/4)-1,z+1.03,.13,2,2.1)
 if not flat:roof(x,y,w,d,H,c)
 else:
  box(c,x-.4,y-.4,H,w+.8,d+.8,.32)
 return H
def bridge(x,y,w,d,n=4):
 for k in range(n):
  z=k*4.1+.25
  box(white,x,y,z,w,d,.42)
  box('a8c8cc',x+.06,y+.05,z+.38,w-.12,d-.1,1.05)
  for j in range(1,round(d/4)+1):
   for X in (x+.08,x+w-.51):box(white,X,y+j*d/(round(d/4)+1),z,.44,.44,4.1)
 roof(x,y,w,d,n*4.1+.33,'728897',.8)
group='01 courtyard'
for j,y0 in enumerate([1,37,73,109]):
 building(1,y0,55 if j!=1 else 95,13,4)
 if j>=2:
  building(57,y0-2,10,17,4,metal)
 if j<3:
  bridge(1,y0+13,4.3,23)
  bridge(52,y0+13,4.3,23)
  for x in [8,31]:
   box(lawn,x,y0+15,.155,20,19,.1)
   row(x+3,y0+19,x+16,y0+19,3,.9);row(x+3,y0+29,x+16,y0+29,3,1.2)
  line('fbf6e6',(6,y0+17),(51,y0+31),1.7,.27)
  for xx in (10,36):hedge(xx,y0+21,8,1)
for yy in (58,93):
 building(63,yy,12,11,2,'809098',True)
 for j in range(4):box('bec9c4',64+j*2.6,yy+3,9,1.8,2,1)
group='02 atrium'
building(57,1,39,13,4);building(85,14,11,23,4,slate,True)
box('dce1da',56,14,.2,29,23,15.4,True)
def dome(x,y,h,r):
 cyl('668797',x,y,h,r,.7,48)
 for i in range(7):
  a=i*pi/15;b=(i+1)*pi/15
  for j in range(32):
   def pt(t,k):return (x+r*cos(t)*cos(k*tau/32),y+r*cos(t)*sin(k*tau/32),h+.7+r*.63*sin(t))
   mesh(pick(['8dc6cb','99cbce','6fa6b2','afd5d5']),[pt(a,j),pt(a,j+1),pt(b,j+1),pt(b,j)],[(0,1,2,3)])
   mesh('f8fdff',[pt(a,j-.042),pt(a,j+.042),pt(b,j+.042),pt(b,j-.042)],[(0,1,2,3)])
  cir('eef6f0',x,y,r*cos(a),.12,h+.75+r*.63*sin(a))
 cyl(white,x,y,h+.7+r*.63,.95,.25)
dome(72,25.5,15.6,11.2)
# recessed glazed front
box(dark,96,17,.3,.3,16,14.8)
for j in range(8):box(white,96.4,17+j*2.2,.35,.4,.32,15.9)
for j in range(4):box('e7e3d8',96,14+j*.7,.2,5-j*.3,22-j*1.4,.22+j*.17)
box(metal,96,16,4.85,6,18,.44)
group='03 hall'
building(1,152,58,52,2,'84a7c5',True)
box('edf1ef',1,152,8.8,50,52,6.5,True)
for y0 in [151.8,204]:
 box(glass,2,y0,9,47,.22,5)
 for j in range(10):box(white,2+j*5.1,y0-.3,8.8,.45,.8,6.5)
box('6396c7',0,151,15.3,52,54,1.1)
for i in range(25):box('9fbfdb',1+i*2.06,151,16.4,.12,54,.11)
building(52,154,11,48,3,metal,True)
for j in range(4):box('e5e7e4',54,162+j*9,13.22,4.5,5.5,1)
group='04 neighbour'
building(42,-37,77,16,3,'8798a4')
building(120,-72,17,51,3,'8798a4')
building(89,-73,29,13,2,'8a9aa2')
box('74b8c1',18,-37,.18,22,16,4.8,True)
box('68ac9b',48,-58,.2,68,19,0)
for j in range(5):cir('f4e896',56+j*12,-48,4,.21,.22)
group='05 gateway'
box('d9dacc',127,0,.2,8,8,3.6,True)
box(glass,126.9,0,1.1,8.2,8.2,2)
for X in [127,134]:
 for Y in [0,7,35,40]:box(white,X,Y,.2,.9,.9,5.2)
box('43606a',126.2,-1,5.4,9.8,43,.7)
for j in range(17):box('98b9bb',127,1+j*2.28,6.13,8,1.92,.08)
for j in range(11):box('abb8b9',130,9+j*2.3,.2,1.8,.36,.86)
group='06 athletics'
# athletics surface
red='c75640'
def stadium(r):
 return [(126+r*cos(pi*i/54),154+r*sin(pi*i/54)) for i in range(55)]+[(126+r*cos(pi+pi*i/54),101+r*sin(pi+pi*i/54)) for i in range(55)]
box(red,88,62,.19,76,129,0)
for i in range(7):
 p=stadium(30+i*1.17);path('ffdebf',p+p[:1],.14,.215)
for i in range(6):
 box(white,156,98+i*1.4,.225,7,.15,0)
 box(white,89,147+i*1.4,.225,7,.15,0)
poly('68ac81',stadium(29.8),.227)
for j in range(14):box(['4c9d71','449365'][j%2],104,90+5.4*j,.24,44,5.4,0)
def rect(x,y,w,d,z,l=.2,c=white):
 path(c,[(x,y),(x+w,y),(x+w,y+d),(x,y+d),(x,y)],l,z)
rect(104,90,44,75.6,.26)
cir(white,126,127.8,6.4,.22,.26)
line(white,(104,127.8),(148,127.8),.2,.26)
for s,Y in [(1,90),(-1,165.6)]:
 rect(113,Y,26,s*12,.26)
 rect(120,Y,12,s*4,.26)
 for x in [123,129]:box(white,x,Y,.26,.24,.25,2.4)
 box(white,123,Y,2.6,6,.24,.18)
 for j in range(16):box('d2e5d6',123+.4*j,Y-s*1.35,.27,.03,.04,2.2)
 for j in range(8):box('d7ebe0',123,Y-s*1.35,.27+.31*j,6,.04,.04)
# courts
for i in range(3):
 X=87+i*26
 box(pick(['4c9585','528d83']),X,192,.2,25,17,0)
 box('db805e',X+.75,193,.22,23.5,15,0)
 rect(X+1,193,23,15,.26,.16)
 cir(white,X+12.5,200.5,1.8,.12,.26)
 box(white,X+12.5,193,.255,.12,15,0)
 for x0,s in [(X+1,1),(X+24,-1)]:
  rect(x0,198.3,s*4.7,4.4,.26,.14)
  pts=[(x0+s*5.7*cos(pi*k/24),200.5+5.7*sin(pi*k/24)) for k in range(-12,13)]
  path(white,pts,.14,.26);box(metal,x0,200.5,.21,.18,.2,3.1);box(white,x0,199.6,3,.17,1.8,1)
# seating & awning
for y in [85,130,159]:
 L=28 if y!=130 else 20
 for i in range(6):
  box('e4e0d5',86-(i+1)*1.3,y,.2,1.3,L,.62*(i+1))
  for j in range(int(L)-3):box(['6ca5b8','f1f4f0','7798b1'][i%3],85-(i+1)*1.3+.8,y+1+j,.9+i*.62,.62,.84,.36)
for y in (86,109,131,147,160,182):
 box(white,77,y,.2,.55,.6,7.2)
box('45718a',75,112,.21,11,18,5.1,True)
box('7893a5',75,111,5.3,12,20,.4)
for y in (85,159):
 box('e4eeef',76,y,7.2,8,27,.36)
 for i in range(5):box('b1cbce',76,y+2+5*i,7.58,8,.35,.14)
for x,y in [(88,67),(165,65),(165,187),(87,187)]:
 cyl('bdcbcc',x,y,0,.19,14)
 box(metal,x-1.7,y,13.8,3.4,.3,.85)
 for j in range(5):box(white,x-1.6+j*.68,y-.14,13.9,.56,.55,.66)
group='07 trees'
box(lawn,-32,66,.14,23,138,0)
box(grass,-5,127,.17,70,20,0)
for x,y,X,Y,num,s in [(-32,72,-32,206,18,1.2),(-7,6,-7,207,32,1),(4,140,59,140,9,1.25),(3,132,63,132,9,.9),(4,211,61,211,10,1),(82,212,165,212,14,.78),(168,60,168,204,25,.94),(89,56,157,56,13,.84),(68,129,68,203,12,.82),(5,-3,90,-3,14,.86),(67,-16,115,-16,8,1.08),(102,4,102,39,6,.77),(165,-75,165,-17,10,.9),(142,-70,142,-16,9,.73),(78,60,78,74,4,.78)]:row(x,y,X,Y,num,s)
for u,v in [(113-145*cos(i*pi/56),65-145*sin(i*pi/56)) for i in range(29)]:tree(u,v,U(.83,1.35))
for j in range(35):tree(U(-30,-13),U(34,208),U(.97,1.6))
for j in range(10):hedge(-4+j*6.3,128,5.5,2)
for j in range(7):hedge(107,2+j*6,2.3,4.3)
for j in range(9):tree(U(114,126),U(-12,-5),.8)
for j in range(8):hedge(2+j*11,-5,8,1.2)
group='08 roads'
def car(x,y,angle):
 c=pick(['f5f1e8','dfebe7','496575','4e7788','c27255','faf3e5'])
 for dx,dy,z,w,d,h,t in [(-2.25,-.94,.35,4.5,1.88,.76,c),(-1.48,-.88,1.11,2.74,1.76,.54,dark),(-1.22,-.86,1.65,2.2,1.72,.13,c)]+[(a,b,.13,.76,.18,.57,'43515c') for a in [-1.8,1.02] for b in [-1,.84]]:
  p=[(x+u*cos(angle)-v*sin(angle),y+v*cos(angle)+u*sin(angle)) for u,v in [(dx,dy),(dx+w,dy),(dx+w,dy+d),(dx,dy+d)]]
  prism(t,p,z,h)
for y in [-64,-48,66,108,169,191]:car(181.4,y,pi/2)
for y in [-31,21,144]:car(176.2,y,-pi/2)
for x in [13,58,98,129]:car(x,226,pi)
for y in [109,156,182]:car(-42,y,pi/2)
# small scale details, pedestrian lights
for x in [72,161]:
 for y in range(69,207,22):
  cyl(metal,x,y,0,.09,4.1);cyl(white,x,y,4.1,.44,.21)
for yy in [65,153,191]:
 for x in range(12,60,8):box('b8b8ac',x,yy-7,.2,2,.5,.42)
if __name__=="__main__":
 print([(g,len(a[1])) for g,a in meshes.items()])
# watch only hypothetical public pedestrian approaches
trial={'P1':[(132,8.6,4.3),(149,25,1.3),78],'P2':[(85.5,82,5),(99,61,1.3),81],'P3':[(57,128,4.5),(73,143,1.3),75],'P4':[(54,69,4.3),(31,60,1.3),83]}

demo={'P1':[(153,34,4.4),(122,19,1.45),78],'P2':[(88.3,67.1,5),(90,94,1.3),81],'P3':[(73.3,128.6,4.5),(73,154,1.3),75],'P4':[(51.8,52.5,3.5),(31,52.5,1.3),83]}
demo.update({'T'+k[1:]:val for k,val in trial.items()})

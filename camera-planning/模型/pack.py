from pathlib import Path
import base64,json,io,sys
from PIL import Image,ImageDraw,ImageFont
d=Path(__file__).resolve().parent
root=d.parent
source=Path(sys.argv[1]) if len(sys.argv)>1 else root
def photo(key):
 im=Image.open(source/(key+'.png')).convert('RGB')
 buff=io.BytesIO();im.save(buff,'JPEG',quality=94,subsampling=0,optimize=True)
 return 'data:image/jpeg;base64,'+base64.b64encode(buff.getvalue()).decode()
pics={k:photo(k) for k in ['a','b','c','P1','P2','P3','P4','T1','T2','T3','T4']}
data=json.loads((d/'layout.json').read_text())
html=(d/'界面.html').read_text().replace('__MODEL__',json.dumps(data)).replace('__PICTURES__',json.dumps(pics))
(root/'原始机位对比.html').write_text(html)
def board(key):
 im=Image.open(source/(key+'.png')).convert('RGB')
 w,h=im.size;dr=ImageDraw.Draw(im);s=w/2000
 def font(size):return ImageFont.truetype('/System/Library/Fonts/STHeiti Medium.ttc',int(size*s))
 def draw(x,y,txt,sz,c):dr.text((round(x*s),round(y*s)),txt,font=font(sz),fill=c)
 draw(68,54,'南丰小学  /  永联校区',42 if key=='c' else 45,'#143a3a')
 draw(70,123,{'a':'入口侧鸟瞰','b':'庭院侧鸟瞰','c':'正俯视图'}[key]+'    ·    2.5D 概念复原',26,'#375c58')
 draw(68,h/s-85,'公开影像参考    /    非实测图' if key=='c' else '参考公开卫星影像绘制     /     非实测图，建筑高度与场地边界待核',24,'#365855')
 im.save(root/({'a':'校区鸟瞰','b':'庭院侧','c':'总平概念'}[key]+'.jpg'),quality=95,subsampling=0)
for k in 'abc':board(k)

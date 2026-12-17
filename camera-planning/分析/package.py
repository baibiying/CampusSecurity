from pathlib import Path
import base64,json
D=Path(__file__).resolve().parent
P=D.parent
orig=(P/'原始机位对比.html').read_text()
pictures=json.JSONDecoder().raw_decode(orig.split('imgs=',1)[1])[0]
data=json.loads((D/'verified.json').read_text())
proj=json.loads((P/'模型/layout.json').read_text())['proj']
for i in range(1,5):
 for name in ['main','tune','first','add']:
  k=name+str(i)
  pictures[k]='data:image/jpeg;base64,'+base64.b64encode((D/'镜头'/(k+'.jpg')).read_bytes()).decode()
assert len(pictures)==27
html=(D/'view.html').read_text()
for key,val in [('__ANALYSIS__',data),('__PHOTOS__',pictures),('__PROJ__',proj)]:
 html=html.replace(key,json.dumps(val,ensure_ascii=False))
output=P.parent/'public'/'camera-planning'/'index.html'
output.parent.mkdir(exist_ok=True,parents=True)
output.write_text(html,encoding='utf-8')

"""Offline portfolio excerpt: synthetic compilation planning, no media render or live data."""
import math
import json
CAT = {
    "scene-a": {"title": "Robot solves puzzle", "duration": 12.0},
    "scene-b": {"title": "Marble reaches finish", "duration": 18.0},
}
def scene_preview(scene):
    # Mock readiness: no file paths or actual footage in this demo.
    return {"status": "ready" if scene.get("ready", True) else "unavailable"}

def validate(draft, render=False):
 if not isinstance(draft,dict) or not isinstance(draft.get('title'),str) or not draft['title'].strip() or len(draft['title'])>140: raise ValueError('Enter a title')
 rows=draft.get('scenes')
 if not isinstance(rows,list) or not 1<=len(rows)<=100: raise ValueError('Select 1–100 scenes')
 seen=set(); clean=[]
 for r in rows:
  id=r['id']
  if id not in CAT or id in seen: raise ValueError('Unknown or duplicate scene')
  seen.add(id); c=CAT[id]
  a,b=float(r['start']),float(r['end']); pp=r.get('payoff'); p=float(pp) if pp is not None else None
  if not all(math.isfinite(x) for x in (a,b)) or not 0<=a<b<=c['duration']+.002 or b-a<.5: raise ValueError('Invalid cut: '+c['title'])
  if p is not None and (not math.isfinite(p) or not a<=p<=b): raise ValueError('Keep payoff inside the cut: '+c['title'])
  approved=r.get('approved') is True
  if render and (not approved or p is None): raise ValueError('Review and mark payoff for '+c['title'])
  if render and scene_preview(c)['status']!='ready': raise ValueError('Preview media unavailable: '+c['title']+'. Restore exact local media before rendering.')
  clean.append({'id':id,'start':a,'end':b,'payoff':p,'approved':approved})
 out={'title':draft['title'].strip(),'scenes':clean}
 hook=draft.get('hook',[])
 if not isinstance(hook,list) or len(hook)>2 or len(set(hook))!=len(hook) or any(i not in seen for i in hook): raise ValueError('Invalid cold-open scene')
 if hook:
  if render:
   byid={r['id']:r for r in clean}
   if any(byid[i]['end']-byid[i]['start']<2.5 for i in hook):
    raise ValueError('Extend or remove the cold-open scene before rendering (each needs 2.5 seconds)')
  out['hook']=hook
 return out

def hook_rows(draft):
 byid={r['id']:r for r in draft['scenes']}
 rows=[]
 for id in draft.get('hook',[]):
  r=byid[id];p=r['payoff']
  if p is None or r['end']-r['start']<2.5: continue
  a=max(r['start'],min(p-1.5,r['end']-2.5))
  rows.append(dict(r,start=a,end=a+2.5))
 return rows

def render_plan(draft):
 hooks=hook_rows(draft)
 return [(r,False) for r in hooks]+[(r,True) for r in draft['scenes']]

def example():
    draft={"title":"Synthetic challenge highlights","scenes":[
        {"id":"scene-a","start":1.0,"end":10.0,"payoff":8.0,"approved":True},
        {"id":"scene-b","start":2.0,"end":15.0,"payoff":12.0,"approved":True}],
        "hook":["scene-a"]}
    return render_plan(validate(draft, render=True))

if __name__ == "__main__":
    print(json.dumps(example(), indent=2))

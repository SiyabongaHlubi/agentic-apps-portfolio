"""Synthetic-only, in-memory portfolio demonstration of clip review.
No footage, local manifest, network services, transcription models, or credentials.
"""
from __future__ import annotations
from dataclasses import asdict
from pathlib import Path
from .outcome_stage import Claim, Evidence, TitleReview, inspect_title
from .feedback_learning import review_snapshot, preference

EXAMPLES = (
    ('demo-alpha', 'Robot wins the race', 'race/finish', 'local', 'completed_main_claim', 'fulfilled', 'story_resolution', 32, 0.91),
    ('demo-beta', 'Repairs the spaceship', 'ship/repair', 'broader', 'attempt_or_setup', 'unknown', 'story_resolution', 38, 0.87),
    ('demo-gamma', 'A surprising joke', 'dialogue/joke', 'local', 'unknown', 'unknown', 'comedy', 22, 0.82),
)
REASONS = ('missing_setup','not_a_highlight','cut_off_payoff','duplicate','edit_issue','other')

def new_state():
    # All labels, paths and intervals here are invented. No source files exist.
    history=[]
    for idx in range(8):
        history.append({'id':f'history-{idx}', 'name':f'Invented prior clip {idx}', 'source':f'synthetic/source-{idx%3}.txt', 'start':idx*60, 'duration':25, 'review':'approved' if idx<4 else 'rejected', 'review_rejection_reason':'not_a_highlight' if idx>=4 else None, 'payoff_type':'comedy' if idx<4 else 'story_resolution', 'selection_method':'transcript'})
    clips=[]
    for cid,title,event,scope,stage,result,payoff,duration,score in EXAMPLES:
        clips.append({'id':cid,'name':title,'source':f'synthetic/{cid}.txt','start':0,'duration':duration,'review':'pending','payoff_type':payoff,'selection_method':'transcript','score':score,'review_revision':0,'event':event,'scope':scope,'stage':stage,'result':result})
    return {'jobs':[{'id':'synthetic-history','clips':history},{'id':'synthetic-current','clips':clips}]}

def candidates(state):
    rows=[]
    for clip in state['jobs'][1]['clips']:
        if clip['review']!='pending': continue
        _,profile=review_snapshot(state,Path('.'),source=clip['source'])
        delta,why=preference(clip,profile)
        claim=Claim(clip['name'],clip['event'],clip['scope'],'outcome','fulfilled')
        review=TitleReview(clip['name'],(claim,),True)
        evidence=Evidence(clip['id'],clip['event'],clip['scope'],clip['stage'],clip['result'],'Invented annotation for demonstration','Synthetic cue only',1,clip['duration']-1)
        advisory=inspect_title(clip['name'],review,(evidence,),0,clip['duration'],clip['id'])
        rows.append({'id':clip['id'],'title':clip['name'],'duration':clip['duration'],'payoff_type':clip['payoff_type'],'score':clip['score'],'preference_adjustment':delta,'adjustment_evidence':why,'advisory':asdict(advisory),'revision':clip['review_revision']})
    return sorted(rows,key=lambda x: -(x['score']+x['preference_adjustment']))

def decide(state,clip_id,revision,decision,reason=None):
    matches=[c for c in state['jobs'][1]['clips'] if c['id']==clip_id]
    if len(matches)!=1 or matches[0]['review']!='pending' or type(revision)!=int or matches[0]['review_revision']!=revision: raise ValueError('Stale or unavailable candidate')
    if decision not in ('approved','rejected'):raise ValueError('Invalid decision')
    if decision=='rejected' and reason not in REASONS:raise ValueError('Select a rejection reason')
    c=matches[0];c['review']=decision;c['review_revision']+=1;c['review_rejection_reason']=reason if decision=='rejected' else None
    return {'id':clip_id,'review':decision,'revision':c['review_revision']}

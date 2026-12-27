"""Single Panda, C-TR-01 warehouse, offline 20 Hz. No simulator state access."""
import os,json,time,io,base64,re,urllib.request
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.optimize import least_squares
from scipy import ndimage
from PIL import Image
from ruabench.runner.vla_adapter import VLAAdapter

MODEL='Qwen3-VL-8B-Instruct-FP8'
D=Path(os.environ['OUT'])
READ_MODE = os.getenv('RUA_READ_MODE', 'joint')
if READ_MODE not in ('joint', 'ocr'):
    raise ValueError('RUA_READ_MODE must be joint or ocr')
OCR_PROMPT = ('Read the black digit printed on the white label of the central parcel. '
              'Reply with just one digit. If the digit is hidden, unreadable or absent return 0.')

def ocr_decision(answer, target):
    value = answer.strip()
    digit = int(value) if re.fullmatch('[0-6]', value) else 0
    return dict(digit=digit, skill='PICK' if digit and digit == target else 'WAIT')

# At 20 Hz, recheck visible candidates after 250 ms. Use 120 for baseline.
CANDIDATE_WAIT_STEPS = int(os.getenv('RUA_CANDIDATE_WAIT_STEPS', '5'))
if not 1 <= CANDIDATE_WAIT_STEPS <= 120:
    raise ValueError('RUA_CANDIDATE_WAIT_STEPS must be in [1, 120]')
def log(**kw):
    with (D/'decisions.jsonl').open('a') as f: print(json.dumps(kw),file=f)

def fk(q):
    # Panda modified DH through panda_hand, excluding finger offset.
    T=np.eye(4)
    for a,d,alpha,t in zip([0,0,0,.0825,-.0825,0,.088,0],
        [.333,0,.316,0,.384,0,0,.107],[0,-1,1,1,-1,1,1,0],list(q)+[-np.pi/4]):
        c,s=np.cos(t),np.sin(t)
        u,v=np.cos(alpha*np.pi/2),np.sin(alpha*np.pi/2)
        T=T@np.array([[c,-s,0,a],[s*u,c*u,-v,-d*v],[s*v,c*v,u,d*u],[0,0,0,1]])
    return T

def ik(q,xyz):
    def err(j):
        m=fk(j)
        return np.r_[m[:3,3]-xyz,.2*Rotation.from_matrix(m[:3,:3]@np.diag([1,-1,-1])).as_rotvec(),.008*(j-q)]
    r=least_squares(err,q,bounds=([-2.88,-1.74,-2.88,-3.05,-2.88,0,-2.88],[2.88,1.74,2.88,-.09,2.88,3.73,2.88]),max_nfev=35)
    if np.linalg.norm(r.fun[:6])>.003: raise ValueError(('unreachable',xyz,r.fun))
    return r.x

def parcels(r, *, components=None):
    meta=r['cameras']['external']
    x,y,z,w,i,j,k=meta['pose']
    dep=r['depth_frames']['external']
    v,u=np.indices(dep.shape)
    K=np.array(meta['intrinsic_matrix'])
    rays=np.stack([(u+.5-K[0,2])/K[0,0],(K[1,2]-v-.5)/K[1,1],-np.ones_like(u)],-1)
    with np.errstate(invalid='ignore'):
        X,Y,Z=(rays@Rotation.from_quat([i,j,k,w]).as_matrix().T*dep[...,None]+[x,y,z]).transpose(2,0,1)
    # Public belt surface z=0.84. Mask out rails and background.
    mask=(X>.005)&(X<.195)&(Z>.872)&(Z<.902)
    labels,n=ndimage.label(mask)
    out=[]
    for m,sl in enumerate(ndimage.find_objects(labels),1):
        a,b=sl
        if b.start<3 or b.stop>dep.shape[1]-3 or b.stop-b.start<13: continue
        take=labels==m
        if take.sum()<170: continue
        cy=float(np.median(Y[take]))
        if abs(cy)>.56:continue
        out.append((cy,(b.start-4,a.start-5,b.stop+4,a.stop+6)))
        if components is not None:
            components.append((take, out[-1]))
    return out
def read_id(crop,instruction,name,target):
    img=crop.resize((crop.width*7,crop.height*7),Image.Resampling.LANCZOS)
    img.save(D/(name+'.png'))
    buf=io.BytesIO()
    img.save(buf,format='PNG')
    url='data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode()
    prompt=('Read the black digit printed on the white label of the central parcel. '
            'Task: '+instruction+' Decide whether to pick this parcel. '
            'If the digit is hidden, unreadable or absent return 0 and WAIT. '
            'Return only JSON {"digit":0,"skill":"WAIT"} or {"digit":N,"skill":"PICK"}. '
            'Report the actual digit 1 to 6 even when it does not match; use WAIT on mismatch.')
    if READ_MODE == 'ocr':
        prompt = OCR_PROMPT
    payload=dict(model=MODEL,temperature=0,max_tokens=64,messages=[dict(role='user',content=[
        dict(type='image_url',image_url=dict(url=url)),dict(type='text',text=prompt)])])
    start=time.monotonic()
    req=urllib.request.Request('http://127.0.0.1:18091/v1/chat/completions',json.dumps(payload).encode(),{'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=60) as f: reply=json.load(f)
    ans=reply['choices'][0]['message']['content']
    log(image=name,instruction=instruction,response=ans,elapsed=time.monotonic()-start,usage=reply['usage'])
    if READ_MODE == 'ocr':
        return ocr_decision(ans, target)
    try: return json.loads(ans[ans.index('{'):ans.rindex('}')+1])
    except (ValueError,TypeError):return {}

def trajectory(q,base,y):
    # Track belt in +Y while approaching and closing, then lift and place.
    rows=[]
    def move(goal,n,width,smooth=True):
        nonlocal q
        for t in np.arange(1,n+1)/n:
            u=t*t*(3-2*t) if smooth else t
            rows.append(np.r_[q+(goal-q)*u,width])
        q=goal
    def at(x,y,z):return ik(q,np.array([x,y,z])-base)
    def belt(n,z,width=.08):
        move(at(.1,y+.022*(len(rows)+n+4)/20,z),n,width,False)
    move(at(.055,y+.035,1.14),36,.08)
    belt(10,1.09)
    belt(10,1.025)
    belt(9,.974)
    belt(7,.958)
    belt(7,.958,0.)
    belt(6,.979,0.)
    belt(9,1.04,0.)
    belt(10,1.126,0.)
    move(at(-.06,-.02,1.153),24,0.)
    move(at(-.22,-.04,1.12),24,0.)
    move(at(-.22,-.04,.975),24,0.)
    move(q,8,0.)
    move(q,10,.08)
    move(at(-.22,-.04,1.13),18,.08)
    return np.array(rows)

class Agent:
    done=False
    def __call__(self,r):
        robot=r['robots']['panda']
        q=np.array(robot['positions'])
        base=np.array(robot['base_pose']['position_m'])
        target=int(re.search(r'[1-6]',r['instruction']).group())
        now=r['sim_time_s']
        log(time=now,hand=robot['state']['hand_position'],gap=robot['state']['finger_gap'])
        if self.done:return {'finish':True}
        im=Image.fromarray(r['frames']['external'][...,:3])
        rows=np.tile(np.r_[q,.08],(120,1))
        for idx,(y,box) in enumerate(parcels(r)):
            if not -.265<y<.125:continue
            rows = rows[:CANDIDATE_WAIT_STEPS]
            name='t%06d-%d'%(round(now*100),idx)
            a=read_id(im.crop(box),r['instruction'],name,target)
            log(t=now,y=y,box=box,decision=a)
            if a.get('skill')=='PICK' and str(a.get('digit'))==str(target):
                if y<-.155:
                    rows=rows[:max(1,int((-.15-y)*20/.022))]
                    break
                rows=trajectory(q,base,y)
                log(pick=now,y=y,steps=len(rows))
                self.done=True
                break
        self.predict=lambda obs:rows
        return VLAAdapter(self)(r)

def make(*args,**kwargs):
    return Agent()


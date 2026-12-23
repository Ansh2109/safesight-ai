"""Verified local YOLOv8s export. No executable checkpoints or runtime downloads."""
import ast,hashlib,os,time,threading,logging
from types import SimpleNamespace
import cv2
import numpy as np
from .database import ROOT

WEIGHTS=ROOT/'ml/weights/safetyvision-v2-640.onnx'
SHA='ea18ae903a566e8fa76f3ee1c503075522dca269269315e9c862efa170430b35'
MODEL='SafetyVision v2 · 640'
CLASSES={3:'Hardhat',7:'NO-Hardhat',9:'NO-Safety Vest',11:'Person',12:'Safety Vest'}
def verify():
    import onnx
    data=WEIGHTS.read_bytes()
    if hashlib.sha256(data).hexdigest()!=SHA:raise ValueError('Model digest mismatch')
    m=onnx.load_model_from_string(data)
    g=m.graph
    names=ast.literal_eval(next(v.value for v in m.metadata_props if v.key=='names'))
    shapes=[[d.dim_value for d in x.type.tensor_type.shape.dim] for x in (*g.input,*g.output)]
    if (shapes!=[[1,3,640,640],[1,17,8400]] or any(names[k]!=v for k,v in CLASSES.items())
        or any(n.domain for n in g.node) or m.functions or any(t.external_data for t in g.initializer)
        or any(x.type.tensor_type.elem_type!=1 for x in (*g.input,*g.output))):
        raise ValueError('Unsupported model contract')
    onnx.checker.check_model(m)
    return data

def prepare(img):
    h,w=img.shape[:2]
    scale=640/max(w,h)
    width,height=round(w*scale),round(h*scale)
    x,y=(640-width)//2,(640-height)//2
    square=np.full((640,640,3),114,dtype=np.uint8)
    square[y:y+height,x:x+width]=cv2.resize(img,(width,height))
    return cv2.dnn.blobFromImage(square,1/255,swapRB=True),(x,y,scale,w,h)

def decode(output,transform):
    x,y,s,w,h=transform
    raw=output[0].T
    cls=raw[:,4:].argmax(1)
    scores=raw[:,4:].max(1)
    boxes=[]
    for k in CLASSES:
        threshold=.1 if k==11 else .15
        pick=(cls==k)&(scores>=threshold)
        coords=raw[pick,:4].copy()
        if not len(coords):continue
        coords[:,:2]-=coords[:,2:]/2
        conf=scores[pick]
        for i in cv2.dnn.NMSBoxes(coords.tolist(),conf.tolist(),threshold,.48,top_k=500):
            a,b,c,d=coords[i]
            rect=[max(0,(a-x)/s),max(0,(b-y)/s),min(w,(a+c-x)/s),min(h,(b+d-y)/s)]
            if rect[2]>rect[0]+3 and rect[3]>rect[1]+3:boxes.append([*rect,conf[i],k])
    return np.array(boxes,dtype=np.float32).reshape(-1,6)

class Detector:
    def __init__(self,profile=False):
        self.session=None
        self.status={'model':MODEL,'device':None,'state':'Idle','warning':''}
        self.lock=threading.Lock()
        self.profile=profile

    def load(self):
        with self.lock:
            if self.session is not None:return
            self.status.update(state='Loading',warning='')
            try:
                data=verify()
                import torch
                import onnxruntime as ort
                opt=ort.SessionOptions()
                opt.intra_op_num_threads=4
                opt.enable_profiling=self.profile
                if self.profile: opt.profile_file_prefix=str(ROOT/'.cache/ort')
                gpu=os.getenv('SS_DEVICE','auto')!='cpu' and torch.cuda.is_available()
                requested=['CUDAExecutionProvider','CPUExecutionProvider'] if gpu else ['CPUExecutionProvider']
                sess=ort.InferenceSession(data,sess_options=opt,providers=requested)
                cuda='CUDAExecutionProvider' in sess.get_providers()
                self.status.update(device=torch.cuda.get_device_name(0) if cuda else 'CPU',
                    warning='' if cuda or os.getenv('SS_DEVICE')=='cpu' else 'CUDA unavailable. CPU fallback in use.')
                sess.run(None,{'images':np.zeros((1,3,640,640),np.float32)})
                self.session=sess
                self.status.update(state='Ready')
            except Exception:
                self.status.update(state='Unavailable',warning='Check model.ps1, device profile and server log.')
                raise

    def predict(self,img):
        start=time.perf_counter()
        blob,t=prepare(img)
        out=self.session.run(None,{'images':blob})[0]
        boxes=decode(out,t)
        return boxes,round((time.perf_counter()-start)*1000,1)

class Tracker:
    def __init__(self):
        from ultralytics.trackers.byte_tracker import BYTETracker
        from ultralytics.engine.results import Boxes
        self.boxes=Boxes
        self.impl=BYTETracker(SimpleNamespace(track_high_thresh=.35,track_low_thresh=.1,new_track_thresh=.4,track_buffer=15,match_thresh=.8,fuse_score=True))

    def update(self,dets,img):
        tracks=self.impl.update(self.boxes(dets[dets[:,5]==11],img.shape[:2]),img)
        return {int(t[4]):([float(x) for x in t[:4]],float(t[5])) for t in tracks}

detector=Detector()
if __name__=='__main__':
    import json
    from pathlib import Path
    instance=Detector(True)
    instance.load()
    print(instance.status)
    tracker=Tracker()
    im=np.zeros((720,1280,3),np.uint8)
    for i in range(5):
        dets,ms=instance.predict(im)
        print('Blank tensor smoke test',ms,'ms',len(tracker.update(dets,im)),'tracks')
    trace=json.loads(Path(instance.session.end_profiling()).read_text())
    print('Executed providers:',{node['args']['provider'] for node in trace if 'provider' in node.get('args',{})})

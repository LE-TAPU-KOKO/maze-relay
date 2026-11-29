"""An original sound bed with oscillator voices and restrained scene accents."""
from pathlib import Path
import json
import sys
import wave
import numpy as np

total=float(sys.argv[1])
cuts=json.loads(sys.argv[2])
speech=json.loads(sys.argv[3])
sr=48000
t=np.arange(round(total*sr))/sr
rng=np.random.default_rng(742)
mix=np.zeros_like(t)
tempo=.625
chords=[(55,82.406,130.813),(49,73.416,116.541),(43.654,65.406,110),(51.913,77.782,123.471)]
for i, start in enumerate(np.arange(0,total,tempo*16)):
    x=np.maximum(0,t-start);duration=tempo*17
    env=(t>=start)*(x<duration)*np.minimum(1,x/2.1)*np.clip((duration-x)/2.2,0,1)
    for j,f in enumerate(chords[i%len(chords)]):
        mix+=.007*env*(np.sin(2*np.pi*f*x+.14*np.sin(x*1.4+j))+ .33*np.sin(4*np.pi*f*x))
for i,start in enumerate(np.arange(0,total,tempo)):
    end=min(len(t),round((start+.68)*sr));begin=round(start*sr)
    x=t[begin:end]-start
    phase=2*np.pi*(50*x+23*(1-np.exp(-13*x))/13)
    mix[begin:end]+=(.036 if i%4==0 else .016)*np.sin(phase)*np.exp(-x*14)*np.minimum(1,x/.018)
    if i%4==2:
        tone=chords[i//16%len(chords)][2]*3
        mix[begin:end]+=.008*np.sin(2*np.pi*tone*x)*np.exp(-x*7)*np.minimum(1,x/.024)
for i,cut in enumerate(cuts[1:]):
    start=max(0,round((cut-.26)*sr));end=min(len(t),round((cut+.38)*sr))
    x=np.linspace(0,1,end-start);sine=np.sin(np.pi*x)**2
    noise=rng.normal(0,1,len(x))
    airy=(noise-np.r_[0,noise[:-1]])*.0015*sine
    mix[start:end]+=airy+.017*sine*np.sin(2*np.pi*(32*x+14*x*x))
duck=np.ones_like(t)
for a,b in speech:
    duck-=.24*np.clip(np.minimum((t-a+.2)/.2,(b+.4-t)/.4),0,1)
edge=np.minimum(np.clip(t/.7,0,1),np.clip((total-t)/1.5,0,1))
sound=np.int16(np.clip(mix*duck*edge,-.99,.99)*32767)
with wave.open(str(Path("assets/audio/score.wav")),"wb") as w:
    w.setparams((2,2,sr,0,"NONE","not compressed"))
    w.writeframes(np.column_stack((sound,sound)).tobytes())
